#!/usr/bin/env bash
# Says on each ticket that a wave built and could not integrate why it was taken out.
# The ticket stays open, so the next wave builds it again. The second time, it gets
# `factory:blocked` and waits for a person. The comments keep the count, which starts
# again with the run that a person asks for. Running it again repeats nothing.
# DIRECTORY is integrate.sh's, and TICKETS has <n>/result.json for each ticket. The
# standard input has the number of each ticket, one in each line.
# Usage: GH_TOKEN=... LABELS_TOKEN=... GH_REPO=... RUN_URL=... SPEC=... \
#   not-integrated.sh INTEGRATION_BRANCH DIRECTORY TICKETS < tickets
set -euo pipefail

usage="usage: not-integrated.sh INTEGRATION_BRANCH DIRECTORY TICKETS"
branch=${1:?$usage} directory=${2:?$usage} tickets=${3:?$usage}
: "${LABELS_TOKEN:?}" "${SPEC:?}"
here=$(dirname "$0")
mark="<!-- factory:not-integrated -->"

# When the last run that a person asked for took the label off, or when they added it.
since=$(gh api --paginate "repos/$GH_REPO/issues/$SPEC/events" --jq '.[]
  | select(.label.name == "factory:implement-spec") | "\(.event) \(.actor.type) \(.created_at)"' < /dev/null |
  awk '$1 == "labeled" && $2 == "User" { since = $3; open = 1 }
    $1 == "unlabeled" && open { since = $3; open = 0 }
    END { print since }')

uncounted=
while read -r number; do
  earlier=$(gh api --paginate "repos/$GH_REPO/issues/$number/comments" --jq '.[]
    | select(.user.login == "carnero-factory[bot]" and (.body | contains("'"$mark"'")))
    | select(.created_at >= "'"$since"'") | .body | capture("actions/runs/(?<run>[0-9]+)").run' < /dev/null)
  others=$(grep -cvxF -e "${RUN_URL##*/}" <<<"$earlier" || true)
  [ -n "$earlier" ] || others=0
  if [ "$others" -gt 0 ]; then
    next="It is not the first time, so it waits for a person: edit this ticket or comment on it to guide the next try, and add \`factory:implement-spec\` to its spec, #$SPEC."
  else
    next="The next wave builds it again, on top of the tickets that were integrated."
  fi
  posted=true
  if ! grep -qxF -e "${RUN_URL##*/}" <<<"$earlier"; then
    reason=$(python3 "$here/quote.py" < "$directory/failed/$number.md") || reason="> The run does not say why."
    gh issue comment "$number" --body "This ticket was built, but [this run]($RUN_URL) could not integrate it into \`$branch\`. Its commits are in the branch \`$(jq -r .branch "$tickets/$number/result.json")\`.

$mark

$reason

$next" < /dev/null || posted=false
  fi
  # Without the comment nobody would count this try, and the waves could go on for ever.
  if [ "$others" -gt 0 ] || [ "$posted" = false ]; then
    GH_TOKEN=$LABELS_TOKEN gh issue edit "$number" --add-label factory:blocked < /dev/null ||
      uncounted+=" #$number"
  fi
done

[ -z "$uncounted" ] || {
  echo "::error::Could not set aside$uncounted, which could not be integrated."
  exit 1
}
