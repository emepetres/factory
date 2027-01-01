#!/usr/bin/env bash
# Writes what the tasks read about a pull request, next to this script, which needs
# ticket.sh there too:
# - issue.md: the issues it closes, or its own description if it closes none.
# - comments.md: what people with write association said on it. The factory's own
#   comments are kept where one of them answered, or the answer would make no sense.
# Usage: pull-request.sh OWNER/REPO NUMBER
set -euo pipefail

repo=${1:?usage: pull-request.sh OWNER/REPO NUMBER}
number=${2:?usage: pull-request.sh OWNER/REPO NUMBER}
cd "$(dirname "$0")"

gh pr view "$number" -R "$repo" --json title,body,comments,reviews,closingIssuesReferences > pr.json

for url in $(jq -r '.closingIssuesReferences[].url' pr.json); do
  bash ticket.sh "${url#"${GITHUB_SERVER_URL:-https://github.com}/"}"
done > issue.md
[ -s issue.md ] ||
  jq -r '"This pull request closes no issue. This is its own description.\n\n# \(.title)\n\n\(.body)"' \
    pr.json > issue.md

jq -r '
  (.comments + .reviews)
  | map(select((.authorAssociation | IN("OWNER", "MEMBER", "COLLABORATOR")) and .body != ""))
  | sort_by(.createdAt // .submittedAt)[]
  | "## Comment by \(.author.login), \(.createdAt // .submittedAt)\n\n\(.body)\n"
  ' pr.json > comments.md
gh api --paginate --slurp "repos/$repo/pulls/$number/comments" | jq -r '
  def person: .author_association | IN("OWNER", "MEMBER", "COLLABORATOR");
  add // [] | group_by(.in_reply_to_id // .id)[] | select(any(.[]; person))
  | "## Thread on \(.[0].path), line \(.[0].line // .[0].original_line // "unknown")\n",
    (.[] | select(person or .user.login == "carnero-factory[bot]")
      | "\(.user.login), \(.created_at):\n\n\(.body)\n")
  ' >> comments.md
