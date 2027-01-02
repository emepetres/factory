"""Writes the comment of a task that leaves a report on the issue and no code: the answer
first, and the full report folded below it.

Usage: python3 report.py DIRECTORY TASK RUN_URL > comment
DIRECTORY has what the agent left: `answer.md` and `report.md`. It fails if one is missing
or empty. TASK is the name of the task, as in its label and in the mark that ticket.sh
trusts.
"""

import re
import sys
from pathlib import Path

from summary import LIMIT, harmless, size

ANSWER = 20_000  # An answer is a few lines. This only keeps room for the report.


def safe(text):
    """As harmless does, but links go back to what they were: they are the sources, and
    GitHub takes nothing inside a link for a mention."""
    return re.sub(r"https?://[^\s<>]+", lambda url: url[0].replace("\u2060", ""), harmless(text)).strip()


def fit(text, room, run_url):
    """Cuts what does not fit. The note goes before it, because the cut may leave a block
    of code open."""
    if size(text) <= room:
        return text
    note = f"The end did not fit: it is in the artifacts of [the run]({run_url}).\n\n"
    kept = text.encode("utf-16-le")[:2 * (room - size(note))]
    return note + kept.decode("utf-16-le", errors="ignore")


def comment(answer, report, task, run_url):
    above = f"""<!-- factory:{task} -->
{fit(safe(answer), ANSWER, run_url)}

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


if __name__ == "__main__":
    directory, task, run_url = sys.argv[1:]
    answer, report = (read(Path(directory) / name) for name in ("answer.md", "report.md"))
    # In bytes, so that it changes neither the encoding nor the line ends.
    sys.stdout.buffer.write(comment(answer, report, task, run_url).encode())
