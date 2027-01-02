"""Writes the comment of a task that leaves a report on the issue and no code: the answer
first, and the full report folded below it.

Usage: python3 report.py DIRECTORY TASK RUN_URL > comment
DIRECTORY has what the agent left: `answer.md` and `report.md`. It fails if one is missing
or empty. TASK is the name of the task, as in its label and in the mark that ticket.sh
trusts.
Groundwork also leaves `steps.md`, with what is left for a person. It is empty if nothing
is, and it fails if it is missing: the agent has to say which. The comment shows the steps
below the answer, after the mark FOR_A_PERSON: whoever has to know if something is left
looks for it there.
"""

import re
import sys
from pathlib import Path

from summary import LIMIT, harmless, size

FOR_A_PERSON = "<!-- factory:for-a-person -->"
ANSWER = STEPS = 20_000  # Both are short. This only keeps room for the report.
# Opens a block of code, which may be inside a list.
FENCE = re.compile(r"\s*(?:(?:[-*+]|\d+[.)])\s+)*(`{3,}|~{3,})[^`]*$")


def prose(text):
    """As harmless does, but links go back to what they were: they are the sources, and
    GitHub takes nothing inside a link for a mention."""
    return re.sub(r"https?://[^\s<>]+", lambda url: url[0].replace("\u2060", ""), harmless(text))


def safe(text):
    """Blocks of code stay as they are, because people copy them, and an invisible character
    breaks a command. GitHub mentions nobody there. Only the marks of the factory go. A block
    that never ends is treated as prose."""
    done, before, code, fence = "", "", "", ""
    for line in text.splitlines(keepends=True):
        if fence:
            code += line
            if set(line.strip()) == {fence[0]} and len(line.strip()) >= len(fence):
                done += prose(before) + re.sub(r"<(?=!--\s*factory:)", "<\u2060", code)
                before = code = fence = ""
        elif opened := FENCE.match(line):
            code, fence = line, opened[1]
        else:
            before += line
    return (done + prose(before + code)).strip()


def fit(text, room, run_url):
    """Cuts what does not fit. The note goes before it, because the cut may leave a block
    of code open."""
    if size(text) <= room:
        return text
    note = f"The end did not fit: it is in the artifacts of [the run]({run_url}).\n\n"
    kept = text.encode("utf-16-le")[:2 * (room - size(note))]
    return note + kept.decode("utf-16-le", errors="ignore")


def comment(answer, steps, report, task, run_url):
    steps = steps.strip() and f"""
{FOR_A_PERSON}
## Left for a person

{fit(safe(steps), STEPS, run_url)}

Then write here what came out, with nothing private in it.
"""
    above = f"""<!-- factory:{task} -->
{fit(safe(answer), ANSWER, run_url)}
{steps}
---

To correct it or go deeper, comment here, then add `factory:{task}` again. Written by [this run]({run_url}).

<details>
<summary>Full report, with its sources</summary>

"""
    below = "\n\n</details>\n"
    return above + fit(safe(report), LIMIT - size(above + below), run_url) + below


def read(path):
    text = path.read_bytes().decode(errors="replace") if path.is_file() else ""
    return text if text.strip() else sys.exit(f"::error::The agent left no {path.name}, or it is empty.")


def read_steps(path):
    if not path.is_file():
        sys.exit(f"::error::The agent left no {path.name}, so nobody knows if something is left for a person.")
    return path.read_bytes().decode(errors="replace")


if __name__ == "__main__":
    directory, task, run_url = sys.argv[1:]
    answer, report = (read(Path(directory) / name) for name in ("answer.md", "report.md"))
    steps = read_steps(Path(directory) / "steps.md") if task == "groundwork" else ""
    # In bytes, so that it changes neither the encoding nor the line ends.
    sys.stdout.buffer.write(comment(answer, steps, report, task, run_url).encode())
