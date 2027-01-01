"""Writes the text of a spec's pull request: the tickets, and the issues it closes.

Usage: python3 describe.py SPEC_JSON RUN_URL < text > new_text
SPEC_JSON is what spec.sh prints. The text is the one that the pull request has now,
empty if there is none yet. Only the part between the two marks is rewritten: the rest
belongs to people.
"""

import json
import sys

START, END = "<!-- factory:spec -->", "<!-- /factory:spec -->"


def part(spec, run_url):
    done = [t["number"] for t in spec["tickets"] if t["state"].lower() == "closed"]
    tickets = [f"- [{'x' if t['number'] in done else ' '}] #{t['number']}" for t in spec["tickets"]]
    # GitHub needs the keyword before each one. An open ticket is not in the code yet.
    closes = ", closes ".join(f"#{number}" for number in [spec["number"], *done])
    return "\n".join([
        START, "## Tickets", "", *tickets, "",
        f"Closes {closes}. Last updated by [this run]({run_url}).", END])


def describe(body, new):
    before, start, rest = body.partition(START)
    _, end, after = rest.partition(END)
    if start and end:
        return before + new + after
    return f"{body}\n\n{new}" if body.strip() else new


if __name__ == "__main__":
    # In bytes, so that it changes neither the encoding nor the line ends.
    text = sys.stdin.buffer.read().decode()
    sys.stdout.buffer.write(describe(text, part(json.loads(sys.argv[1]), sys.argv[2])).encode())
