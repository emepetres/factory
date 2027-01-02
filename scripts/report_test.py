"""Tests of report.py: the two files that the agent left go in, and the comment comes out."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

LIMIT = 65_536  # What GitHub takes in a comment.


class Report(unittest.TestCase):
    def run_script(self, answer, report):
        with tempfile.TemporaryDirectory() as directory:
            for name, text in (("answer.md", answer), ("report.md", report)):
                if text is not None:
                    Path(directory, name).write_text(text, encoding="utf-8")
            return subprocess.run(
                [sys.executable, Path(__file__).with_name("report.py"), directory, "research", "https://run"],
                capture_output=True, encoding="utf-8")

    def comment(self, answer="**Yes**, it does.", report="It does ([docs](https://x.com/docs))."):
        result = self.run_script(answer, report)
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


if __name__ == "__main__":
    unittest.main()
