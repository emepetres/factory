"""Quotes an agent's text, or the output of a command, inside a comment of ours.

Usage: python3 quote.py < text > quoted
What the text leaves open, such as a block of code, ends with the quote.
"""

import re
import sys

from summary import harmless

LENGTH = 10_000


def quote(text, length=LENGTH):
    text = harmless(text).strip()
    if len(text) > length:
        text = text[:length] + " [...]"
    return "\n".join(f"> {line}".rstrip() for line in re.split(r"\r\n?|\n", text))


if __name__ == "__main__":
    # In bytes, so that it changes neither the encoding nor the line ends.
    text = sys.stdin.buffer.read().decode(errors="replace")
    sys.stdout.buffer.write(quote(text).encode() + b"\n")
