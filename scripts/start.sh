#!/usr/bin/env bash
# Marks the start of a run on a spec. If a person asked for it, the tickets that
# failed lose `factory:blocked`, so that they are built again. Between waves the app
# asks, and they stay out. Prints `resumed=true` if it was a person.
#
# Who asked is the last one who added the label, and not whoever started this run:
# while a run waits, a newer one may replace it. The app cannot hide a person's
# request, because adding a label that is already there is no event.
# Usage: GH_TOKEN=... GH_REPO=... start.sh SPEC INTEGRATION_BRANCH
set -euo pipefail

spec=${1:?usage: start.sh SPEC INTEGRATION_BRANCH}
branch=${2:?usage: start.sh SPEC INTEGRATION_BRANCH}
here=$(dirname "$0")

asked_by=$(gh api --paginate "repos/$GH_REPO/issues/$spec/events" --jq '.[]
  | select(.event == "labeled" and .label.name == "factory:implement-spec") | .actor.type' | tail -n 1)

# The request comes off now, so adding it again during the run queues another.
gh issue edit "$spec" --remove-label \
  factory:implement-spec,ready-for-agent,needs-grilling,needs-info,ready-for-human,ready-to-close >&2
bash "$here/mark.sh" "$spec" "$branch" in-progress >&2

[ "$asked_by" = User ] || { echo "resumed=false"; exit; }
for ticket in $(bash "$here/spec.sh" "$GH_REPO" "$spec" | jq '.tickets[]
  | select(.state == "OPEN" and (.labels | index("factory:blocked"))) | .number'); do
  gh issue edit "$ticket" --remove-label factory:blocked >&2
done
echo "resumed=true"
