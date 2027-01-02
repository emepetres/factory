"""Writes the text of a spec's pull request: its tickets, what each one did, the checks
that failed, and the issues it closes.

Usage: python3 describe.py SPEC_JSON SUMMARIES RUN_URL CI < text > new_text
SPEC_JSON is what spec.sh prints, and SUMMARIES a file with what summaries.sh prints for
its tickets. CI is the directory with what checks.sh and integrate.sh leave of the checks:
checks.json, and fixed.md or failed.md if an agent tried to fix them. The text is the one that the pull request has now, empty if there is none
yet. Only the part between the two marks is rewritten: the rest belongs to people.
"""

import html
import json
import re
import sys
from pathlib import Path

from quote import quote
from summary import LIMIT, MARK, harmless, size

START, END = "<!-- factory:spec -->", "<!-- /factory:spec -->"
CI_START, CI_END = "<!-- factory:ci -->", "<!-- /factory:ci -->"


def fold(ticket, comment):
    # People can edit the comment, so it is made harmless again. In a quote, whatever
    # it leaves open, such as a block of code, ends with it.
    lines = re.split(r"\r\n?|\n", harmless(comment["body"].partition(MARK)[2]).strip())
    title = harmless(html.escape(ticket["title"], quote=False))
    return "\n".join([
        f"<details><summary>#{ticket['number']}: {title}</summary>", "",
        *(f"> {line}".rstrip() for line in lines), "", "</details>", ""])


def name_of(check):
    """How the line of a check starts, which is also how the next wave finds it."""
    return f"- `{harmless(' '.join(check.replace('`', ' ').split()))}` "


def line(check, commit):
    linked = re.fullmatch(r"https://[^\s()<>]+", check["url"] or "")
    return name_of(check["name"]) + (f"[failed]({check['url']})" if linked else "failed") + f" on {commit}"


def failing(body, directory, run_url):
    """The section on the checks that failed, or nothing. What an earlier wave said of a
    check stays until its result is known."""
    said = body.partition(CI_START)[2].partition(CI_END)[0].strip()
    if not (directory / "checks.json").exists():
        return said
    checks = json.loads((directory / "checks.json").read_text(encoding="utf-8"))
    title, _, rest = said.partition("\n\n")
    old, _, why = rest.partition("\n\n")
    running = tuple(map(name_of, checks["running"]))
    kept = [item for item in old.split("\n") if item.startswith(running)] if running else []
    new = [line(check, checks["commit"]) for check in checks["failed"]]
    if new:
        title, run = "## Checks that failed", f"In [this run]({run_url}), "
        if (directory / "fixed.md").exists():
            why = f"{run}an agent made changes for them, and CI says whether they work:\n\n"
            why += quote((directory / "fixed.md").read_text(encoding="utf-8"))
        elif (directory / "failed.md").exists():
            why = f"{run}an agent could not fix them:\n\n"
            why += quote((directory / "failed.md").read_text(encoding="utf-8"))
        else:
            why = "No agent tried to fix them, because there are no more waves."
    return "\n\n".join([title, "\n".join(new + kept), why]) if new or kept else ""


def part(spec, run_url, folds, links, ci):
    done = [t["number"] for t in spec["tickets"] if is_closed(t)]
    tickets = [f"- [{'x' if t['number'] in done else ' '}] #{t['number']}{links.get(t['number'], '')}"
               for t in spec["tickets"]]
    # GitHub needs the keyword before each one. An open ticket is not in the code yet.
    closes = ", closes ".join(f"#{number}" for number in [spec["number"], *done])
    return "\n".join([
        START, "## Tickets", "", *tickets, "", *folds.values(),
        *([CI_START, "", ci, "", CI_END, ""] if ci else []),
        f"Closes {closes}. Last updated by [this run]({run_url}), which rewrites this section: "
        "write above or below it.", END])


def is_closed(ticket):
    return ticket["state"].lower() == "closed"


def put(body, new):
    before, start, rest = body.partition(START)
    _, end, after = rest.partition(END)
    if start and end:
        return before + new + after
    return f"{body}\n\n{new}" if body.strip() else new


def describe(body, spec, comments, run_url, directory):
    """A ticket that a person did has no comment. It is only listed."""
    folds = {t["number"]: fold(t, comments[t["number"]])
             for t in spec["tickets"] if is_closed(t) and t["number"] in comments}
    links, ci = {}, failing(body, directory, run_url)
    while size(text := put(body, part(spec, run_url, folds, links, ci))) > LIMIT and folds:
        longest = max(folds, key=lambda number: size(folds[number]))
        del folds[longest]
        links[longest] = f": [summary]({comments[longest]['url']})"
    return text


if __name__ == "__main__":
    spec_json, summaries, run, ci = sys.argv[1:]
    with open(summaries, encoding="utf-8") as file:
        found = {comment["ticket"]: comment for comment in map(json.loads, file)}
    # In bytes, so that it changes neither the encoding nor the line ends.
    text = sys.stdin.buffer.read().decode()
    sys.stdout.buffer.write(describe(text, json.loads(spec_json), found, run, Path(ci)).encode())
