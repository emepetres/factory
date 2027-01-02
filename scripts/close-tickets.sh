#!/usr/bin/env bash
# Publishes on each ticket that a wave integrated the summary of what was built, closes it
# and the pull requests of its prototypes, and deletes its branch. One that cannot be closed would be built again, so the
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

# publish NUMBER COMMIT FILE: one comment for each build. The old ones stay, because people
# may have edited them.
publish() {
  local old
  old=$(bash "$here/summaries.sh" "$1") || return 1
  [[ $old != *"$2"* ]] || return 0
  gh api --silent "repos/$GH_REPO/issues/$1/comments" -F body=@"$3"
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
  bash "$here/close-prototypes.sh" "$number" "$branch" ||
    echo "::warning::Could not close the prototypes of #$number."
  ticket_branch=$(jq -r .branch "$result")
  if ! tip=$(gh api "repos/$GH_REPO/git/ref/heads/$ticket_branch" --jq .object.sha < /dev/null); then
    echo "::warning::Could not find $ticket_branch."
  elif [ "$tip" != "$commit" ]; then
    echo "::warning::$ticket_branch is kept: someone moved it after it was built."
  else
    gh api -X DELETE "repos/$GH_REPO/git/refs/heads/$ticket_branch" < /dev/null ||
      echo "::warning::Could not delete $ticket_branch."
  fi
done

[ -z "$still_open" ] || {
  echo "::error::Already integrated, but could not be closed:$still_open. Close them before adding the label again, or they will be built twice."
  exit 1
}
