"""What the explore task decides about the plan that its agent left: whether it is good,
which tickets it opens, which issues are those tickets, and when explore comes back to sum
them up. It never calls GitHub: whoever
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
  The second return opens no tickets: each one only has its title, in `refused`.
  It reads the explored issues as they are now. One that is not there gets no tickets.
  `returns` is what the command `returns` says:
    [{"number": 14, "association": "OWNER", "labels": ["bug"], "returns": 0,
      "blockers": [{"url": "...", "title": "...", "labels": ["prototype"]}]}]

python3 exploration.py opened < issues.json
  Of a list of issues as the REST API gives them, such as the blockers of an explored one,
  prints those that explore opened, one in each line: for which issue, in which run, and
  whether they were to start on their own:
    {"number": 31, "issue": 14, "run": 987, "starts": true}

python3 exploration.py returns < events.json
  Of the events of an issue that explore is about to take, prints how many times in a row it
  came back on its own, this one included. It is 0 if a person asked.

python3 exploration.py come-back < state.json
  Whether explore has to come back to an issue now, and why:
    {"come_back": false, "waiting": true, "stuck": [31], "why": "Its tickets have not finished: #32."}
  `waiting` says that it will, when its tickets finish. `stuck` has those that count as
  failed, because they have been too long about to run or running: somebody has to say so on
  them. The state has the issue, its blockers and the events of it and of the tickets that
  explore opened for it, all as the REST API gives them:
    {"now": "2027-01-01T10:00:00Z", "issue": {...}, "blockers": [{...}],
     "events": {"14": [...], "31": [...], "32": [...]}}

The plan has one entry for each issue of the batch. tasks/explore.md says what each means:
  [{"number": 12, "outcome": "ready-for-agent", "comment": "..."},
   {"number": 14, "outcome": "needs-grilling", "comment": "...", "spec": true,
    "tickets": [{"type": "research", "title": "...", "body": "..."}]},
   {"number": 15, "duplicate_of": 12, "comment": "..."}]
"""

import json
import re
import sys
from datetime import datetime, timedelta
from itertools import groupby
from pathlib import Path

OUTCOMES = ("ready-for-agent", "needs-grilling", "needs-info", "ready-for-human", "ready-to-close")
TYPES = ("research", "groundwork", "prototype")
FOR_EACH_ISSUE = 3  # Tickets, in each run.
START_ALONE = 6  # Of all the tickets of a run.
RETURNS = 2  # The last one in a row opens no tickets.
CAN_WRITE = ("OWNER", "MEMBER", "COLLABORATOR")
# A ticket has one of these from when its run is asked for until it ends.
ACTIVE = {"factory:in-progress", *(f"factory:{type}" for type in TYPES)}
STUCK_AFTER = timedelta(hours=6)  # No run takes that long, with its waits.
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
            if issue["returns"] >= RETURNS:
                yield {**what, "refused": one_line(ticket["title"])[:TITLE_LIMIT]}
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


def returns(events):
    count = 0
    for event in events:
        if event["event"] == "labeled" and event["label"]["name"] == "factory:explore":
            count = count + 1 if (event["actor"] or {}).get("login") == APP else 0
    return count


def names(issue):
    return {label["name"] for label in issue["labels"]}


def times(events, event, labels):
    return [e["created_at"] for e in events if e["event"] == event and e["label"]["name"] in labels]


def progress(events, moment):
    """What a ticket was then: `running`, `finished` or, if nobody had asked for it, None.
    One about to run counts as running, and one that failed as finished."""
    active, progress = set(), None
    for event in events:
        if event["created_at"] <= moment and event["event"] in ("labeled", "unlabeled"):
            (active.add if event["event"] == "labeled" else active.discard)(event["label"]["name"])
            progress = "running" if active & ACTIVE else progress and "finished"
    return progress


def come_back(state):
    """A pass has had its return once a run took the issue when some of its tickets had run and
    none was running: whoever asked for that run, it read them all."""
    issue, events = state["issue"], state["events"]
    long_ago = (datetime.strptime(state["now"], "%Y-%m-%dT%H:%M:%SZ") - STUCK_AFTER).strftime("%Y-%m-%dT%H:%M:%SZ")
    explore_events = events[str(issue["number"])]
    taken = times(explore_events, "unlabeled", {"factory:explore"})
    last_taken = max(taken, default="")
    labels = {blocker["number"]: names(blocker) for blocker in state["blockers"]}
    opened_at = {blocker["number"]: blocker["created_at"] for blocker in state["blockers"]}

    # The labels say what runs now, and the events only since when.
    stuck, pending, ended = [], [], False
    tickets = sorted((t for t in opened_by_explore(state["blockers"]) if t["issue"] == issue["number"]),
                     key=lambda ticket: ticket["run"])
    for _, group in groupby(tickets, key=lambda ticket: ticket["run"]):
        group = [(t["number"], t["starts"], events[str(t["number"])]) for t in group]
        returned = any({progress(its, moment) for _, _, its in group} - {None} == {"finished"} for moment in taken)
        for number, starts, its in group:
            asked = times(its, "labeled", ACTIVE)
            if labels[number] & ACTIVE:
                if asked and max(asked) < long_ago:
                    stuck.append(number)
                elif not returned:
                    pending.append(number)
                    continue
            elif starts and not asked:
                # The run that opened it starts it before it takes this label off the issue.
                if "factory:in-progress" in names(issue) and opened_at[number] >= max(long_ago, last_taken):
                    pending.append(number)
                continue
            ended = ended or bool(asked) and not returned

    build = times(explore_events, "labeled", {"factory:implement", "factory:implement-spec"})
    comes = waiting = False
    if issue["state"] != "open":
        why = "It is closed."
    elif build and max(build) > last_taken:
        why = "Somebody asked for its build."
    elif pending:
        waiting, why = True, f"Its tickets have not finished: {', '.join(f'#{n}' for n in pending)}."
    elif not ended:
        why = "No ticket has finished since explore was last here."
    elif "factory:explore" in names(issue):
        why = "Explore is already asked for."
    else:
        comes, why = True, "Its tickets have finished."
    return {"come_back": comes, "waiting": waiting, "stuck": stuck, "why": why}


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
    elif command == "returns" and not arguments:
        print(returns(json.load(sys.stdin)))
    elif command == "come-back" and not arguments:
        print(json.dumps(come_back(json.load(sys.stdin))))
    else:
        sys.exit("usage: exploration.py check PLAN | tickets PLAN RUN_URL | opened | returns | come-back")
