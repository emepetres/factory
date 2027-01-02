"""Tests of checks.sh and checks.py, with a fake `gh` and a fake `curl` that answer what
GitHub would."""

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
CALLER = "o/r/.github/workflows/factory.yml@refs/heads/main"


def run(id, conclusion, name="e2e", workflow="ci", event="pull_request", app="github-actions"):
    """A check run. Without a conclusion, it is still running."""
    actions = app == "github-actions"
    return {
        "name": name, "databaseId": id, "status": "COMPLETED" if conclusion else "IN_PROGRESS",
        "conclusion": conclusion, "detailsUrl": f"https://x/job/{id}",
        "checkSuite": {"app": {"slug": app}, "workflowRun": {"event": event, "workflow": {
            "name": workflow, "resourcePath": f"/o/r/actions/workflows/{workflow}.yml"}} if actions else None}}


def status(context, state):
    """What a service outside GitHub Actions says of a commit."""
    return {"context": context, "state": state, "targetUrl": "https://ci.example.com/1"}


def commit(checks):
    return {"oid": "c0ffee", "statusCheckRollup":
            checks and {"contexts": {"totalCount": len(checks), "nodes": list(checks)}}}


def answer(*pulls, default=()):
    """`pulls` are the checks of each open pull request, and `default` those of the last
    commits of the default branch, the newest first."""
    return {"data": {"repository": {
        "pullRequests": {"nodes": [
            {"isCrossRepository": False, "headRef": {"target": commit(checks)}} for checks in pulls]},
        "ref": {"target": {"history": {"nodes": [commit(checks) for checks in default]}}}}}}


class Decide(unittest.TestCase):
    def decide(self, *head, default=()):
        result = subprocess.run(
            [sys.executable, "-B", SCRIPTS / "checks.py", CALLER],
            input=json.dumps(answer(head, default=default)).encode(), capture_output=True, check=True)
        return json.loads(result.stdout)

    def names(self, *head, default=()):
        found = self.decide(*head, default=default)
        return [c["name"] for c in found["failed"]], found["running"]

    def test_it_says_which_checks_failed_on_which_commit(self):
        self.assertEqual(
            self.decide(run(1, "SUCCESS", "lint"), run(2, "FAILURE"), run(3, "SKIPPED", "publish")),
            {"commit": "c0ffee", "running": [],
             "failed": [{"name": "ci / e2e", "url": "https://x/job/2", "job": 2}]})

    def test_what_is_still_running_has_not_failed(self):
        self.assertEqual(self.names(run(1, None), run(2, "TIMED_OUT", "lint")), (["ci / lint"], ["ci / e2e"]))
        self.assertEqual(self.names(status("deploy", "PENDING")), ([], ["deploy"]))

    def test_only_the_last_time_that_a_check_ran_counts(self):
        self.assertEqual(self.names(run(2, "SUCCESS"), run(1, "FAILURE")), ([], []))
        self.assertEqual(self.names(run(1, "FAILURE"), run(2, None)), ([], ["ci / e2e"]))

    def test_a_check_with_two_events_fails_if_one_does_and_is_named_once(self):
        self.assertEqual(self.names(run(1, "FAILURE"), run(2, "SUCCESS", event="push")), (["ci / e2e"], []))
        self.assertEqual(self.names(run(1, "FAILURE"), run(2, "FAILURE", event="push")), (["ci / e2e"], []))

    def test_what_also_fails_on_the_default_branch_is_left_alone(self):
        default = [[run(1, "FAILURE", event="push")]]
        self.assertEqual(self.names(run(2, "FAILURE"), default=default), ([], []))

    def test_the_default_branch_answers_with_its_last_result_of_that_same_check(self):
        other = [run(1, "FAILURE", workflow="nightly"), run(2, "FAILURE", "lint")]
        for default in ([other], [], [None], [[run(3, "SUCCESS")], [run(1, "FAILURE")]]):
            with self.subTest(default):
                self.assertEqual(self.names(run(9, "FAILURE"), default=default), (["ci / e2e"], []))
        # Nobody knows yet what its last commits give.
        default = [[run(5, None)], None, [run(4, "CANCELLED")], [run(3, "FAILURE")], [run(1, "SUCCESS")]]
        self.assertEqual(self.names(run(9, "FAILURE"), default=default), ([], []))

    def test_the_runs_of_the_factory_are_not_the_repos_ci(self):
        own = [run(1, "FAILURE", workflow="factory"), run(2, None, "b", workflow="factory")]
        self.assertEqual(self.names(*own, run(3, "SUCCESS")), ([], []))

    def test_a_check_from_outside_github_actions_has_no_job(self):
        found = self.decide(status("deploy", "ERROR"), run(7, "FAILURE", "scan", app="scanner"))
        self.assertEqual(found["failed"], [
            {"name": "deploy", "url": "https://ci.example.com/1", "job": None},
            {"name": "scan", "url": "https://x/job/7", "job": None}])


class Fetch(unittest.TestCase):
    def fetch(self, answer, log="", curl=0):
        """Runs checks.sh. Leaves in `found` what it writes, and in `logs` the logs."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "answer.json").write_text(json.dumps(answer), newline="\n")
            (root / "log").write_text(log, newline="\n", encoding="utf-8")
            for name, line in (("gh", 'cat "$(dirname "$0")/answer.json"'),
                               ("curl", f'cat "$(dirname "$0")/log"; exit {curl}')):
                (root / name).write_text(f"#!/usr/bin/env bash\n{line}\n", newline="\n")
                (root / name).chmod(0o755)
            result = subprocess.run(
                [BASH, (SCRIPTS / "checks.sh").as_posix(), "agent/spec-1", "main",
                 (root / "ci" / "checks.json").as_posix(), (root / "logs").as_posix()],
                capture_output=True, env={
                    **os.environ, "PATH": directory + os.pathsep + os.environ["PATH"],
                    "GH_REPO": "o/r", "GH_TOKEN": "secret", "GITHUB_WORKFLOW_REF": CALLER})
            self.assertEqual(result.returncode, 0, result.stderr.decode())
            found = root / "ci" / "checks.json"
            self.found = json.loads(found.read_text()) if found.exists() else None
            self.logs = {f.name: f.read_text(encoding="utf-8") for f in (root / "logs").glob("*")}
            return result.stdout.decode()

    def test_it_leaves_the_end_of_each_log_up_to_the_last_error(self):
        lines = [f"2027-01-01T00:00:00.1234567Z line {n}" for n in range(1000)]
        lines += ["2027-01-01T00:00:01.1234567Z \x1b[31mFAIL café\x1b[0m",
                  "2027-01-01T00:00:01.1234567Z ##[error]Process completed with exit code 1.",
                  "2027-01-01T00:00:02.1234567Z Post job cleanup."]
        self.fetch(answer([run(5, "FAILURE"), status("deploy", "FAILURE")]), "\n".join(lines) + "\n")
        self.assertEqual(len(self.found["failed"]), 2)
        self.assertEqual(list(self.logs), ["5.log"])
        log = self.logs["5.log"].splitlines()
        self.assertEqual(log[-3:], ["line 999", "FAIL café", "##[error]Process completed with exit code 1."])
        self.assertLess(len(log), 500)

    def test_a_log_that_cannot_be_read_does_not_matter(self):
        out = self.fetch(answer([run(5, "FAILURE")]), curl=22)
        self.assertIn("::warning::", out)
        self.assertEqual(self.logs, {})
        self.assertEqual(len(self.found["failed"]), 1)

    def test_it_says_that_it_did_not_see_every_check(self):
        state = answer([run(5, "SUCCESS")])
        self.assertNotIn("more than 100", self.fetch(state))
        contexts = state["data"]["repository"]["pullRequests"]["nodes"][0]["headRef"]["target"]["statusCheckRollup"]
        contexts["contexts"]["totalCount"] = 101
        self.assertIn("more than 100", self.fetch(state))

    def test_without_a_pull_request_or_without_checks_nothing_is_known(self):
        for state in (answer(), answer(None), answer([run(1, "SKIPPED", workflow="factory")])):
            self.fetch(state)
            self.assertIsNone(self.found)

    def test_the_pull_request_of_a_fork_with_the_same_branch_name_is_another_one(self):
        state = answer([run(5, "FAILURE")])
        state["data"]["repository"]["pullRequests"]["nodes"][0]["isCrossRepository"] = True
        self.fetch(state)
        self.assertIsNone(self.found)


if __name__ == "__main__":
    unittest.main()
