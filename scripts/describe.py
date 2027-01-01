"""Writes the text of a spec's pull request: its tickets, what each one did, and the
issues it closes.

Usage: python3 describe.py SPEC_JSON SUMMARIES RUN_URL < text > new_text
SPEC_JSON is what spec.sh prints, and SUMMARIES a file with what summaries.sh prints for
its tickets. The text is the one that the pull request has now, empty if there is none
yet. Only the part between the two marks is rewritten: the rest belongs to people.
"""

import html
import json
import re
import sys

from summary import LIMIT, MARK, harmless, size

START, END = "<!-- factory:spec -->", "<!-- /factory:spec -->"


def fold(ticket, comment):
    # People can edit the comment, so it is made harmless again. In a quote, whatever
    # it leaves open, such as a block of code, ends with it.
    lines = re.split(r"\r\n?|\n", harmless(comment["body"].partition(MARK)[2]).strip())
    title = harmless(html.escape(ticket["title"], quote=False))
    return "\n".join([
        f"<details><summary>#{ticket['number']}: {title}</summary>", "",
        *(f"> {line}".rstrip() for line in lines), "", "</details>", ""])


def part(spec, run_url, folds, links):
    done = [t["number"] for t in spec["tickets"] if is_closed(t)]
    tickets = [f"- [{'x' if t['number'] in done else ' '}] #{t['number']}{links.get(t['number'], '')}"
               for t in spec["tickets"]]
    # GitHub needs the keyword before each one. An open ticket is not in the code yet.
    closes = ", closes ".join(f"#{number}" for number in [spec["number"], *done])
    return "\n".join([
        START, "## Tickets", "", *tickets, "", *folds.values(),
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


def describe(body, spec, comments, run_url):
    """A ticket that a person did has no comment. It is only listed."""
    folds = {t["number"]: fold(t, comments[t["number"]])
             for t in spec["tickets"] if is_closed(t) and t["number"] in comments}
    links = {}
    while size(text := put(body, part(spec, run_url, folds, links))) > LIMIT and folds:
        longest = max(folds, key=lambda number: size(folds[number]))
        del folds[longest]
        links[longest] = f": [summary]({comments[longest]['url']})"
    return text


if __name__ == "__main__":
    spec_json, summaries, run = sys.argv[1:]
    with open(summaries, encoding="utf-8") as file:
        found = {comment["ticket"]: comment for comment in map(json.loads, file)}
    # In bytes, so that it changes neither the encoding nor the line ends.
    text = sys.stdin.buffer.read().decode()
    sys.stdout.buffer.write(describe(text, json.loads(spec_json), found, run).encode())
