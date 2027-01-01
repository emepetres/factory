"""Checks what the agent that prepares a spec left, before anything is published.

Usage: python3 preparation.py DIRECTORY [--split]
It needs nothing but Python. Prints what is wrong, and then exits with an error.

DIRECTORY has `notes.md`. With --split it also has `tickets.json`, the tickets in the
order to create them. A `number` only names a ticket inside the file, for `blockers`:
  [{"number": 1, "title": "...", "body": "...", "label": "ready-for-agent", "blockers": []},
   {"number": 2, "title": "...", "body": "...", "label": "ready-for-human", "blockers": [1]}]
"""

import json
import sys
from pathlib import Path

import plan

LABELS = ("ready-for-agent", "ready-for-human")
LONGEST = 60_000  # GitHub takes 65,536 characters, and the workflow adds some lines.
MOST = 50  # GitHub takes as many blockers for each issue.
MARK = "<!-- factory:"  # How the tasks know their own comments.


def is_number(value):
    return type(value) is int and value > 0


def text_problem(text):
    if not isinstance(text, str) or not text.strip():
        return "is missing or empty"
    if len(text) > LONGEST:
        return f"is too long: {len(text)} characters, and {LONGEST} fit"
    return "has a mark of the factory" if MARK in text else None


def ticket_problems(ticket):
    if not is_number(ticket.get("number")):
        yield "its number is not a positive integer"
    title = ticket.get("title")
    if not isinstance(title, str) or not title.strip() or len(title) > 256 or len(title.splitlines()) > 1:
        yield "its title is not one line of up to 256 characters"
    if problem := text_problem(ticket.get("body")):
        yield f"its body {problem}"
    if ticket.get("label") not in LABELS:
        yield f"its label is not one of {', '.join(LABELS)}"
    blockers = ticket.get("blockers")
    if not isinstance(blockers, list) or not all(map(is_number, blockers)) or len(set(blockers)) < len(blockers):
        yield "its blockers are not a list of different ticket numbers"


def tickets_problems(path):
    try:
        tickets = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return [f"tickets.json cannot be read: {error}"]
    if not isinstance(tickets, list) or not tickets or not all(isinstance(t, dict) for t in tickets):
        return ["tickets.json is not a list with at least one ticket"]
    if len(tickets) > MOST:
        return [f"tickets.json has more than {MOST} tickets"]
    problems = [
        f"ticket {json.dumps(ticket.get('number'))}: {problem}"
        for ticket in tickets for problem in ticket_problems(ticket)
    ]
    return problems or plan.check(tickets).get("errors", [])


def problems(directory, split):
    try:
        notes = (directory / "notes.md").read_text(encoding="utf-8")
    except (OSError, ValueError):
        notes = None
    if problem := text_problem(notes):
        yield f"notes.md {problem}"
    if split:
        yield from tickets_problems(directory / "tickets.json")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ["--split"]):
        sys.exit("usage: preparation.py DIRECTORY [--split]")
    found = [" ".join(p.split()) for p in problems(Path(sys.argv[1]), len(sys.argv) == 3)]
    print("".join(f"::error::{problem}\n" for problem in found), end="")
    sys.exit(bool(found))
