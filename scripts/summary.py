"""Writes the comment that an integrated ticket gets, with the summary its implementer left.

Usage: python3 summary.py INTEGRATION_BRANCH COMMIT RUN_URL < summary > comment
describe.py finds the summary in the comment by its mark.
"""

import re
import sys

MARK = "<!-- factory:summary -->"
LIMIT = 65_536  # Characters, in comments and in the text of a pull request.


def size(text):
    """Counts as the strictest reading of the limit does: an emoji is two."""
    return len(text.encode("utf-16-le")) // 2


def harmless(text):
    """Makes text safe to publish next to ours: it closes no issue, mentions nobody,
    and has no tags or hidden marks. An invisible character in each of them does it,
    which works the same in code and out of it. Images and line breaks are let through.
    """
    text = re.sub(r"<(?=[a-z/!?])(?!https?://)(?!(?:img|br)\b[^<>]*>)", "<\u2060", text, flags=re.I)
    text = re.sub(r"@(?=\w)", "@\u2060", text)
    # The keyword, then whatever GitHub may skip, then an issue or a URL.
    return re.sub(
        r"(?<![a-z0-9])(clos|fix|resolv)(?=(?:e[sd]?)?(?![a-z0-9])[\W_]*(?:[\w.-]+/[\w.-]+)?(?:#|gh-\d|https?:))",
        lambda match: match[1][0] + "\u2060" + match[1][1:], text, flags=re.I)


def comment(summary, branch, commit, run_url):
    summary = harmless(summary).strip() or "The implementer left no summary."
    if size(summary) > LIMIT - 1_000:
        summary = (f"The rest did not fit: it is in the artifacts of [the run]({run_url}).\n\n"
                   + summary[:LIMIT // 2 - 1_000])
    return f"Integrated into `{branch}` as {commit}, by [this run]({run_url}).\n\n{MARK}\n\n{summary}\n"


if __name__ == "__main__":
    # In bytes, so that it changes neither the encoding nor the line ends.
    text = sys.stdin.buffer.read().decode(errors="replace")
    sys.stdout.buffer.write(comment(text, *sys.argv[1:]).encode())
