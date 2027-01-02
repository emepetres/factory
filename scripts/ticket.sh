#!/usr/bin/env bash
# Prints an issue as the tasks read it: title, body, and the comments they may
# trust. Those are the ones from people with write association, and three of the
# factory's, which carry a mark: what the explore task found, what the prototype task
# built, and why a ticket of a spec could not be integrated. Its other comments are noise.
# After it, the prototypes that block it, printed the same way: what people said there
# is part of what it asks for.
# Usage: ticket.sh OWNER/REPO/issues/NUMBER
set -euo pipefail

issue=${1:?usage: ticket.sh OWNER/REPO/issues/NUMBER}

show() {
  gh api "repos/$1" --jq "\"# $2"'\(.title) (#\(.number))\n\n\(.body // "")\n"'
  # The REST API, because it names the app with `[bot]`, which no person can have.
  gh api --paginate "repos/$1/comments" --jq '.[]
    | (if .user.login != "carnero-factory[bot]" then null
        elif .body | contains("<!-- factory:findings -->") then "Findings of the explore task"
        elif .body | contains("<!-- factory:prototype -->") then "What the prototype task built"
        elif .body | contains("<!-- factory:not-integrated -->") then "An earlier build that could not be integrated"
        else null end) as $ours
    | select($ours or (.author_association | IN("OWNER", "MEMBER", "COLLABORATOR")))
    | "## \($ours // "Comment by \(.user.login)"), \(.created_at)\n\n\(.body)\n"'
}

show "$issue" ""
blockers=$(REPO=${issue%/issues/*} gh api --paginate "repos/$issue/dependencies/blocked_by" --jq '.[]
  | select(any(.labels[]; .name == "prototype"))
  | select(.repository_url | ascii_downcase | endswith("/repos/" + (env.REPO | ascii_downcase)))
  | .number')
for blocker in $blockers; do
  show "${issue%/*}/$blocker" "Prototype for this issue: "
done
