"""Tests of describe.py: a text goes in and the new one comes out."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

SPEC = {"number": 1, "tickets": [
    {"number": 2, "state": "CLOSED"}, {"number": 3, "state": "CLOSED"}, {"number": 4, "state": "OPEN"}]}


def describe(spec, body=""):
    result = subprocess.run(
        [sys.executable, Path(__file__).with_name("describe.py"), json.dumps(spec), "https://run"],
        input=body.encode(), capture_output=True, check=True)
    return result.stdout.decode().replace("\r\n", "\n")


class Describe(unittest.TestCase):
    def test_it_closes_the_spec_and_the_tickets_that_are_in(self):
        self.assertIn("Closes #1, closes #2, closes #3.", describe(SPEC))

    def test_it_lists_every_ticket_and_says_which_are_in(self):
        self.assertIn("- [x] #2\n- [x] #3\n- [ ] #4\n", describe(SPEC))

    def test_the_next_wave_rewrites_its_part_and_keeps_what_people_wrote(self):
        first = describe(SPEC)
        edited = f"Look at café first.\n\n{first}\nAnd this last."
        later = {**SPEC, "tickets": [{**t, "state": "closed"} for t in SPEC["tickets"]]}
        self.assertEqual(
            describe(later, edited), f"Look at café first.\n\n{describe(later)}\nAnd this last.")

    def test_it_adds_its_part_again_if_someone_deleted_it(self):
        text = describe(SPEC, "Only this.")
        self.assertTrue(text.startswith("Only this.\n\n"))
        self.assertIn("Closes #1", text)


if __name__ == "__main__":
    unittest.main()
