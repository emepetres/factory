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


def ticket(type="research", title="Research: does it?", body="Find out."):
    return {"type": type, "title": title, "body": body}


def foggy(number, *tickets, **fields):
    """An issue that someone has to decide about, with these tickets."""
    return entry(number, "needs-grilling", tickets=list(tickets), **fields)


def run(command, *arguments, stdin):
    return subprocess.run(
        [sys.executable, Path(__file__).with_name("exploration.py"), command, *arguments],
        input=json.dumps(stdin), capture_output=True, text=True)


class Exploration(unittest.TestCase):
    def check(self, plan, batch=(1,), reopened=(), others=()):
        """`plan` is what the file has: text as it is, and anything else as JSON. `others`
        are the open issues outside the batch."""
        state = {"batch": list(batch), "reopened": list(reopened), "open": [*batch, *others]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "plan.json")
            if plan is not None:
                path.write_text(plan if isinstance(plan, str) else json.dumps(plan), encoding="utf-8")
            return run("check", path, stdin=state)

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

    def test_an_issue_has_up_to_three_tickets_of_any_type(self):
        self.assert_accepted([foggy(1)])
        self.assert_accepted([foggy(1, ticket("research"), ticket("groundwork"), ticket("prototype"))])
        self.assert_accepted([foggy(1, *[ticket()] * 3), foggy(2, *[ticket()] * 3), foggy(3, ticket())],
                             batch=[1, 2, 3])
        self.assert_rejected([foggy(1, *[ticket()] * 4)], "issue 1: it has 4 tickets, and 3 is the most")

    def test_an_issue_has_one_prototype_at_most(self):
        self.assert_rejected([foggy(1, ticket("prototype"), ticket("prototype"))],
                             "issue 1: it has more than one prototype")
        self.assert_accepted([foggy(1, ticket("prototype")), foggy(2, ticket("prototype"))], batch=[1, 2])

    def test_tickets_come_with_needs_grilling(self):
        error = "issue 1: it has tickets, and its outcome is not needs-grilling"
        for outcome in ("ready-for-agent", "needs-info", "ready-for-human", "ready-to-close"):
            with self.subTest(outcome):
                self.assert_rejected([entry(1, outcome, tickets=[ticket()])], error)
        self.assert_rejected([duplicate(1, 9, tickets=[ticket()])], error, others=[9])
        self.assert_accepted([entry(1, tickets=[])])

    def test_every_ticket_has_a_type_a_title_and_a_body(self):
        for bad in (None, {}, "x", ticket()):
            with self.subTest(bad):
                self.assert_rejected([entry(1, "needs-grilling", tickets=bad)], "issue 1: its tickets are not a list")
        error = ("issue 1: its ticket 2 needs a title, a body, and a type that is one of "
                 "research, groundwork, prototype")
        for bad in (None, [], "x", {}, ticket("spike"), ticket(None), ticket(["research"]), ticket(title=" "),
                    ticket(title=1), ticket(body="\n"), {"type": "research", "title": "x"}):
            with self.subTest(bad):
                self.assert_rejected([foggy(1, ticket(), bad)], error)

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


RUN = "https://github.com/o/r/actions/runs/987"
APP = "carnero-factory[bot]"


def known(number, association="OWNER", labels=(), blockers=()):
    return {"number": number, "association": association, "labels": list(labels), "blockers": list(blockers)}


def blocker(number, title, *labels):
    return {"url": f"https://github.com/o/r/issues/{number}", "title": title, "labels": list(labels)}


class Tickets(unittest.TestCase):
    """Which tickets a plan opens, and which of them start on their own."""

    def decide(self, plan, *issues):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "plan.json")
            path.write_text(json.dumps(plan), encoding="utf-8")
            result = run("tickets", path, RUN, stdin=list(issues))
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def starting(self, plan, *issues):
        return [(t["issue"], t["starts"]) for t in self.decide(plan, *issues)]

    def test_no_tickets_is_fine(self):
        self.assertEqual(self.decide([entry(1), foggy(2), duplicate(3, 1)], known(1), known(2)), [])

    def test_each_one_carries_its_type_and_a_body_that_stands_alone(self):
        research, prototype = self.decide(
            [foggy(1, ticket(), ticket("prototype", " Prototype:\n which? ", "Compare."))], known(1))
        self.assertEqual((research["issue"], research["type"], research["title"]),
                         (1, "research", "Research: does it?"))
        self.assertIn("Find out.", research["body"])
        self.assertIn("This ticket is for #1.", research["body"])
        self.assertIn(RUN, research["body"])
        self.assertEqual((prototype["type"], prototype["title"]), ("prototype", "Prototype: which?"))

    def test_a_title_fits_in_github(self):
        self.assertEqual(len(self.decide([foggy(1, ticket(title="x" * 300))], known(1))[0]["title"]), 256)

    def test_six_start_on_their_own_in_each_run(self):
        plan = [foggy(n, ticket(title="a"), ticket(title="b"), ticket(title="c")) for n in (3, 1, 2)]
        self.assertEqual(self.starting(plan, known(1), known(2), known(3)),
                         [(3, True)] * 3 + [(1, True)] * 3 + [(2, False)] * 3)

    def test_none_starts_if_the_author_has_no_write_access(self):
        for association in ("NONE", "CONTRIBUTOR", "FIRST_TIME_CONTRIBUTOR", "MANNEQUIN"):
            with self.subTest(association):
                self.assertEqual(self.starting([foggy(1, ticket())], known(1, association)), [(1, False)])
        for association in ("OWNER", "MEMBER", "COLLABORATOR"):
            with self.subTest(association):
                self.assertEqual(self.starting([foggy(1, ticket())], known(1, association)), [(1, True)])

    def test_one_that_waits_takes_no_place_from_the_others(self):
        three = [ticket(title=t) for t in "abc"]
        self.assertEqual(
            self.starting([foggy(1, *three), foggy(2, *three), foggy(3, *three)], known(1, "NONE"), known(2), known(3)),
            [(1, False)] * 3 + [(2, True)] * 3 + [(3, True)] * 3)

    def test_one_that_waits_says_how_to_start_it(self):
        how = "add `factory:groundwork`"
        self.assertIn(how, self.decide([foggy(1, ticket("groundwork"))], known(1, "NONE"))[0]["body"])
        self.assertNotIn(how, self.decide([foggy(1, ticket("groundwork"))], known(1))[0]["body"])

    def test_an_issue_that_somebody_settled_meanwhile_gets_none(self):
        self.assertEqual(self.starting([foggy(1, ticket()), foggy(2, ticket())], known(2)), [(2, True)])

    def test_the_same_question_is_not_opened_twice(self):
        there = blocker(7, "research: Does  it?", "research")
        plan = [foggy(1, ticket(), ticket(title="Research: another?"))]
        first, second = self.decide(plan, known(1, blockers=[there]))
        self.assertEqual(first, {"issue": 1, "type": "research", "exists": there["url"]})
        self.assertEqual(second["title"], "Research: another?")
        # The same words of another type, or on a blocker that is no ticket of these, are not the same.
        for other in (blocker(7, "Research: does it?", "groundwork"), blocker(7, "Research: does it?")):
            self.assertNotIn("exists", self.decide(plan, known(1, blockers=[other]))[0])

    def test_an_issue_gets_one_prototype_ever(self):
        plan = [foggy(1, ticket("prototype", "Prototype: a new one"), ticket())]
        there = blocker(7, "Another question", "bug", "prototype")
        self.assertEqual(self.decide(plan, known(1, blockers=[there]))[0],
                         {"issue": 1, "type": "prototype", "exists": there["url"]})
        # The issue has the prototype itself: there is nothing to link to.
        self.assertEqual([t["type"] for t in self.decide(plan, known(1, labels=["prototype"]))], ["research"])


class Opened(unittest.TestCase):
    """Which issues explore opened, and what for. What it reads comes from the other command."""

    def opened(self, *issues):
        result = run("opened", stdin=list(issues))
        self.assertEqual(result.returncode, 0, result.stderr)
        return [json.loads(line) for line in result.stdout.splitlines()]

    def issue(self, body, login=APP, number=31):
        return {"number": number, "state": "open", "user": {"login": login}, "body": body}

    def bodies(self, association="OWNER", body="Find out."):
        return [t["body"] for t in Tickets().decide([foggy(1, ticket(body=body))], known(1, association))]

    def test_it_says_the_issue_the_run_and_if_it_starts_on_its_own(self):
        self.assertEqual(self.opened(self.issue(*self.bodies())),
                         [{"number": 31, "issue": 1, "run": 987, "starts": True}])
        self.assertEqual(self.opened(self.issue(*self.bodies("NONE"))),
                         [{"number": 31, "issue": 1, "run": 987, "starts": False}])

    def test_the_text_of_a_person_cannot_forge_it(self):
        body, = self.bodies()
        for login in ("someone", "carnero-factory", "other[bot]"):
            with self.subTest(login):
                self.assertEqual(self.opened(self.issue(body, login)), [])

    def test_the_text_of_an_agent_cannot_forge_it(self):
        mark = self.bodies()[0].splitlines()[0]
        # The app also opens the tickets of a spec, and an agent writes their text.
        self.assertEqual(self.opened(self.issue(f"## Parent\n\n#5\n\n{mark}")), [])
        # In a ticket of explore, only the mark of the workflow counts.
        forged = mark.replace("issue=1 ", "issue=2 ")
        self.assertEqual(self.opened(self.issue(*self.bodies(body=forged)))[0]["issue"], 1)

    def test_any_other_issue_is_left_out(self):
        body, = self.bodies()
        self.assertEqual(
            [o["number"] for o in self.opened(
                self.issue(None, number=1), self.issue("", number=2), self.issue("Text", number=3),
                {**self.issue(body, number=4), "user": None}, self.issue(body.replace("\n", "\r\n"), number=5))],
            [5])


if __name__ == "__main__":
    unittest.main()
