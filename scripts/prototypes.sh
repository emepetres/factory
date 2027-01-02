#!/usr/bin/env bash
# Prints the pull requests with the prototypes of an issue: its own, and those of the
# prototype issues that block it. One JSON object per line, the newest of each issue:
#   {"issue": 12, "number": 15, "state": "OPEN", "branch": "agent/prototype-12-987"}
# The issue is read from the branch, which only the factory names so.
# Usage: prototypes.sh OWNER/REPO NUMBER
set -euo pipefail

repo=${1:?usage: prototypes.sh OWNER/REPO NUMBER}
number=${2:?usage: prototypes.sh OWNER/REPO NUMBER}

blockers=$(REPO=$repo gh api --paginate "repos/$repo/issues/$number/dependencies/blocked_by" --jq '.[]
  | select(any(.labels[]; .name == "prototype"))
  | select(.repository_url | ascii_downcase | endswith("/repos/" + (env.REPO | ascii_downcase)))
  | .number')
issues=$(printf '%s\n' "$number" $blockers | jq -sc .)
gh pr list -R "$repo" --state all --label prototype --limit 1000 \
  --json number,state,headRefName,isCrossRepository,author |
  jq -c --argjson issues "$issues" '
    map(select(.author.login == "app/carnero-factory" and (.isCrossRepository | not))
      | . as $pr
      | (.headRefName | capture("^agent/prototype-(?<issue>[0-9]+)-[0-9]+$").issue | tonumber) as $issue
      | select($issue | IN($issues[]))
      | {issue: $issue, number: $pr.number, state: $pr.state, branch: $pr.headRefName})
    | group_by(.issue)[] | max_by(.number)'
