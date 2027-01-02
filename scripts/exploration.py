"""What the explore task decides about the plan that its agent left: whether it is good,
which tickets it opens, and which issues are those tickets. It never calls GitHub: whoever
runs it fetches the state. It needs nothing but Python.

python3 exploration.py check plan.json < state.json
  Prints what is wrong with the plan, and then exits with an error. The state has issue
  numbers: those of the batch, those of them that a person reopened, and all the open ones of
  the repo, without its pull requests:
    {"batch": [12, 14, 15], "reopened": [14], "open": [3, 12, 14, 15]}

python3 exploration.py tickets plan.json RUN_URL < issues.json
  Prints the tickets of a good plan, in its order. Each has the text of the issue to open and
  whether it starts on its own. One that the explored issue already has says where it is:
    [{"issue": 14, "type": "research", "title": "...", "body": "...", "starts": true},
     {"issue": 14, "type": "prototype", "exists": "https://github.com/o/r/issues/9"}]
  It reads the explored issues as they are now. One that is not there gets no tickets:
    [{"number": 14, "association": "OWNER", "labels": ["bug"],
      "blockers": [{"url": "...", "title": "...", "labels": ["prototype"]}]}]

python3 exploration.py opened < issues.json
  Of a list of issues as the REST API gives them, such as the blockers of an explored one,
  prints those that explore opened, one in each line: for which issue, in which run, and
  whether they were to start on their own:
    {"number": 31, "issue": 14, "run": 987, "starts": true}

The plan has one entry for each issue of the batch. tasks/explore.md says what each means:
  [{"number": 12, "outcome": "ready-for-agent", "comment": "..."},
   {"number": 14, "outcome": "needs-grilling", "comment": "...", "spec": true,
    "tickets": [{"type": "research", "title": "...", "body": "..."}]},
   {"number": 15, "duplicate_of": 12, "comment": "..."}]
"""

import json
import re
import sys
from pathlib import Path

OUTCOMES = ("ready-for-agent", "needs-grilling", "needs-info", "ready-for-human", "ready-to-close")
TYPES = ("research", "groundwork", "prototype")
FOR_EACH_ISSUE = 3  # Tickets, in each run.
START_ALONE = 6  # Of all the tickets of a run.
CAN_WRITE = ("OWNER", "MEMBER", "COLLABORATOR")
TITLE_LIMIT = 256  # GitHub's, in characters.

# Two things together say that explore opened an issue. The app is its author, which no text
# can change; and it starts with this mark. The app opens the tickets of a spec too, and
# agents write most of both texts, but never the first line.
APP = "carnero-factory[bot]"
MARK = "<!-- factory:opened-by-explore issue={issue} run={run} starts={starts} -->"
MARKED = re.compile(MARK.format(issue=r"(\d+)", run=r"(\d+)", starts="(alone|by-label)"))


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
    tickets = entry.get("tickets", [])
    if not isinstance(tickets, list):
        yield "its tickets are not a list"
        return
    if tickets and entry.get("outcome") != "needs-grilling":
        yield "it has tickets, and its outcome is not needs-grilling"
    if len(tickets) > FOR_EACH_ISSUE:
        yield f"it has {len(tickets)} tickets, and {FOR_EACH_ISSUE} is the most"
    for position, ticket in enumerate(tickets, 1):
        if not (isinstance(ticket, dict) and ticket.get("type") in TYPES
                and is_text(ticket.get("title")) and is_text(ticket.get("body"))):
            yield f"its ticket {position} needs a title, a body, and a type that is one of {', '.join(TYPES)}"
    if sum(isinstance(ticket, dict) and ticket.get("type") == "prototype" for ticket in tickets) > 1:
        yield "it has more than one prototype"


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


def one_line(text):
    return " ".join(text.split())


def existing(ticket, blockers):
    """The blocker that already is this ticket: an issue gets one prototype ever, and the same
    question once."""
    for blocker in blockers:
        if ticket["type"] in blocker["labels"] and (
                ticket["type"] == "prototype"
                or one_line(blocker["title"]).casefold() == one_line(ticket["title"]).casefold()):
            return blocker


def body(ticket, issue, run_url, starts):
    mark = MARK.format(issue=issue, run=run_url.rsplit("/", 1)[-1], starts="alone" if starts else "by-label")
    start = "" if starts else f" It waits for a person: to start it, add `factory:{ticket['type']}`."
    return (f"{mark}\n{ticket['body'].strip()}\n\n---\n\n"
            f"This ticket is for #{issue}. Opened by [this run]({run_url}).{start}\n")


def tickets_to_open(plan, issues, run_url):
    issues = {issue["number"]: issue for issue in issues}
    started = 0
    for entry in plan:
        issue = issues.get(entry["number"])
        for ticket in entry.get("tickets", []) if issue else []:
            what = {"issue": entry["number"], "type": ticket["type"]}
            if ticket["type"] == "prototype" and "prototype" in issue["labels"]:
                continue  # The explored issue is one itself.
            if there := existing(ticket, issue["blockers"]):
                yield {**what, "exists": there["url"]}
                continue
            # Nobody has approved the text of an author without write access.
            starts = issue["association"] in CAN_WRITE and started < START_ALONE
            started += starts
            yield {**what, "title": one_line(ticket["title"])[:TITLE_LIMIT],
                   "body": body(ticket, entry["number"], run_url, starts), "starts": starts}


def opened_by_explore(issues):
    for issue in issues:
        mark = MARKED.match(issue["body"] or "")
        if mark and (issue["user"] or {}).get("login") == APP:
            yield {"number": issue["number"], "issue": int(mark[1]), "run": int(mark[2]),
                   "starts": mark[3] == "alone"}


if __name__ == "__main__":
    command, *arguments = sys.argv[1:] or [""]
    if command == "check" and len(arguments) == 1:
        found = [one_line(p) for p in problems(Path(arguments[0]), json.load(sys.stdin))]
        print("".join(f"::error::{problem}\n" for problem in found), end="")
        sys.exit(bool(found))
    elif command == "tickets" and len(arguments) == 2:
        plan = json.loads(Path(arguments[0]).read_text(encoding="utf-8"))
        print(json.dumps(list(tickets_to_open(plan, json.load(sys.stdin), arguments[1]))))
    elif command == "opened" and not arguments:
        for issue in opened_by_explore(json.load(sys.stdin)):
            print(json.dumps(issue))
    else:
        sys.exit("usage: exploration.py check PLAN | tickets PLAN RUN_URL | opened")
