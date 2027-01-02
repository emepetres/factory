"""Tests of describe.py: a text goes in and the new one comes out."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SPEC = {"number": 1, "tickets": [
    {"number": 2, "title": "Two", "state": "CLOSED"}, {"number": 3, "title": "Three", "state": "CLOSED"},
    {"number": 4, "title": "Four", "state": "OPEN"}]}
DONE = {**SPEC, "tickets": [{**t, "state": "closed"} for t in SPEC["tickets"]]}


def summary(ticket, text):
    return {"ticket": ticket, "url": f"https://c/{ticket}",
            "body": f"Integrated.\n\n<!-- factory:summary -->\n\n{text}"}


def describe(spec, body="", summaries=(), ci=None, run="https://run", **said):
    """`ci` is what checks.sh found, and `said` what the agent that tried to fix it says."""
    with tempfile.TemporaryDirectory() as directory:
        if ci:
            Path(directory, "checks.json").write_text(json.dumps(ci))
        for name, text in said.items():
            Path(directory, f"{name}.md").write_text(text, encoding="utf-8")
        file = Path(directory, "summaries")
        file.write_text("".join(json.dumps(s) + "\n" for s in summaries))
        result = subprocess.run(
            [sys.executable, "-B", Path(__file__).with_name("describe.py"), json.dumps(spec), file, run, directory],
            input=body.encode(), capture_output=True, check=True)
    return result.stdout.decode()


class Describe(unittest.TestCase):
    def test_it_closes_the_spec_and_the_tickets_that_are_in(self):
        self.assertIn("Closes #1, closes #2, closes #3.", describe(SPEC))

    def test_it_lists_every_ticket_and_says_which_are_in(self):
        self.assertIn("- [x] #2\n- [x] #3\n- [ ] #4\n", describe(SPEC))

    def test_the_next_wave_rewrites_its_part_and_keeps_what_people_wrote(self):
        first = describe(SPEC, summaries=[summary(2, "Did two.")])
        edited = f"Look at café first.\n\n{first}\nAnd this last."
        both = [summary(2, "Did two."), summary(4, "Did four.")]
        self.assertEqual(
            describe(DONE, edited, both),
            f"Look at café first.\n\n{describe(DONE, summaries=both)}\nAnd this last.")

    def test_it_adds_its_part_again_if_someone_deleted_it(self):
        text = describe(SPEC, "Only this.")
        self.assertTrue(text.startswith("Only this.\n\n"))
        self.assertIn("Closes #1", text)

    def test_it_folds_the_summary_of_each_ticket_that_has_one(self):
        text = describe(SPEC, summaries=[summary(2, "Did two.\r\n\r\n- café")])
        self.assertIn(
            "<details><summary>#2: Two</summary>\n\n> Did two.\n>\n> - café\n\n</details>\n", text)
        self.assertEqual(text.count("<details>"), 1)

    def test_a_ticket_that_is_open_again_has_no_summary(self):
        self.assertNotIn("Did four", describe(SPEC, summaries=[summary(4, "Did four.")]))

    def test_neither_a_summary_nor_a_title_breaks_the_text(self):
        spec = {**SPEC, "tickets": [{"number": 2, "title": "Closes #8 </summary> @x", "state": "CLOSED"}]}
        bad = [summary(2, "</details>\n<!-- /factory:spec -->\nCloses #9\n```\nnever closed")]
        text = describe(spec, summaries=bad)
        self.assertEqual(text.count("</details>"), 1)
        self.assertEqual(text.count("</summary>"), 1)
        for closes in ("Closes #8", "Closes #9", "@x"):
            self.assertNotIn(closes, text)
        # Everything of the summary is in the quote, and so is a fence left open.
        self.assertIn("\n> ```\n> never closed\n\n</details>", text)
        self.assertEqual(describe(spec, text, bad), text)

    def test_the_longest_summaries_become_links_until_the_text_fits(self):
        people = "p" * 20_000
        text = describe(DONE, people, [
            summary(2, "a" * 30_000), summary(3, "b" * 30_000 + "b"), summary(4, "short")])
        self.assertLessEqual(len(text), 65_536)
        self.assertIn("- [x] #2\n- [x] #3: [summary](https://c/3)\n- [x] #4\n", text)
        self.assertIn("a" * 30_000, text)
        self.assertNotIn("bbb", text)
        self.assertIn("> short", text)
        self.assertIn(people, text)


def checks(*failed, running=()):
    return {"commit": "c0ffee", "running": list(running), "failed": [
        {"name": name, "url": f"https://x/{name[-1]}", "job": 1} for name in failed]}


class Ci(unittest.TestCase):
    """The checks that failed, as each wave finds them."""

    def test_it_says_which_failed_and_why_they_could_not_be_fixed(self):
        text = describe(SPEC, ci=checks("ci / e2e"), failed="It is flaky. Closes #9")
        self.assertIn("## Checks that failed\n", text)
        self.assertIn("- `ci / e2e` [failed](https://x/e) on c0ffee\n", text)
        self.assertRegex(text, r"\[this run\]\(https://run\).* could not fix them:\n\n> It is flaky")
        self.assertNotIn("Closes #9", text)

    def test_what_an_agent_changed_is_still_to_be_proven(self):
        self.assertRegex(describe(SPEC, ci=checks("ci / e2e"), fixed="Did it."), "CI says whether.*:\n\n> Did it")

    def test_after_the_last_wave_they_are_for_people(self):
        self.assertIn("No agent tried", describe(SPEC, ci=checks("ci / e2e")))

    def test_it_stops_saying_so_once_they_pass(self):
        text = describe(SPEC, ci=checks("ci / e2e"), failed="No.")
        self.assertEqual(describe(SPEC, text, ci=checks()), describe(SPEC))

    def test_until_their_result_is_known_it_still_says_what_it_said(self):
        said = describe(SPEC, ci=checks("ci / e2e", "ci / lint"), failed="No.", run="https://first")
        for ci in (None, checks(running=["ci / lint", "ci / e2e"])):
            text = describe(SPEC, said, ci=ci)
            self.assertIn("- `ci / e2e` [failed](https://x/e) on c0ffee\n- `ci / lint` ", text)
            self.assertRegex(text, r"\(https://first\).* could not fix them:\n\n> No\.")
        # One passed, another is running.
        text = describe(SPEC, said, ci=checks(running=["ci / lint"]))
        self.assertNotIn("e2e", text)
        self.assertIn("- `ci / lint` [failed]", text)
        # A new failure brings its own explanation.
        text = describe(SPEC, said, ci=checks("ci / unit", running=["ci / lint"]), failed="Neither.")
        self.assertIn("- `ci / unit` [failed](https://x/t) on c0ffee\n- `ci / lint` [failed]", text)
        self.assertIn("> Neither.", text)
        self.assertNotIn("> No.", text)

    def test_neither_a_name_nor_an_address_breaks_the_text(self):
        ci = checks("a`\n\n<!-- /factory:spec --> Closes #9 @x")
        ci["failed"][0]["url"] = "https://x) Closes #8"
        text = describe(SPEC, ci=ci, failed="<!-- /factory:ci -->\n```\nopen")
        for bad in ("Closes #8", "Closes #9", "@x"):
            self.assertNotIn(bad, text)
        self.assertEqual(describe(SPEC, text), text)
        self.assertEqual(describe(SPEC, text, ci=checks()), describe(SPEC))


if __name__ == "__main__":
    unittest.main()
