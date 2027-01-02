#!/usr/bin/env bash
# Brings explore back to an issue when its tickets have finished: it adds `factory:explore`.
# exploration.py decides it. Whoever calls it has marked its own end first, by taking off
# `factory:in-progress`, so of two that end together one sees them both finished. It is no
# harm if both do: the label is the same one.
# GH_TOKEN is the app's, so that the label starts the run, and LABELS_TOKEN the workflow's.
# Usage: GH_TOKEN=... LABELS_TOKEN=... GH_REPO=... come-back.sh COMMAND
#   ended TICKET        A run on this issue has ended. Explore may have opened it.
#   explored '[12,14]'  Explore has ended with these issues.
#   all                 Every open issue, for what the others missed.
#   waits ISSUE         Only prints if explore will come back: true or false.
set -euo pipefail

usage="usage: come-back.sh ended TICKET | explored ISSUES | all | waits ISSUE"
here=$(dirname "$0")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# The last run of a ticket did not say that it ended, so nobody would know.
give_up() {
  local task
  task=$(gh api "repos/$GH_REPO/issues/$1" --jq '[.labels[].name]
    | map(select(IN("prototype", "research", "groundwork"))) | sort | last // "research"')
  GH_TOKEN=$LABELS_TOKEN gh issue edit "$1" --add-label factory:blocked \
    --remove-label factory:in-progress,factory:prototype,factory:research,factory:groundwork
  gh issue comment "$1" --body "The last run here never started, or died before it could say so. To retry, add \`factory:$task\` again."
}

# The order matters. While an issue has `factory:in-progress`, explore may be about to start
# its tickets, so the issue goes before them. The events go last, to see that somebody has
# already come back.
state() {
  local number
  gh api "repos/$GH_REPO/issues/$1" > "$work/issue.json"
  gh api --paginate "repos/$GH_REPO/issues/$1/dependencies/blocked_by" --jq '.[]' | jq -s . > "$work/blockers.json"
  python3 "$here/exploration.py" opened < "$work/blockers.json" |
    jq --argjson issue "$1" 'select(.issue == $issue) | .number' > "$work/tickets"
  for number in "$1" $(cat "$work/tickets"); do
    gh api --paginate "repos/$GH_REPO/issues/$number/events" --jq '.[]' | jq -s --arg n "$number" '{($n): .}'
  done | jq -s add > "$work/events.json"
  jq -n --arg now "$(date -u +%Y-%m-%dT%H:%M:%SZ)" --slurpfile issue "$work/issue.json" \
    --slurpfile blockers "$work/blockers.json" --slurpfile events "$work/events.json" \
    '{now: $now, issue: $issue[0], blockers: $blockers[0], events: $events[0]}' |
    python3 "$here/exploration.py" come-back > "$work/answer.json"
}

check() {
  local ticket
  state "$1"
  [ -s "$work/tickets" ] || return 0
  echo "#$1: $(cat "$work/answer.json")"
  for ticket in $(jq '.stuck[]' "$work/answer.json"); do give_up "$ticket"; done
  ! jq -e .come_back "$work/answer.json" > /dev/null || gh issue edit "$1" --add-label factory:explore
}

# In a shell of its own for each one, so that a failure does not hold the others.
each() {
  local number failed=0
  while read -r number; do
    bash "$0" check "$number" < /dev/null || { echo "::error::#$number could not be checked."; failed=1; }
  done
  return "$failed"
}

case "${1:-} ${2:+x}" in
  "ended x")
    gh api "repos/$GH_REPO/issues/$2" > "$work/ticket.json"
    issue=$(jq -s . "$work/ticket.json" | python3 "$here/exploration.py" opened | jq .issue)
    [ -n "$issue" ] || exit 0
    ! jq -e 'any(.labels[]; .name == "factory:in-progress")' "$work/ticket.json" > /dev/null || give_up "$2"
    check "$issue"
    ;;
  "explored x") jq '.[]' <<<"$2" | each ;;
  "all ")
    gh api --paginate "repos/$GH_REPO/issues?state=open" --jq '.[]
      | select((.pull_request | not) and .issue_dependencies_summary.total_blocked_by > 0) | .number' | each
    ;;
  "check x") check "$2" ;;
  "waits x")
    state "$2"
    jq .waiting "$work/answer.json"
    ;;
  *) echo "$usage" >&2; exit 2 ;;
esac
