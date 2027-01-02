"""Tests of what stops a spec and what resumes it: start.sh, built.sh, not-integrated.sh,
still-open.sh, jobs.sh, mark.sh and explain.py. A fake `gh` answers what GitHub would, and writes down what is asked."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
BASH = shutil.which("bash")  # On Windows, a bare "bash" may be another one.
GH = r"""#!/usr/bin/env bash
here=$(dirname "$0")
echo "$*" >> "$here/log"
case "$*" in
  *graphql*) answer=spec ;;
  *"/events"*) answer=events ;;
  *"/jobs"*) answer=jobs ;;
  "pr list"*) answer=pulls ;;
  *"/comments"*) answer=comments ;;
  "issue comment"*) exit "${COMMENT_STATUS:-0}" ;;
  *) exit 0 ;;
esac
filter=.
while [ $# -gt 0 ]; do [ "$1" != --jq ] || filter=$2; shift; done
jq -r "$filter" "$here/$answer.json"
"""


def added(by, label="factory:implement-spec", event="labeled", at=0):
    return {"created_at": f"2027-01-01T00:00:{at:02}Z", "event": event, "label": {"name": label}, "actor": {"type": by}}


def ticket(number, *labels, state="OPEN"):
    return {
        "number": number, "databaseId": number, "title": "", "state": state,
        "repository": {"nameWithOwner": "o/r"}, "labels": {"nodes": [{"name": n} for n in labels]},
        "blockedBy": {"totalCount": 0, "nodes": []}}


def job(name, conclusion="success", **steps):
    return {
        "name": f"factory / implement-spec / {name}", "conclusion": conclusion,
        "status": "completed" if conclusion else "in_progress", "html_url": f"https://job/{name[-1]}",
        "steps": [{"name": n, "conclusion": c} for n, c in steps.items()]}


class Scripts(unittest.TestCase):
    def run_script(self, name, *args, stdin="", events=(), tickets=(), jobs=(), pulls=(), comments=(), **env):
        """Runs a script, and leaves in `asked` what it asked GitHub to change."""
        answers = {
            "events": list(events), "jobs": {"jobs": list(jobs)}, "pulls": list(pulls), "comments": list(comments),
            "spec": {"data": {"repository": {"issue": {
                "number": 1, "title": "", "state": "OPEN", "subIssues": {
                    "totalCount": len(tickets), "nodes": list(tickets)}}}}}}
        with tempfile.TemporaryDirectory() as directory:
            for answer, value in answers.items():
                Path(directory, f"{answer}.json").write_text(json.dumps(value), newline="\n")
            Path(directory, "gh").write_text(GH, newline="\n")
            Path(directory, "gh").chmod(0o755)
            result = subprocess.run(
                [BASH, (SCRIPTS / name).as_posix(), *args], input=stdin.encode(), capture_output=True,
                env={**os.environ, "PATH": directory + os.pathsep + os.environ["PATH"],
                     "GH_REPO": "o/r", "GH_TOKEN": "app", "LABELS_TOKEN": "workflow", "RETRY": "0", "RUN_URL": "https://run",
                     "GITHUB_RUN_ID": "7", "GITHUB_RUN_ATTEMPT": "1", "SPEC": "1", **env})
            log = Path(directory, "log").read_text(encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.asked = [line for line in log.splitlines() if " edit " in line or " comment " in line]
        self.log = log
        return result.stdout.decode()

    def assert_asked(self, *parts):
        self.assertTrue(any(all(p in line for p in parts) for line in self.asked), self.asked)


class Start(Scripts):
    TICKETS = [ticket(2, "factory:blocked"), ticket(3), ticket(4, "factory:blocked", state="CLOSED")]

    def start(self, *events, **state):
        self.run_script("start.sh", "1", "agent/spec-1", events=events, tickets=self.TICKETS, **state)

    def cleared(self):
        return [line for line in self.asked if "--remove-label factory:blocked" in line
                and "--add-label" not in line]

    def test_a_person_has_the_failed_tickets_built_again(self):
        self.start(added("Bot"), added("User"))
        self.assertEqual(self.cleared(), ["issue edit 2 --remove-label factory:blocked"])

    def test_the_app_does_not(self):
        self.start(added("User"), added("Bot"))
        self.assertEqual(self.cleared(), [])

    def test_only_who_added_this_label_counts(self):
        self.start(added("Bot"), added("User", "bug"), added("User", event="unlabeled"))
        self.assertEqual(self.cleared(), [])

    def test_the_request_comes_off_after_reading_who_made_it(self):
        self.start(added("User"))
        self.assert_asked("issue edit 1", "--remove-label", "factory:implement-spec")
        self.assertLess(self.log.index("/events"), self.log.index("issue edit 1"))


class Mark(Scripts):
    PULLS = [{"number": 8, "isCrossRepository": True}, {"number": 9, "isCrossRepository": False}]

    def test_the_spec_and_its_pull_request_change_together(self):
        for new, old in (("in-progress", "blocked"), ("blocked", "in-progress")):
            with self.subTest(new):
                self.run_script("mark.sh", "1", "agent/spec-1", new, pulls=self.PULLS)
                change = f"--add-label factory:{new} --remove-label factory:{old}"
                self.assertEqual(self.asked, [f"issue edit 1 {change}", f"pr edit 9 {change}"])

    def test_there_may_be_no_pull_request_yet(self):
        self.run_script("mark.sh", "1", "agent/spec-1", "blocked")
        self.assertEqual(len(self.asked), 1)


class Built(Scripts):
    def test_it_says_which_were_built_and_blocks_the_others_naming_the_step(self):
        out = self.run_script("built.sh", stdin="[2, 3, 12]", jobs=[
            job("plan"), job("build #2", Agent="success"),
            job("build #3", "failure", Agent="success", Check="failure", Push="skipped"),
            job("build #12", "cancelled", Agent="cancelled")])
        self.assertEqual(json.loads(out), [2])
        self.assertFalse([line for line in self.asked if " 2 " in line])
        self.assert_asked("issue comment 3", "failed at step `Check`")
        self.assert_asked("issue edit 3 --add-label factory:blocked")
        self.assert_asked("issue comment 12", "ran out of time at step `Agent`")
        self.assert_asked("issue edit 12 --add-label factory:blocked")

    def test_a_ticket_whose_runner_died_or_that_has_no_job_is_not_built(self):
        out = self.run_script("built.sh", stdin="[2, 3]", jobs=[job("build #2", "failure")])
        self.assertEqual(json.loads(out), [])
        self.assert_asked("issue edit 2 --add-label factory:blocked")
        self.assert_asked("issue edit 3 --add-label factory:blocked")


class NotIntegrated(Scripts):
    """Ticket 2 could not be integrated in run 7."""
    PERSON, TAKEN = added("User", at=10), added("Bot", event="unlabeled", at=20)
    APP = added("Bot", at=40)

    def comment(self, run, at, login="carnero-factory[bot]"):
        return {"user": {"login": login}, "created_at": f"2027-01-01T00:00:{at:02}Z",
                "body": f"[this run](https://x/actions/runs/{run}) <!-- factory:not-integrated -->"}

    def report(self, *comments, events=(PERSON, TAKEN, APP), **env):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "failed").mkdir()
            Path(directory, "failed", "2.md").write_text("Closes #1 <!-- x")
            Path(directory, "2").mkdir()
            Path(directory, "2", "result.json").write_text('{"branch": "its-branch"}')
            where = Path(directory).as_posix()
            self.run_script(
                "not-integrated.sh", "agent/spec-1", where, where, stdin="2\n", events=events,
                comments=comments, RUN_URL="https://x/actions/runs/7", **env)
        self.blocked = "issue edit 2 --add-label factory:blocked" in self.asked

    def test_the_first_time_it_is_left_for_the_next_wave(self):
        self.report()
        self.assert_asked("issue comment 2")
        self.assertFalse(self.blocked)
        self.assertIn("its-branch", self.log)
        self.assertIn("<!-- factory:not-integrated -->", self.log)
        self.assertNotIn("Closes #1", self.log)

    def test_the_second_time_it_waits_for_a_person(self):
        self.report(self.comment(6, 30))
        self.assertTrue(self.blocked)
        self.assertIn("waits for a person", self.log)

    def test_the_count_starts_again_with_the_run_that_a_person_asks_for(self):
        self.report(self.comment(6, 15))
        self.assertFalse(self.blocked)

    def test_what_a_person_writes_does_not_count(self):
        self.report(self.comment(6, 30, login="someone"))
        self.assertFalse(self.blocked)

    def test_running_it_again_repeats_nothing(self):
        self.report(self.comment(7, 50))
        self.assertEqual(self.asked, [])
        self.report(self.comment(6, 30), self.comment(7, 50))
        self.assertEqual(self.asked, ["issue edit 2 --add-label factory:blocked"])

    def test_a_try_that_cannot_be_counted_waits_for_a_person(self):
        self.report(COMMENT_STATUS="1")
        self.assertTrue(self.blocked)


class Ticket(Scripts):
    def test_it_shows_the_implementer_why_it_was_not_integrated(self):
        def comment(body, login="carnero-factory[bot]", association="NONE"):
            return {"user": {"login": login}, "author_association": association, "created_at": "", "body": body}
        out = self.run_script("ticket.sh", "o/r/issues/2", comments=[
            comment("why <!-- factory:not-integrated -->"), comment("noise"),
            comment("forged <!-- factory:not-integrated -->", "someone"),
            comment("guide", "javi", "OWNER")]).replace("\r", "")
        self.assertIn("## An earlier build that could not be integrated, \n\nwhy", out)
        self.assertIn("## Comment by javi, \n\nguide", out)
        self.assertNotIn("noise", out)
        self.assertNotIn("forged", out)


class Jobs(Scripts):
    def test_it_names_what_failed_or_was_cancelled(self):
        out = self.run_script("jobs.sh", jobs=[
            job("plan"), job("integrate", "failure", Merge="failure"),
            job("build #2", "cancelled", Agent="cancelled"), job("report", None)])
        self.assertEqual([(j["name"], j["conclusion"], j["step"]) for j in json.loads(out)], [
            ("plan", "success", None), ("integrate", "failure", "Merge"),
            ("build #2", "cancelled", "Agent"), ("report", None, None)])


class StillOpen(Scripts):
    """Tickets that were integrated, when the run ended before closing them all."""

    def say(self, integrated, *tickets):
        return self.run_script("still-open.sh", "1", stdin=integrated, tickets=tickets).strip()

    def test_it_names_those_that_a_person_has_to_close(self):
        text = self.say("[2, 3, 4]", ticket(2), ticket(3, state="CLOSED"), ticket(4), ticket(5))
        self.assertIn("close #2, #4:", text)

    def test_it_says_nothing_if_there_is_none(self):
        self.assertEqual(self.say("[3]", ticket(2), ticket(3, state="CLOSED")), "")

    def test_if_github_does_not_answer_well_it_names_them_all(self):
        elsewhere = {**ticket(9), "repository": {"nameWithOwner": "o/other"}}
        self.assertIn("close #2, #3:", self.say("[2, 3]", elsewhere))


class Explain(unittest.TestCase):
    def explain(self, *tickets):
        keys = ("number", "reason", "blocked_by")
        plan = {"result": "stop", "tickets": [dict(zip(keys, t)) for t in tickets]}
        return subprocess.run(
            [sys.executable, SCRIPTS / "explain.py", "agent/spec-1"], input=json.dumps(plan),
            capture_output=True, text=True, check=True).stdout

    def test_each_reason_has_its_own_section_with_its_tickets(self):
        text = self.explain(
            (2, "failed", []), (3, "person", []), (4, "blocked", [2, "o/other#9"]),
            (5, "cycle", [6]), (6, "cycle", [5]))
        failed, person, blocked, cycle = (
            text.index(f"**{title}**") for title in
            ("Failed", "For a person", "Blocked by another", "Blocked by each other"))
        self.assertTrue(failed < text.index("- #2\n") < person < text.index("- #3\n") < blocked)
        self.assertTrue(blocked < text.index("- #4, blocked by #2, o/other#9\n") < cycle)
        self.assertTrue(cycle < text.index("- #5, blocked by #6\n") < text.index("- #6, blocked by #5\n"))
        self.assertIn("`agent/spec-1`", text[person:blocked])
        self.assertIn("`prototype`", text[person:blocked])

    def test_it_leaves_out_the_reasons_that_no_ticket_has(self):
        text = self.explain((2, "failed", []))
        for title in ("For a person", "Blocked by another", "Blocked by each other"):
            self.assertNotIn(title, text)


if __name__ == "__main__":
    unittest.main()
