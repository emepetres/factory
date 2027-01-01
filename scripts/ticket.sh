#!/usr/bin/env bash
# Prints an issue as the tasks read it: title, body, and the comments they may
# trust. Those are the ones from people with write association, and two of the
# factory's, which carry a mark: what the explore task found, and why a ticket of a
# spec could not be integrated. Its other comments are noise.
# Usage: ticket.sh OWNER/REPO/issues/NUMBER
set -euo pipefail

issue=${1:?usage: ticket.sh OWNER/REPO/issues/NUMBER}

gh api "repos/$issue" --jq '"# \(.title) (#\(.number))\n\n\(.body // "")\n"'
# The REST API, because it names the app with `[bot]`, which no person can have.
gh api --paginate "repos/$issue/comments" --jq '.[]
  | (if .user.login != "carnero-factory[bot]" then null
      elif .body | contains("<!-- factory:findings -->") then "Findings of the explore task"
      elif .body | contains("<!-- factory:not-integrated -->") then "An earlier build that could not be integrated"
      else null end) as $ours
  | select($ours or (.author_association | IN("OWNER", "MEMBER", "COLLABORATOR")))
  | "## \($ours // "Comment by \(.user.login)"), \(.created_at)\n\n\(.body)\n"'
