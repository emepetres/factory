"""Tests of exploration.py: the plan and the state go in, and only the answer is looked at."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


def entry(number, outcome="ready-for-agent", **fields):
    spec = {"spec": False} if outcome == "needs-grilling" else {}
    return {"number": number, "outcome": outcome, "comment": "What was found.", **spec, **fields}


def duplicate(number, original, **fields):
    return {"number": number, "duplicate_of": original, "comment": "The same.", **fields}


PROTOTYPE = {"title": "Prototype: how should it look?", "body": "Compare two."}


class Exploration(unittest.TestCase):
    def check(self, plan, batch=(1,), reopened=(), others=()):
        """`plan` is what the file has: text as it is, and anything else as JSON. `others`
        are the open issues outside the batch."""
        state = {"batch": list(batch), "reopened": list(reopened), "open": [*batch, *others]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "plan.json")
            if plan is not None:
                path.write_text(plan if isinstance(plan, str) else json.dumps(plan), encoding="utf-8")
            return subprocess.run(
                [sys.executable, Path(__file__).with_name("exploration.py"), path],
                input=json.dumps(state), capture_output=True, text=True)

    def assert_accepted(self, plan, **state):
        result = self.check(plan, **state)
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)

    def assert_rejected(self, plan, *errors, **state):
        """These errors, in this order, and no others."""
        result = self.check(plan, **state)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [f"::error::{e}" for e in errors])

    def assert_rejected_for(self, plan, error):
        result = self.check(plan)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(error, result.stdout)
        self.assertTrue(all(line.startswith("::error::") for line in result.stdout.splitlines()))

    def test_each_outcome_is_accepted(self):
        for outcome in ("ready-for-agent", "needs-grilling", "needs-info", "ready-for-human",
                        "ready-to-close"):
            with self.subTest(outcome):
                self.assert_accepted([entry(1, outcome)])

    def test_the_order_and_any_other_field_do_not_matter(self):
        self.assert_accepted([entry(3), entry(1, notes="x"), entry(2)], batch=[1, 2, 3])

    def test_it_has_to_be_one_list(self):
        for plan in (None, "", "{not json", "[] []", {"number": 1}, "null"):
            with self.subTest(plan):
                self.assert_rejected_for(plan, "plan.json")

    def test_every_entry_has_to_be_an_object(self):
        for bad in (1, None, "x", []):
            with self.subTest(bad):
                self.assert_rejected([entry(1), bad], "plan.json: entry 2 is not an object")

    def test_every_field_has_to_be_what_it_should(self):
        wrong = {
            "number": ["1", None, True, [1]],
            "comment": ["", " \n", None, 3],
            "outcome": ["bug", "", None, 1, ["ready-for-agent"]],
        }
        for field, values in wrong.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    self.assert_rejected_for([{**entry(1), field: value}], f"its {field}")
            with self.subTest(missing=field):
                self.assert_rejected_for(
                    [{k: v for k, v in entry(1).items() if k != field}], f"its {field}")

    def test_everything_malformed_is_named_at_once(self):
        self.assert_rejected(
            [entry(1, comment=""), entry(2, "later")],
            "issue 1: its comment is missing or empty",
            "issue 2: its outcome is not one of ready-for-agent, needs-grilling, needs-info, "
            "ready-for-human, ready-to-close", batch=[1, 2])

    def test_it_has_one_entry_for_each_issue_of_the_batch(self):
        for plan in ([], [entry(1)], [entry(1), entry(2), entry(3)], [entry(1), entry(2), entry(2)]):
            with self.subTest(plan):
                self.assert_rejected(plan, "It needs one entry for each of [1, 2].", batch=[1, 2])

    def test_needs_grilling_says_whether_it_expects_a_spec(self):
        for spec in (True, False):
            with self.subTest(spec):
                self.assert_accepted([entry(1, "needs-grilling", spec=spec)])
        error = "issue 1: its outcome is needs-grilling, and its spec is not true or false"
        for bad in (None, "true", "", 1, 0, []):
            with self.subTest(bad):
                self.assert_rejected([entry(1, "needs-grilling", spec=bad)], error)
        self.assert_rejected([{"number": 1, "outcome": "needs-grilling", "comment": "x"}], error)

    def test_a_prototype_comes_with_needs_grilling(self):
        self.assert_accepted([entry(1, "needs-grilling", prototype=PROTOTYPE)])
        error = "issue 1: it has a prototype, and its outcome is not needs-grilling"
        self.assert_rejected([entry(1, prototype=PROTOTYPE)], error)
        self.assert_rejected([duplicate(1, 9, prototype=PROTOTYPE)], error, others=[9])

    def test_a_prototype_has_a_title_and_a_body(self):
        for bad in (None, [], "x", {}, {**PROTOTYPE, "title": " "}, {**PROTOTYPE, "title": 1},
                    {"title": "Prototype: x"}, {**PROTOTYPE, "body": "\n"}):
            with self.subTest(bad):
                self.assert_rejected([entry(1, "needs-grilling", prototype=bad)],
                                     "issue 1: its prototype needs a title and a body")

    def test_a_duplicate_points_at_an_older_issue_of_the_batch(self):
        self.assert_accepted([entry(1), duplicate(2, 1), duplicate(3, 1)], batch=[1, 2, 3])
        for plan in ([duplicate(1, 2), entry(2)], [duplicate(1, 1), entry(2)]):
            original = plan[0]["duplicate_of"]
            self.assert_rejected(
                plan, f"#{original}, which #1 duplicates, is newer or a duplicate too.", batch=[1, 2])

    def test_a_duplicate_does_not_point_at_another(self):
        self.assert_rejected(
            [duplicate(1, 9), duplicate(2, 1)],
            "#1, which #2 duplicates, is newer or a duplicate too.", batch=[1, 2], others=[9])

    def test_a_duplicate_outside_the_batch_points_at_an_open_issue(self):
        self.assert_accepted([duplicate(1, 9)], others=[9])
        # It may be newer: the one outside is never closed.
        self.assert_accepted([duplicate(5, 9)], batch=[5], others=[9])
        self.assert_rejected([duplicate(1, 9), duplicate(2, 9)],
                             "#9, which has a duplicate in the batch, is not an open issue.",
                             batch=[1, 2], others=[8])

    def test_a_duplicate_has_a_number_and_no_outcome(self):
        for bad in ("1", None, True):
            with self.subTest(bad):
                self.assert_rejected([duplicate(1, bad)], "issue 1: its duplicate_of is not a number")
        for outcome in ("ready-to-close", None):
            self.assert_rejected([duplicate(1, 9, outcome=outcome)],
                                 "issue 1: it has both duplicate_of and outcome", others=[9])
        self.assert_rejected([duplicate(1, 9, comment="")],
                             "issue 1: its comment is missing or empty", others=[9])

    def test_a_reopened_issue_is_no_duplicate(self):
        self.assert_accepted([entry(1), duplicate(2, 1)], batch=[1, 2], reopened=[1])
        self.assert_rejected([entry(1), duplicate(2, 1)], "#2 was reopened by a person.",
                             batch=[1, 2], reopened=[2])

    def test_every_broken_rule_is_named_at_once(self):
        self.assert_rejected(
            [duplicate(2, 9)],
            "It needs one entry for each of [1, 2].",
            "#2 was reopened by a person.",
            "#9, which has a duplicate in the batch, is not an open issue.",
            batch=[1, 2], reopened=[2])


if __name__ == "__main__":
    unittest.main()
