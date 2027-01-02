"""Decides what a spec does next. It never calls GitHub: whoever runs it fetches the state.

Usage: python3 plan.py next|check < tickets.json
It needs nothing but Python. It exits with 0 whatever it decides, and with an error
only when it cannot read its input.

A ticket's `number` is whatever names it, a JSON number or string, and must be
written the same wherever it appears. Other fields are ignored, and the order of
the tickets is kept in the output.

next: what the spec does now.
  Input: all its tickets, also the closed ones. `state` is "open" or "closed", in
  any case. `blockers` are all the issues that block it, also those outside the spec.
  Name the ones in other repos so that they match no ticket, such as "owner/repo#12".
    [{"number": 2, "state": "open", "labels": ["enhancement"],
      "blockers": [{"number": 1, "state": "closed"}]}]
  Output, one of:
    {"result": "build", "wave": [2, 3]}
    {"result": "finish"}   every ticket is closed, or there are none
    {"result": "stop", "tickets": [{"number": 2, "reason": "blocked", "blocked_by": [1]}]}
  On stop, `tickets` are all the open ones. `blocked_by` are the open issues that
  block each one directly, and may be empty. `reason` is one of:
    cycle    it ends up blocking itself
    person   it has a label that leaves it for people
    failed   it has factory:blocked
    blocked  only its blockers keep it from being built

check: whether proposed tickets, which may have no issue yet, can be a spec's.
  Input: the tickets, with the numbers of their blockers.
    [{"number": "api", "blockers": []}, {"number": "page", "blockers": ["api"]}]
  Output, one of:
    {"result": "valid"}
    {"result": "invalid", "errors": ["ticket \"page\" is blocked by \"x\", which ..."]}
"""

import json
import sys

FAILED = {"factory:blocked"}
PERSON = {"ready-for-human", "needs-grilling", "needs-info", "prototype"}


def find_cycles(blockers):
    """Groups the tickets that block each other, given the blockers of each one."""
    def behind(number):
        seen, queue = set(), [number]
        while queue:
            new = set(blockers.get(queue.pop(), ())) - seen
            seen |= new
            queue += new
        return seen

    reach = {number: behind(number) for number in blockers}
    cycles = []
    for number in blockers:
        if number in reach[number] and not any(number in cycle for cycle in cycles):
            cycles.append([n for n in blockers if n in reach[number] and number in reach[n]])
    return cycles


def next_wave(tickets):
    def is_open(issue):
        return issue["state"].lower() != "closed"

    # The state of a ticket wins over the one it has as a blocker, which may have
    # been read at another moment.
    spec = {t["number"]: t for t in tickets}
    pending = [t for t in tickets if is_open(t)]
    if not pending:
        return {"result": "finish"}

    blocked_by = {
        t["number"]: [
            b["number"] for b in t["blockers"]
            if is_open(spec.get(b["number"], b))
        ]
        for t in pending
    }

    in_cycle = {number for cycle in find_cycles(blocked_by) for number in cycle}

    # What stays true the longest goes first: adding the label again to the spec
    # clears a failure, but not the label of a person, and neither breaks a cycle.
    def reason(ticket):
        if ticket["number"] in in_cycle:
            return "cycle"
        if PERSON & set(ticket["labels"]):
            return "person"
        if FAILED & set(ticket["labels"]):
            return "failed"
        return "blocked" if blocked_by[ticket["number"]] else None

    reasons = {t["number"]: reason(t) for t in pending}
    wave = [number for number, why in reasons.items() if not why]
    if wave:
        return {"result": "build", "wave": wave}
    return {"result": "stop", "tickets": [
        {"number": number, "reason": why, "blocked_by": blocked_by[number]}
        for number, why in reasons.items()
    ]}


def check(tickets):
    numbers = [t["number"] for t in tickets]
    errors = [
        f"more than one ticket is numbered {json.dumps(number)}"
        for number in dict.fromkeys(numbers) if numbers.count(number) > 1
    ]
    errors += [
        f"ticket {json.dumps(t['number'])} is blocked by {json.dumps(blocker)}, "
        "which is not among the tickets"
        for t in tickets for blocker in t["blockers"] if blocker not in numbers
    ]
    errors += [
        f"these tickets block each other in a cycle: {', '.join(map(json.dumps, cycle))}"
        for cycle in find_cycles({t["number"]: t["blockers"] for t in tickets})
    ]
    return {"result": "invalid", "errors": errors} if errors else {"result": "valid"}


if __name__ == "__main__":
    commands = {"next": next_wave, "check": check}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit("usage: plan.py next|check < tickets.json")
    print(json.dumps(commands[sys.argv[1]](json.load(sys.stdin))))
