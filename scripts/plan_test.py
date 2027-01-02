"""Tests of plan.py: the state of a spec goes in, and only the decision is looked at."""

import json
import subprocess
import sys
import unittest
from pathlib import Path


def run(command, tickets):
    result = subprocess.run(
        [sys.executable, Path(__file__).with_name("plan.py"), command],
        input=json.dumps(tickets), capture_output=True, text=True, check=True,
    )
    return json.loads(result.stdout)


def ticket(number, *blockers, state="open", labels=()):
    """A blocker is a number, which is open, or a (number, state) pair."""
    pairs = [b if isinstance(b, tuple) else (b, "open") for b in blockers]
    return {
        "number": number, "state": state, "labels": list(labels),
        "blockers": [{"number": n, "state": s} for n, s in pairs],
    }


def done(number, *blockers):
    return ticket(number, *blockers, state="closed")


def failed(number, *blockers):
    return ticket(number, *blockers, labels=["factory:blocked"])


class Next(unittest.TestCase):
    def assert_build(self, tickets, wave):
        self.assertEqual(run("next", tickets), {"result": "build", "wave": wave})

    def test_a_chain_is_built_one_ticket_at_a_time(self):
        self.assert_build([ticket(1), ticket(2, 1), ticket(3, 2)], [1])
        self.assert_build([done(1), ticket(2, (1, "closed")), ticket(3, 2)], [2])

    def test_independent_tickets_are_one_wave(self):
        self.assert_build([ticket(3), ticket(1), ticket(2)], [3, 1, 2])

    def test_a_diamond_builds_its_two_sides_together(self):
        sides = [ticket(2, (1, "closed")), ticket(3, (1, "closed"))]
        self.assert_build([done(1), *sides, ticket(4, 2, 3)], [2, 3])
        # One side is not enough for the ticket that closes the diamond.
        self.assert_build(
            [done(1), done(2, (1, "closed")), sides[1], ticket(4, (2, "closed"), 3)], [3])

    def test_a_blocker_outside_the_spec_blocks_only_while_it_is_open(self):
        self.assert_build([ticket(1, 99), ticket(2, ("owner/other#99", "closed"))], [2])

    def test_a_ticket_of_the_spec_closed_between_two_reads_is_closed(self):
        self.assert_build([done(1), ticket(2, (1, "open"))], [2])

    def test_everything_closed_finishes(self):
        self.assertEqual(run("next", [done(1), done(2, (1, "closed"))]), {"result": "finish"})

    def test_a_closed_ticket_is_done_whatever_its_labels_and_blockers(self):
        tickets = [{**failed(1, 99), "state": "closed"}]
        self.assertEqual(run("next", tickets), {"result": "finish"})

    def test_the_state_may_come_in_upper_case(self):
        closed = ticket(1, state="CLOSED")
        self.assert_build([closed, ticket(2, (1, "CLOSED"), (99, "CLOSED"), state="OPEN")], [2])

    def test_no_tickets_finishes(self):
        self.assertEqual(run("next", []), {"result": "finish"})

    def assert_stop(self, tickets, *reasons):
        keys = ("number", "reason", "blocked_by")
        self.assertEqual(run("next", tickets), {
            "result": "stop", "tickets": [dict(zip(keys, r)) for r in reasons]})

    def test_a_failed_ticket_does_not_stop_those_that_do_not_depend_on_it(self):
        self.assert_build([failed(1), ticket(2, 1), ticket(3)], [3])
        self.assert_stop(
            [failed(1), ticket(2, 1), ticket(4, 2), done(3)],
            (1, "failed", []), (2, "blocked", [1]), (4, "blocked", [2]))

    def test_a_ticket_for_a_person_in_the_middle_waits_with_those_behind_it(self):
        for label in ("ready-for-human", "needs-grilling", "needs-info", "prototype"):
            with self.subTest(label):
                person = ticket(2, (1, "closed"), labels=["enhancement", label])
                self.assert_build([ticket(1), ticket(2, 1, labels=[label]), ticket(3, 2)], [1])
                self.assert_stop(
                    [done(1), person, ticket(3, 2)],
                    (2, "person", []), (3, "blocked", [2]))

    def test_a_ticket_for_a_person_at_the_end_is_all_that_is_left(self):
        last = ticket(2, 1, labels=["ready-for-human"])
        self.assert_build([ticket(1), last], [1])
        self.assert_stop([done(1), last], (2, "person", []))

    def test_an_open_blocker_outside_the_spec_is_named(self):
        self.assert_stop([ticket(1, "owner/other#99")], (1, "blocked", ["owner/other#99"]))

    def test_a_failed_ticket_that_also_waits_for_a_person_is_for_the_person(self):
        both = ticket(1, labels=["factory:blocked", "needs-info"])
        self.assert_stop([both], (1, "person", []))

    def test_a_cycle_is_told_from_the_tickets_that_wait_for_it(self):
        tickets = [ticket(1, 3), ticket(2, 1), ticket(3, 2), ticket(4, 3)]
        self.assert_build([*tickets, ticket(5)], [5])
        self.assert_stop(
            tickets, (1, "cycle", [3]), (2, "cycle", [1]), (3, "cycle", [2]),
            (4, "blocked", [3]))

    def test_closing_a_ticket_breaks_its_cycle(self):
        self.assert_build([done(1, 2), ticket(2, (1, "closed"))], [2])

    def test_a_label_does_not_hide_a_cycle(self):
        self.assert_stop([failed(1, 2), ticket(2, 1)], (1, "cycle", [2]), (2, "cycle", [1]))


class Check(unittest.TestCase):
    """Proposed tickets have no issue yet: their numbers are whatever names them."""

    def check(self, **blockers):
        return run("check", [
            {"number": n, "title": f"Ticket {n}", "blockers": b} for n, b in blockers.items()])

    def assert_rejected(self, answer, *errors):
        self.assertEqual(answer, {"result": "invalid", "errors": list(errors)})

    def test_a_proposal_without_cycles_or_unknown_blockers_is_valid(self):
        self.assertEqual(self.check(a=[], b=["a"], c=["a"], d=["b", "c"]), {"result": "valid"})

    def test_an_unknown_blocker_is_rejected(self):
        self.assert_rejected(
            self.check(a=[], b=["a", "z"]),
            'ticket "b" is blocked by "z", which is not among the tickets')

    def test_each_cycle_is_rejected_without_the_tickets_that_wait_for_it(self):
        self.assert_rejected(
            self.check(a=["b"], b=["a"], c=["b"], d=["d"]),
            'these tickets block each other in a cycle: "a", "b"',
            'these tickets block each other in a cycle: "d"')

    def test_two_tickets_with_the_same_number_are_rejected(self):
        self.assert_rejected(
            run("check", [{"number": 1, "blockers": []}, {"number": 1, "blockers": []}]),
            "more than one ticket is numbered 1")


if __name__ == "__main__":
    unittest.main()
