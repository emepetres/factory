#!/usr/bin/env bash
# Prints a spec and its tickets as JSON. `tickets` is what plan.py takes:
#   {"number": 1, "title": "...", "state": "OPEN", "tickets": [{"number": 2, "id": 20,
#     "title": "...", "state": "OPEN", "labels": ["bug"],
#     "blockers": [{"number": 3, "state": "CLOSED"}]}]}
# `id` is the database id, which GitHub asks for to link and block issues. A blocker in
# another repo is numbered "owner/repo#12". It fails if there is anything it cannot
# see: a decision without it could be wrong.
# Usage: spec.sh OWNER/REPO NUMBER
set -euo pipefail

repo=${1:?usage: spec.sh OWNER/REPO NUMBER}
number=${2:?usage: spec.sh OWNER/REPO NUMBER}

answer=$(gh api graphql -f owner="${repo%/*}" -f name="${repo#*/}" -F number="$number" -f query='
  query($owner: String!, $name: String!, $number: Int!) {
    repository(owner: $owner, name: $name) { issue(number: $number) {
      number title state
      subIssues(first: 100) { totalCount nodes {
        number databaseId title state
        repository { nameWithOwner }
        labels(first: 100) { nodes { name } }
        blockedBy(first: 50) { totalCount nodes { number state repository { nameWithOwner } } }
      } }
    } }
  }')

unseen=$(jq -r --arg repo "$repo" '
  def other: .repository.nameWithOwner | ascii_downcase != ($repo | ascii_downcase);
  .data.repository.issue
  | if .subIssues.totalCount != (.subIssues.nodes | length) then "some of its tickets cannot be read" else empty end,
    (.subIssues.nodes[] |
      if other then "its ticket \(.repository.nameWithOwner)#\(.number) is in another repo" else empty end,
      if .blockedBy.totalCount != (.blockedBy.nodes | length)
        then "some of the issues that block #\(.number) cannot be read" else empty end)' <<<"$answer")
[ -z "$unseen" ] || { sed "s/^/::error::Spec #$number: /" <<<"$unseen" >&2; exit 1; }

jq -c --arg repo "$repo" '.data.repository.issue | {
  number, title, state,
  tickets: [.subIssues.nodes[] | {
    number, id: .databaseId, title, state, labels: [.labels.nodes[].name],
    blockers: [.blockedBy.nodes[] | {state, number: (
      if (.repository.nameWithOwner | ascii_downcase) == ($repo | ascii_downcase)
      then .number else "\(.repository.nameWithOwner)#\(.number)" end)}]
  }]}' <<<"$answer"
