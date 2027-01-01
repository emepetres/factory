#!/usr/bin/env bash
# Prints the notes that the factory left on a spec for its implementers, as they are
# now: anyone with write access may have edited them. Prints nothing if there are none.
# Usage: notes.sh OWNER/REPO SPEC
set -euo pipefail

usage="usage: notes.sh OWNER/REPO SPEC"
repo=${1:?$usage} spec=${2:?$usage}

# Without the invisible characters that publish-notes.sh adds: names have to be exact.
# The REST API, because it names the app with `[bot]`, which no person can have.
gh api --paginate "repos/$repo/issues/$spec/comments" --jq '.[]
  | select(.user.login == "carnero-factory[bot]" and (.body | startswith("<!-- factory:notes -->")))
  | .body | gsub("\u2060"; "")'
