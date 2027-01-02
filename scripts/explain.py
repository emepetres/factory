"""Says what a spec that stops needs from a person.

Usage: python3 explain.py INTEGRATION_BRANCH < plan > text
The plan is what plan.py prints when it stops.
"""

import json
import sys

REASONS = {
    "failed": ("Failed", "The last comment on each one says where. Edit it, or comment on it, to guide the next try."),
    "person": ("For a person", "Do it on the branch `{branch}`, and close it. If that branch does not exist, "
               "create it from the default one. If an agent can build it after all, take off its label "
               "`ready-for-human`, `needs-grilling` or `needs-info`. One with `prototype` asks a question: write "
               "there what you decided and close it. If it is also something to build, take off the label instead."),
    "blocked": ("Blocked by another", "They are built once what blocks them is closed."),
    "cycle": ("Blocked by each other", "None can go first: take off one of those relationships."),
}


def name(number):
    return f"#{number}" if isinstance(number, int) else number


def explain(tickets, branch):
    sections = []
    for reason, (title, advice) in REASONS.items():
        lines = [
            f"- {name(t['number'])}"
            + (f", blocked by {', '.join(map(name, t['blocked_by']))}" if t["blocked_by"] else "")
            for t in tickets if t["reason"] == reason
        ]
        if lines:
            sections.append("\n".join([f"**{title}**", "", *lines, "", advice.format(branch=branch)]))
    return "\n\n".join(sections)


if __name__ == "__main__":
    print(explain(json.load(sys.stdin)["tickets"], sys.argv[1]))
