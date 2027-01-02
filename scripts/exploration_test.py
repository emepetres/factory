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


def known(number, association="OWNER", labels=(), blockers=(), returns=0):
    return {"number": number, "association": association, "labels": list(labels), "blockers": list(blockers),
            "returns": returns}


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

    def test_the_second_return_opens_none(self):
        plan = [foggy(1, ticket()), foggy(2, ticket())]
        self.assertEqual(self.starting(plan, known(1, returns=1), known(2)), [(1, True), (2, True)])
        for returns in (2, 3):
            refused, other = self.decide(plan, known(1, returns=returns), known(2))
            self.assertEqual(refused, {"issue": 1, "type": "research", "refused": "Research: does it?"})
            self.assertTrue(other["starts"])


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


def at(minute):
    return f"2027-01-01T{10 + minute // 60:02}:{minute % 60:02}:00Z"


def added(minute, label, by="github-actions[bot]"):
    return {"created_at": at(minute), "event": "labeled", "label": {"name": label}, "actor": {"login": by}}


def removed(minute, label, by="github-actions[bot]"):
    return {**added(minute, label, by), "event": "unlabeled"}


def explored(asked, taken, by="javi"):
    """Somebody asked to explore the issue, and a run took it."""
    return [added(asked, "factory:explore", by), removed(taken, "factory:explore")]


def ran(asked, started, ended=None, type="research", by=APP):
    """What a run leaves in the events of a ticket. Without an end, it is still running."""
    events = [added(asked, f"factory:{type}", by), added(started, "factory:in-progress"),
              removed(started, f"factory:{type}")]
    return events + ([removed(ended, "factory:in-progress")] if ended is not None else [])


def opened(number, *events, labels=(), run=987, starts=True, issue=1, at_minute=5, state="open"):
    """A ticket of explore, with the labels that its events left."""
    there = {"research"}
    for event in events:
        (there.add if event["event"] == "labeled" else there.discard)(event["label"]["name"])
    how = "alone" if starts else "by-label"
    return {"number": number, "state": state, "created_at": at(at_minute), "user": {"login": APP},
            "labels": [{"name": name} for name in sorted(there | set(labels))], "events": list(events),
            "body": f"<!-- factory:opened-by-explore issue={issue} run={run} starts={how} -->\nFind out."}


class ComeBack(unittest.TestCase):
    """Whether explore comes back to issue 1. A person asked for the first pass, which took the
    issue at minute 1, opened the tickets at 5 and started them at 6."""

    def answer(self, *tickets, events=None, labels=("needs-grilling",), state="open", now=60):
        events = explored(0, 1) if events is None else events
        issue = {"number": 1, "state": state, "labels": [{"name": name} for name in labels]}
        result = run("come-back", stdin={
            "now": at(now), "issue": issue, "blockers": list(tickets),
            "events": {"1": events, **{str(t["number"]): t["events"] for t in tickets if "events" in t}}})
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def assert_comes_back(self, *tickets, **state):
        answer = self.answer(*tickets, **state)
        self.assertEqual((answer["come_back"], answer["waiting"]), (True, False), answer)

    def assert_waits(self, *tickets, **state):
        answer = self.answer(*tickets, **state)
        self.assertEqual((answer["come_back"], answer["waiting"]), (False, True), answer)

    def assert_stays_away(self, *tickets, **state):
        answer = self.answer(*tickets, **state)
        self.assertEqual((answer["come_back"], answer["waiting"]), (False, False), answer)

    def test_it_comes_back_when_the_only_ticket_ends(self):
        self.assert_comes_back(opened(31, *ran(6, 7, 20), state="closed"))

    def test_a_sibling_still_running_holds_it(self):
        self.assert_waits(opened(31, *ran(6, 7, 20)), opened(32, *ran(6, 7)))

    def test_a_sibling_about_to_run_holds_it(self):
        self.assert_waits(opened(31, *ran(6, 7, 20)), opened(32, added(6, "factory:research", APP)))

    def test_one_that_explore_has_not_started_yet_holds_it_only_while_explore_runs(self):
        tickets = opened(31, *ran(6, 7, 20)), opened(32)
        self.assert_waits(*tickets, labels=["factory:in-progress"])
        # Explore ended, so it will not start it any more.
        self.assert_comes_back(*tickets, labels=["factory:blocked"])
        # And it may have died without taking the label off.
        self.assert_comes_back(*tickets, labels=["factory:in-progress"], now=500)

    def test_one_that_an_earlier_run_failed_to_start_does_not_hold_it(self):
        self.assert_stays_away(opened(31), labels=["factory:in-progress"], events=explored(0, 1) + explored(10, 11))

    def test_one_that_waits_for_a_person_does_not_hold_it(self):
        self.assert_comes_back(opened(31, *ran(6, 7, 20)), opened(32, starts=False))
        self.assert_comes_back(opened(31, *ran(6, 7, 20), labels=["ready-for-human"]))
        self.assert_comes_back(opened(31, *ran(6, 7, 20)), opened(32, starts=False), labels=["factory:in-progress"])

    def test_one_that_a_person_started_holds_it_until_it_ends(self):
        self.assert_waits(opened(31, *ran(6, 7, 20)), opened(32, *ran(10, 11, by="javi"), starts=False))
        self.assert_comes_back(opened(32, *ran(10, 11, 30, by="javi"), starts=False))

    def test_if_none_started_there_is_nothing_to_sum_up(self):
        self.assert_stays_away(opened(31), opened(32, starts=False))
        self.assert_stays_away()

    def test_one_that_failed_counts_as_finished(self):
        self.assert_comes_back(opened(31, *ran(6, 7, 20), added(20, "factory:blocked")))
        # Its first job failed: it never was in progress.
        self.assert_comes_back(opened(31, added(6, "factory:research", APP), removed(8, "factory:research")))

    def test_of_two_that_end_together_both_ask_until_explore_takes_it(self):
        both = opened(31, *ran(6, 7, 20)), opened(32, *ran(6, 7, 20))
        self.assert_comes_back(*both)
        asked = explored(0, 1) + [added(21, "factory:explore", APP)]
        self.assert_stays_away(*both, events=asked, labels=["factory:explore"])
        self.assert_stays_away(*both, events=asked + [removed(22, "factory:explore")], labels=["factory:in-progress"])

    def test_it_comes_back_once_for_each_pass(self):
        returned = explored(0, 1) + explored(21, 22, APP)
        for events in (
                ran(6, 7, 20) + ran(40, 41, 50, by="javi"),  # Somebody changed a prototype.
                ran(6, 7, 20) + [added(20, "factory:blocked"), removed(41, "factory:blocked")] + ran(40, 41, 50)):
            self.assert_stays_away(opened(31, *events), events=returned)
        # One that waited for a person, and started after the return.
        self.assert_stays_away(opened(31, *ran(6, 7, 20)), opened(32, *ran(40, 41, 50, by="javi"), starts=False),
                               events=returned)

    def test_each_pass_has_its_own_return(self):
        returned = explored(0, 1) + explored(21, 22, APP)
        first = opened(31, *ran(6, 7, 20))
        self.assert_waits(first, opened(41, *ran(26, 27), run=988), events=returned)
        self.assert_comes_back(first, opened(41, *ran(26, 27, 50), run=988), events=returned)
        # A person changing a prototype of the first pass does not hold the second.
        self.assert_comes_back(opened(31, *ran(6, 7, 20), *ran(40, 41, by="javi")),
                               opened(41, *ran(26, 27, 50), run=988), events=returned)
        self.assert_stays_away(first, opened(41, *ran(26, 27, 50), run=988), events=returned + explored(51, 52, APP))

    def test_exploring_again_while_tickets_run_is_not_their_return(self):
        again = explored(0, 1) + explored(10, 11)
        self.assert_comes_back(opened(31, *ran(6, 7, 20)), events=again)
        self.assert_comes_back(opened(30, *ran(6, 7, 9)), opened(31, *ran(6, 7, 20)), events=again)
        # With tickets of both passes, it waits for all.
        self.assert_waits(opened(31, *ran(6, 7, 20)), opened(41, *ran(16, 17), run=988), events=again)
        # If the person asks once they have all ended, that is the return.
        self.assert_stays_away(opened(31, *ran(6, 7, 20)), events=explored(0, 1) + explored(30, 31))

    def test_a_second_run_of_a_ticket_before_the_return_holds_it(self):
        twice = ran(6, 7, 20) + ran(25, 26, by="javi")
        self.assert_waits(opened(31, *twice))
        # Somebody explored meanwhile, without its result.
        self.assert_comes_back(opened(31, *twice, removed(50, "factory:in-progress")),
                               events=explored(0, 1) + explored(30, 31))

    def test_a_request_that_is_already_there_is_enough(self):
        self.assert_stays_away(opened(31, *ran(6, 7, 20)), labels=["factory:explore"],
                               events=explored(0, 1) + [added(15, "factory:explore", "javi")])

    def test_it_does_not_come_back_to_a_closed_issue(self):
        self.assert_stays_away(opened(31, *ran(6, 7, 20)), state="closed")
        self.assert_stays_away(opened(31, *ran(6, 7)), state="closed")

    def test_it_does_not_come_back_once_the_build_was_requested(self):
        for label in ("factory:implement", "factory:implement-spec"):
            with self.subTest(label):
                asked = added(10, label, "javi")
                self.assert_stays_away(opened(31, *ran(6, 7, 20)), events=explored(0, 1) + [asked])
                self.assert_stays_away(opened(31, *ran(6, 7, 20)),
                                       events=explored(0, 1) + [asked, removed(11, label)])
        # An earlier build, before somebody explored it again, says nothing about this.
        self.assert_comes_back(opened(31, *ran(16, 17, 20)),
                               events=[added(0, "factory:implement", "javi"), *explored(10, 11)])

    def test_one_that_never_ran_or_died_does_not_hold_it_for_ever(self):
        ended = opened(31, *ran(6, 7, 20))
        for stuck in (opened(32, added(6, "factory:research", APP)), opened(32, *ran(6, 7))):
            self.assertEqual(self.answer(ended, stuck, now=300)["stuck"], [])
            self.assert_waits(ended, stuck, now=300)
            self.assertEqual(self.answer(ended, stuck, now=400)["stuck"], [32])
            self.assert_comes_back(ended, stuck, now=400)
            self.assert_comes_back(stuck, now=400)
        # What counts is its last run.
        self.assert_waits(opened(31, *ran(6, 7, 20), *ran(390, 391)), now=400)

    def test_only_the_tickets_that_explore_opened_for_it_count(self):
        ended = opened(31, *ran(6, 7, 20))
        running = opened(32, *ran(6, 7))
        for other in ({**running, "user": {"login": "someone"}}, {**running, "body": "Another."},
                      opened(32, *ran(6, 7), issue=2)):
            self.assert_comes_back(ended, other)
            self.assert_stays_away({**other, "events": ran(6, 7, 20)})


class Returns(unittest.TestCase):
    """How many times in a row explore came back on its own, with the request it is about to take."""

    def returns(self, *events):
        result = run("returns", stdin=list(events))
        self.assertEqual(result.returncode, 0, result.stderr)
        return int(result.stdout)

    def test_each_request_of_the_app_counts(self):
        person, first, second = explored(0, 1), explored(21, 22, APP), [added(41, "factory:explore", APP)]
        self.assertEqual(self.returns(*person[:1]), 0)
        self.assertEqual(self.returns(*person, *first[:1]), 1)
        self.assertEqual(self.returns(*person, *first, *second), 2)

    def test_a_person_starts_the_count_again(self):
        self.assertEqual(self.returns(*explored(0, 1), *explored(21, 22, APP), *explored(30, 31)), 0)
        self.assertEqual(self.returns(*explored(0, 1), *explored(21, 22, APP), *explored(30, 31),
                                      *explored(41, 42, APP)), 1)
        # Somebody takes off the request of the app and adds their own.
        self.assertEqual(self.returns(*explored(0, 1), added(21, "factory:explore", APP),
                                      removed(22, "factory:explore", "javi"), added(23, "factory:explore", "javi")), 0)

    def test_only_who_added_this_label_counts(self):
        self.assertEqual(self.returns(*explored(0, 1), added(20, "factory:explore", APP),
                                      added(21, "bug", "javi"), removed(22, "factory:explore", "javi")), 1)
        self.assertEqual(self.returns({"created_at": at(0), "event": "closed", "actor": None}), 0)


if __name__ == "__main__":
    unittest.main()
