"""Checks the plan that the explore agent left, before anything is published. It never
calls GitHub: whoever runs it fetches the state.

Usage: python3 exploration.py plan.json < state.json
It needs nothing but Python. Prints what is wrong, and then exits with an error.

The plan has one entry for each issue of the batch. tasks/explore.md says what each means:
  [{"number": 12, "outcome": "ready-for-agent", "comment": "..."},
   {"number": 14, "outcome": "needs-grilling", "comment": "...", "spec": true,
    "prototype": {"title": "...", "body": "..."}},
   {"number": 15, "duplicate_of": 12, "comment": "..."}]

The state has issue numbers: those of the batch, those of them that a person reopened,
and all the open ones of the repo, without its pull requests:
  {"batch": [12, 14, 15], "reopened": [14], "open": [3, 12, 14, 15]}
"""

import json
import sys
from pathlib import Path

OUTCOMES = ("ready-for-agent", "needs-grilling", "needs-info", "ready-for-human", "ready-to-close")


def is_number(value):
    return type(value) in (int, float)


def is_text(value):
    return isinstance(value, str) and bool(value.strip())


def entry_problems(entry):
    if not is_number(entry.get("number")):
        yield "its number is not a number"
    if not is_text(entry.get("comment")):
        yield "its comment is missing or empty"
    if "duplicate_of" in entry:
        if not is_number(entry["duplicate_of"]):
            yield "its duplicate_of is not a number"
        if "outcome" in entry:
            yield "it has both duplicate_of and outcome"
    elif entry.get("outcome") not in OUTCOMES:
        yield f"its outcome is not one of {', '.join(OUTCOMES)}"
    if entry.get("outcome") == "needs-grilling" and type(entry.get("spec")) is not bool:
        yield "its outcome is needs-grilling, and its spec is not true or false"
    if "prototype" in entry:
        prototype = entry["prototype"]
        if entry.get("outcome") != "needs-grilling":
            yield "it has a prototype, and its outcome is not needs-grilling"
        if not isinstance(prototype, dict) or not all(is_text(prototype.get(k)) for k in ("title", "body")):
            yield "its prototype needs a title and a body"


def malformed(plan):
    if not isinstance(plan, list):
        yield "plan.json is not a list"
        return
    for position, entry in enumerate(plan, 1):
        if isinstance(entry, dict):
            for problem in entry_problems(entry):
                yield f"issue {json.dumps(entry.get('number'))}: {problem}"
        else:
            yield f"plan.json: entry {position} is not an object"


def broken_rules(plan, state):
    batch = state["batch"]
    if sorted(entry["number"] for entry in plan) != sorted(batch):
        yield f"It needs one entry for each of {json.dumps(batch)}."

    duplicates = [entry for entry in plan if "duplicate_of" in entry]
    stay_open = {entry["number"] for entry in plan if "duplicate_of" not in entry}
    for entry in duplicates:
        number, original = entry["number"], entry["duplicate_of"]
        if number in state["reopened"]:
            yield f"#{number} was reopened by a person."
        if original in batch and (original >= number or original not in stay_open):
            yield f"#{original}, which #{number} duplicates, is newer or a duplicate too."
    for original in sorted({entry["duplicate_of"] for entry in duplicates} - set(batch)):
        if original not in state["open"]:
            yield f"#{original}, which has a duplicate in the batch, is not an open issue."


def problems(path, state):
    try:
        plan = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return [f"plan.json cannot be read: {error}"]
    return list(malformed(plan)) or list(broken_rules(plan, state))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: exploration.py plan.json < state.json")
    found = [" ".join(p.split()) for p in problems(Path(sys.argv[1]), json.load(sys.stdin))]
    print("".join(f"::error::{problem}\n" for problem in found), end="")
    sys.exit(bool(found))
