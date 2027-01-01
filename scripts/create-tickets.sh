#!/usr/bin/env bash
# Creates the tickets of a spec that has none, from a file that preparation.py accepted:
# issues with a label, blocked by each other, and sub-issues of the spec. If it fails or
# is cancelled, remove-tickets.sh takes back the ones it wrote down in CREATED_FILE, one
# line for each with its number and its id. Linking them to the spec goes last, so that
# half a breakdown is hardly ever seen as a whole one.
#
# LABELS_TOKEN is the workflow's own: labels that the app adds start runs.
# Usage: GH_TOKEN=... LABELS_TOKEN=... GH_REPO=... create-tickets.sh SPEC TICKETS_FILE CREATED_FILE
set -euo pipefail

usage="usage: create-tickets.sh SPEC TICKETS_FILE CREATED_FILE"
spec=${1:?$usage} tickets=${2:?$usage} created=${3:?$usage}

: > "$created"
now=$(bash "$(dirname "$0")/spec.sh" "$GH_REPO" "$spec")
jq -e '.state == "OPEN"' <<<"$now" > /dev/null ||
  { echo "::error::#$spec was closed meanwhile: it gets no tickets."; exit 1; }
jq -e '.tickets == []' <<<"$now" > /dev/null ||
  { echo "::notice::Somebody gave #$spec tickets meanwhile: they are the ones to build."; exit 0; }

# `numbers` and `ids` are those of the issues, by the number of the ticket in the file.
declare -A numbers ids
body=$(mktemp)
last=$(($(jq length "$tickets") - 1))

ticket() { jq -r --argjson i "$1" ".[\$i] | $2" "$tickets"; }
pause() { sleep 1; } # GitHub asks for a second between writes.

for i in $(seq 0 "$last"); do
  { printf '## Parent\n\n#%s\n\n' "$spec"; ticket "$i" .body; } > "$body"
  issue=$(gh api "repos/$GH_REPO/issues" -f title="$(ticket "$i" .title)" -F body=@"$body" \
    --jq '"\(.number) \(.id)"')
  echo "$issue" >> "$created"
  echo "Created #${issue% *}"
  name=$(ticket "$i" .number)
  numbers[$name]=${issue% *}
  ids[$name]=${issue#* }
  pause
  GH_TOKEN=$LABELS_TOKEN gh issue edit "${numbers[$name]}" --add-label "$(ticket "$i" .label)"
  pause
done

for i in $(seq 0 "$last"); do
  for blocker in $(ticket "$i" '.blockers | join(" ")'); do
    gh api "repos/$GH_REPO/issues/${numbers[$(ticket "$i" .number)]}/dependencies/blocked_by" \
      -F issue_id="${ids[$blocker]}" --silent
    pause
  done
done

for i in $(seq 0 "$last"); do
  gh api "repos/$GH_REPO/issues/$spec/sub_issues" -F sub_issue_id="${ids[$(ticket "$i" .number)]}" --silent
  pause
done
