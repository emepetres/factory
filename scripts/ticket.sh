#!/usr/bin/env bash
# Prints an issue as the tasks read it: title, body, and the comments they may
# trust. Those are the ones from people with write association, and what the
# explore task found, which carries a mark. The factory's other comments are noise.
# Usage: ticket.sh OWNER/REPO/issues/NUMBER
set -euo pipefail

issue=${1:?usage: ticket.sh OWNER/REPO/issues/NUMBER}

gh api "repos/$issue" --jq '"# \(.title) (#\(.number))\n\n\(.body // "")\n"'
# The REST API, because it names the app with `[bot]`, which no person can have.
gh api --paginate "repos/$issue/comments" --jq '.[]
  | (.user.login == "carnero-factory[bot]" and (.body | contains("<!-- factory:findings -->"))) as $findings
  | select($findings or (.author_association | IN("OWNER", "MEMBER", "COLLABORATOR")))
  | "## \(if $findings then "Findings of the explore task" else "Comment by \(.user.login)" end), \(.created_at)\n\n\(.body)\n"'
