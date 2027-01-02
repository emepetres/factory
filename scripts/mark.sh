#!/usr/bin/env bash
# Says on a spec, and on its pull request if it is open, whether it is being built or
# waits for a person. Give it the workflow's own token: its labels start nothing.
# Usage: GH_TOKEN=... GH_REPO=... mark.sh SPEC INTEGRATION_BRANCH in-progress|blocked
set -euo pipefail

usage="usage: mark.sh SPEC INTEGRATION_BRANCH in-progress|blocked"
spec=${1:?$usage} branch=${2:?$usage}
case "${3:-}" in
  in-progress) old=blocked ;;
  blocked) old=in-progress ;;
  *) echo "$usage" >&2; exit 2 ;;
esac

gh issue edit "$spec" --add-label "factory:$3" --remove-label "factory:$old"
for number in $(gh pr list --head "$branch" --state open --json number,isCrossRepository \
  --jq '.[] | select(.isCrossRepository | not) | .number'); do
  gh pr edit "$number" --add-label "factory:$3" --remove-label "factory:$old"
done
