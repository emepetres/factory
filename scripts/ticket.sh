#!/usr/bin/env bash
# Prints an issue as the tasks read it: title, body, and the comments they may
# trust. Those are the ones from people with write association, and five of the
# factory's, which carry a mark: what the explore task found, what the prototype task
# built, what the research task found, what the groundwork task did, and why a ticket of a
# spec could not be integrated. Its other comments are noise.
# After it, the prototypes, the research and the groundwork that block it, printed the same
# way: what was found and said there is part of what it asks for. The status of each one
# says if its last run failed, because the comment about that is noise too.
# Usage: ticket.sh OWNER/REPO/issues/NUMBER
set -euo pipefail

issue=${1:?usage: ticket.sh OWNER/REPO/issues/NUMBER}

show() { # ISSUE HEADING STATUS
  gh api "repos/$1" --jq "\"# $2\(.title) (#\(.number))\n\n${3:+Status: $3.\n\n}"'\(.body // "")\n"'
  # The REST API, because it names the app with `[bot]`, which no person can have.
  gh api --paginate "repos/$1/comments" --jq '.[]
    | (if .user.login != "carnero-factory[bot]" then null
        elif .body | contains("<!-- factory:findings -->") then "Findings of the explore task"
        elif .body | contains("<!-- factory:prototype -->") then "What the prototype task built"
        elif .body | contains("<!-- factory:research -->") then "What the research task found"
        elif .body | contains("<!-- factory:groundwork -->") then "What the groundwork task did"
        elif .body | contains("<!-- factory:not-integrated -->") then "An earlier build that could not be integrated"
        else null end) as $ours
    | select($ours or (.author_association | IN("OWNER", "MEMBER", "COLLABORATOR")))
    | "## \($ours // "Comment by \(.user.login)"), \(.created_at)\n\n\(.body)\n"'
}

show "$issue" ""
# One line for each: its number, what it is and its status. Explore looks for the heading of prototypes.
blockers=$(REPO=${issue%/issues/*} gh api --paginate "repos/$issue/dependencies/blocked_by" --jq '.[]
  | select(.repository_url | ascii_downcase | endswith("/repos/" + (env.REPO | ascii_downcase)))
  | .number as $number | .state as $state | [.labels[].name]
  | (if index("prototype") then "Prototype"
    elif index("research") then "Research"
    elif index("groundwork") then "Groundwork"
    else empty end) as $what
  | [$state,
      (if index("factory:in-progress") then "an agent is working on it"
        elif any(.[]; IN("factory:prototype", "factory:research", "factory:groundwork")) then "about to start"
        elif index("factory:blocked") then "its last run failed" else empty end),
      (if index("ready-for-human") then "something is left for a person" else empty end)]
  | "\($number) \($what) \(join(", "))"')
while read -r blocker what status; do
  [ -z "$blocker" ] || show "${issue%/*}/$blocker" "$what for this issue: " "$status" < /dev/null
done <<<"$blockers"
