#!/usr/bin/env bash
# Closes the tickets that a wave integrated, and deletes their branches. One that
# cannot be closed would be built again, so the script then fails and names it.
# The standard input has one line for each ticket: its number and its branch.
# Usage: GH_TOKEN=... GH_REPO=... RUN_URL=... close-tickets.sh INTEGRATION_BRANCH < tickets
set -euo pipefail

branch=${1:?usage: close-tickets.sh INTEGRATION_BRANCH}

close() {
  for _ in 1 2 3; do
    if gh issue close "$1" < /dev/null; then return; fi
    sleep 5
  done
  return 1
}

still_open=
while read -r number ticket_branch; do
  gh issue comment "$number" --body "Integrated into \`$branch\` by [this run]($RUN_URL)." < /dev/null ||
    echo "::warning::Could not comment on #$number."
  close "$number" || { still_open+=" #$number"; continue; }
  gh api -X DELETE "repos/$GH_REPO/git/refs/heads/$ticket_branch" < /dev/null ||
    echo "::warning::Could not delete $ticket_branch."
done

[ -z "$still_open" ] || {
  echo "::error::Already integrated, but could not be closed:$still_open. Close them before adding the label again, or they will be built twice."
  exit 1
}
