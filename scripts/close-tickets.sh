#!/usr/bin/env bash
# Publishes on each ticket that a wave integrated the summary of what was built, closes
# it and deletes its branch. One that cannot be closed would be built again, so the
# script then fails and names it. Running it again repeats nothing.
# DIRECTORY has one directory for each ticket, named by its number, with result.json
# and summary.md. The standard input has the number of each ticket, one in each line.
# Usage: GH_TOKEN=... GH_REPO=... RUN_URL=... close-tickets.sh INTEGRATION_BRANCH DIRECTORY < tickets
set -euo pipefail

usage="usage: close-tickets.sh INTEGRATION_BRANCH DIRECTORY"
branch=${1:?$usage} directory=${2:?$usage}
here=$(dirname "$0")

attempt() {
  for _ in 1 2 3; do
    if "$@" < /dev/null; then return; fi
    sleep 5
  done
  return 1
}

# publish NUMBER COMMIT FILE: one comment for each ticket. If it was built again, the
# new summary takes the place of the old one.
publish() {
  local old id
  old=$(bash "$here/summaries.sh" "$1") || return 1
  [[ $old != *"$2"* ]] || return 0
  if [ -n "$old" ]; then
    id=$(jq .id <<<"$old")
    gh api --silent -X PATCH "repos/$GH_REPO/issues/comments/$id" -F body=@"$3"
  else
    gh api --silent "repos/$GH_REPO/issues/$1/comments" -F body=@"$3"
  fi
}

still_open=
comment=$(mktemp)
while read -r number; do
  result=$directory/$number/result.json
  commit=$(jq -r .commit "$result")
  summary=$directory/$number/summary.md
  [ -f "$summary" ] || summary=/dev/null
  python3 "$here/summary.py" "$branch" "$commit" "$RUN_URL" < "$summary" > "$comment"
  attempt publish "$number" "$commit" "$comment" ||
    echo "::warning::Could not publish the summary of #$number. It is in the artifacts of this run."
  attempt gh issue close "$number" || { still_open+=" #$number"; continue; }
  ticket_branch=$(jq -r .branch "$result")
  gh api -X DELETE "repos/$GH_REPO/git/refs/heads/$ticket_branch" < /dev/null ||
    echo "::warning::Could not delete $ticket_branch."
done

[ -z "$still_open" ] || {
  echo "::error::Already integrated, but could not be closed:$still_open. Close them before adding the label again, or they will be built twice."
  exit 1
}
