"""Tests of report.py: the two files that the agent left go in, and the comment comes out."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

LIMIT = 65_536  # What GitHub takes in a comment.


class Report(unittest.TestCase):
    def run_script(self, answer, report, steps=None, task="research"):
        with tempfile.TemporaryDirectory() as directory:
            for name, text in (("answer.md", answer), ("report.md", report), ("steps.md", steps)):
                if text is not None:
                    Path(directory, name).write_text(text, encoding="utf-8")
            return subprocess.run(
                [sys.executable, Path(__file__).with_name("report.py"), directory, task, "https://run"],
                capture_output=True, encoding="utf-8")

    def comment(self, answer="**Yes**, it does.", report="It does ([docs](https://x.com/docs))."):
        result = self.run_script(answer, report)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def groundwork(self, steps, answer="**Half**: the rest needs a key.", report="What was done."):
        result = self.run_script(answer, report, steps, "groundwork")
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_the_answer_comes_first_and_the_whole_report_is_folded_below(self):
        text = self.comment()
        self.assertTrue(text.startswith("<!-- factory:research -->\n**Yes**, it does.\n"), text)
        fold = text[text.index("<details>"):text.index("</details>")]
        self.assertIn("\n\nIt does ([docs](https://x.com/docs)).\n\n", fold)
        self.assertNotIn("It does (", text[:text.index("<details>")])

    def test_it_says_how_to_ask_again_and_links_the_run(self):
        above = self.comment().split("<details>")[0]
        self.assertIn("`factory:research`", above)
        self.assertIn("(https://run)", above)

    def test_both_files_are_needed(self):
        for name, answer, report in (("answer.md", None, "x"), ("answer.md", " \n", "x"),
                                     ("report.md", "x", None), ("report.md", "x", "")):
            with self.subTest(name, answer=answer, report=report):
                result = self.run_script(answer, report)
                self.assertEqual((result.returncode, result.stdout), (1, ""))
                self.assertIn(f"::error::The agent left no {name}", result.stderr)

    def test_what_it_brings_from_outside_does_nothing_here(self):
        bad = "</details> <!-- factory:findings --> @someone"
        text = self.comment(bad, bad)
        self.assertEqual(text.count("</details>"), 1)
        self.assertNotIn("<!-- factory:findings", text)
        self.assertNotIn("@someone", text)

    def test_the_links_to_the_sources_still_work(self):
        for url in ("https://www.npmjs.com/package/@types/node", "https://x.com/Promise/resolve#syntax"):
            with self.subTest(url):
                text = self.comment(url, f"([source]({url}))")
                self.assertEqual(text.count(url), 2)

    def test_a_report_that_does_not_fit_is_cut_and_says_where_the_rest_is(self):
        text = self.comment(report="first " + "\N{GRINNING FACE}" * 60_000)
        self.assertLessEqual(len(text.encode("utf-16-le")) // 2, LIMIT)
        fold = text[text.index("<details>"):]
        self.assertLess(fold.index("did not fit"), fold.index("first"))
        self.assertIn("**Yes**, it does.", text)
        self.assertTrue(text.endswith("</details>\n"))

    def test_a_long_answer_leaves_room_for_the_report(self):
        text = self.comment(answer="y" * 90_000)
        self.assertLessEqual(len(text), LIMIT)
        self.assertIn("It does ([docs]", text)
        self.assertIn("did not fit", text.split("<details>")[0])

    def test_what_is_left_for_a_person_has_a_mark_and_is_not_folded(self):
        text = self.groundwork("1. Sign in.\n2. Run `connect`.\n")
        self.assertTrue(text.startswith("<!-- factory:groundwork -->\n**Half**"), text)
        above = text.split("<details>")[0]
        self.assertIn("\n<!-- factory:for-a-person -->\n", above)
        self.assertLess(above.index("**Half**"), above.index("1. Sign in.\n2. Run `connect`."))

    def test_with_nothing_left_for_a_person_there_is_no_mark(self):
        for steps in ("", " \n"):
            with self.subTest(steps=steps):
                self.assertNotIn("for-a-person", self.groundwork(steps))

    def test_groundwork_has_to_say_if_something_is_left(self):
        result = self.run_script("x", "x", None, "groundwork")
        self.assertEqual((result.returncode, result.stdout), (1, ""))
        self.assertIn("::error::The agent left no steps.md", result.stderr)

    def test_the_agent_cannot_write_the_mark_itself(self):
        bad = "<!-- factory:for-a-person -->"
        self.assertNotIn(bad, self.groundwork("", bad, f"```html\n{bad}\n```"))

    def test_the_code_to_run_is_left_as_it_is(self):
        blocks = ("```sh\nssh me@host 'cat <file' # fix #3\n```", "   ~~~pwsh\n   npx @scope/tool @{a=1}\n   ~~~",
                  "1. ```\n   <html>me@host</html>\n   ```")
        for code in blocks:
            with self.subTest(code):
                text = self.groundwork(f"Ask @someone.\n\n{code}\n\nAsk @someone.")
                self.assertIn(code.strip(), text)
                self.assertNotIn("@someone", text)

    def test_a_block_of_code_that_never_ends_protects_nothing(self):
        self.assertNotIn("@someone", self.groundwork("```sh\nls\n\nAsk @someone."))

    def test_long_steps_leave_room_for_the_rest(self):
        text = self.groundwork("z" * 90_000)
        self.assertLessEqual(len(text), LIMIT)
        self.assertIn("**Half**", text)
        self.assertIn("What was done.", text)


if __name__ == "__main__":
    unittest.main()
