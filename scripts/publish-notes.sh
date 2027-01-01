#!/usr/bin/env bash
# Publishes the notes for the implementers of a spec, in a folded comment on it. It does
# nothing if the spec already has notes: somebody may have edited them.
# Usage: GH_TOKEN=... GH_REPO=... RUN_URL=... publish-notes.sh SPEC NOTES_FILE
set -euo pipefail

usage="usage: publish-notes.sh SPEC NOTES_FILE"
spec=${1:?$usage} notes=${2:?$usage}

here=$(dirname "$0")
existing=$(bash "$here/notes.sh" "$GH_REPO" "$spec")
[ -z "$existing" ] || { echo "::notice::#$spec already has notes: they stay as they are."; exit 0; }

comment=$(mktemp)
{
  printf '<!-- factory:notes -->\n<details>\n<summary>Notes for the implementers of this spec</summary>\n\n'
  PYTHONPATH=$here python3 -B -c 'import sys, summary
sys.stdout.buffer.write(summary.harmless(sys.stdin.buffer.read().decode()).encode())' < "$notes"
  printf '\n\n</details>\n\nEvery ticket is built with these notes. To correct them, edit this comment. '
  printf 'To have them written again, delete it. Written by [this run](%s).\n' "$RUN_URL"
} > "$comment"
gh api "repos/$GH_REPO/issues/$spec/comments" -F body=@"$comment" --silent
