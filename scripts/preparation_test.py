"""Tests of preparation.py: what the agent left goes in, and only the answer is looked at."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


def ticket(number, *blockers, **fields):
    return {"number": number, "title": f"Ticket {number}", "body": "What to build.",
            "label": "ready-for-agent", "blockers": list(blockers), **fields}


class Preparation(unittest.TestCase):
    def check(self, notes="Reuse `x`.", tickets=None, split=True):
        """`tickets` is what the file has: text as it is, and anything else as JSON."""
        with tempfile.TemporaryDirectory() as directory:
            if notes is not None:
                Path(directory, "notes.md").write_text(notes, encoding="utf-8")
            if tickets is not None:
                text = tickets if isinstance(tickets, str) else json.dumps(tickets)
                Path(directory, "tickets.json").write_text(text, encoding="utf-8")
            return subprocess.run(
                [sys.executable, Path(__file__).with_name("preparation.py"), directory,
                 *(["--split"] if split else [])], capture_output=True, text=True)

    def assert_rejected(self, result, *errors):
        self.assertEqual(result.returncode, 1, result.stderr)
        for error in errors:
            self.assertIn(error, result.stdout)
        self.assertTrue(all(line.startswith("::error::") for line in result.stdout.splitlines()))

    def test_notes_and_tickets_that_hold_together_are_accepted(self):
        tickets = [ticket(1), ticket(2, 1), ticket(3, 1, 2, label="ready-for-human")]
        result = self.check(tickets=tickets)
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)

    def test_a_spec_that_has_tickets_only_needs_notes(self):
        self.assertEqual(self.check(split=False).returncode, 0)
        # It had no reason to write them, and nobody will read them.
        self.assertEqual(self.check(tickets="nonsense", split=False).returncode, 0)

    def test_notes_are_always_needed(self):
        for notes in (None, " \n"):
            self.assert_rejected(self.check(notes, [ticket(1)]), "notes.md is missing or empty")

    def test_notes_that_do_not_fit_in_a_comment_are_rejected(self):
        self.assert_rejected(self.check("x" * 65_000, split=False), "notes.md is too long")

    def test_nothing_carries_a_mark_of_the_factory(self):
        mark = "Hello <!-- factory:findings -->"
        self.assert_rejected(self.check(mark, split=False), "notes.md has a mark of the factory")
        self.assert_rejected(self.check(tickets=[ticket(1, body=mark)]),
                             "ticket 1: its body has a mark of the factory")

    def test_a_split_needs_a_list_with_tickets(self):
        for tickets in (None, "{not json", {"tickets": []}, [], "[NaN", [1], [None]):
            with self.subTest(tickets):
                self.assert_rejected(self.check(tickets=tickets), "tickets.json")

    def test_every_field_has_to_be_what_it_should(self):
        wrong = {
            "number": ["1", 0, 1.5, True, None, [1]],
            "title": ["", " ", "two\nlines", "x" * 257, 3],
            "body": ["", "x" * 65_000, None],
            "label": ["bug", "factory:implement", None, ["ready-for-agent"]],
            "blockers": [None, 1, ["1"], [True], [1, 1], [{"number": 1}]],
        }
        for field, values in wrong.items():
            for value in values:
                with self.subTest(field=field, value=str(value)[:20]):
                    bad = {**ticket(2), field: value}
                    self.assert_rejected(self.check(tickets=[ticket(1), bad]), f"its {field}")
            with self.subTest(missing=field):
                bad = {k: v for k, v in ticket(2).items() if k != field}
                self.assert_rejected(self.check(tickets=[ticket(1), bad]), f"its {field}")

    def test_what_the_plan_rejects_is_rejected(self):
        self.assert_rejected(
            self.check(tickets=[ticket(1, 2), ticket(2, 1), ticket(3, 9), ticket(3)]),
            "cycle: 1, 2", "blocked by 9", "numbered 3")

    def test_more_tickets_than_github_can_link_are_rejected(self):
        self.assertEqual(self.check(tickets=[ticket(n) for n in range(1, 51)]).returncode, 0)
        self.assert_rejected(
            self.check(tickets=[ticket(n) for n in range(1, 52)]), "more than 50 tickets")


if __name__ == "__main__":
    unittest.main()
