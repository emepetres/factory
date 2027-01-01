#!/usr/bin/env bash
# Prints the summary that the factory published on a ticket, if there is one, as a
# line of JSON: {"ticket": 2, "id": 50, "url": "...", "body": "..."}
# Usage: GH_REPO=... summaries.sh TICKET
set -euo pipefail

ticket=${1:?usage: summaries.sh TICKET}

# The REST API, because it names the app with `[bot]`, which no person can have.
gh api --paginate "repos/$GH_REPO/issues/$ticket/comments" --jq '.[]
  | select(.user.login == "carnero-factory[bot]" and (.body | contains("<!-- factory:summary -->")))
  | {ticket: '"$ticket"', id, url: .html_url, body}' < /dev/null | tail -n 1
