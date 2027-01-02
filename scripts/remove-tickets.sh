#!/usr/bin/env bash
# Takes back the tickets that create-tickets.sh left half done: unlinks them from the
# spec and closes them. Otherwise the next run would take them for the whole breakdown.
# Usage: GH_TOKEN=... GH_REPO=... RUN_URL=... remove-tickets.sh SPEC CREATED_FILE
set -euo pipefail

usage="usage: remove-tickets.sh SPEC CREATED_FILE"
spec=${1:?$usage} created=${2:?$usage}
[ -s "$created" ] || { echo "No ticket was created."; exit 0; }

retry() {
  for _ in 1 2 3; do
    if "$@" < /dev/null; then return; fi
    sleep 5
  done
  return 1
}

# If they cannot be read, it tries to unlink them all.
linked=$(retry gh api --paginate "repos/$GH_REPO/issues/$spec/sub_issues" --jq '.[].number') ||
  linked=$(cut -d' ' -f1 "$created")

left=
while read -r number id; do
  if grep -qxF "$number" <<<"$linked"; then
    retry gh api -X DELETE "repos/$GH_REPO/issues/$spec/sub_issue" -F sub_issue_id="$id" --silent ||
      { left+=" #$number"; continue; }
  fi
  retry gh issue close "$number" --reason "not planned" \
    --comment "[The run]($RUN_URL) that was splitting #$spec into tickets did not finish. This one is not part of it." ||
    left+=" #$number"
done < "$created"

[ -z "$left" ] || {
  echo "::error::These tickets are left of a breakdown that did not finish:$left. Unlink them from #$spec and close them before adding the label again."
  exit 1
}
