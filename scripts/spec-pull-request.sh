#!/usr/bin/env bash
# Opens the draft pull request of a spec, or brings its text up to date if it is
# already open. Prints its number.
# CI is the directory with what integrate.sh leaves of the checks that failed.
# Usage: GH_TOKEN=... GH_REPO=... RUN_URL=... spec-pull-request.sh SPEC BRANCH DEFAULT_BRANCH CI
set -euo pipefail

usage="usage: spec-pull-request.sh SPEC BRANCH DEFAULT_BRANCH CI"
number=${1:?$usage} branch=${2:?$usage} default=${3:?$usage} ci=${4:?$usage}
here=$(dirname "$0")
body=$(mktemp) summaries=$(mktemp)

spec=$(bash "$here/spec.sh" "$GH_REPO" "$number")
for ticket in $(jq '.tickets[] | select(.state == "CLOSED") | .number' <<<"$spec"); do
  bash "$here/summaries.sh" "$ticket"
done > "$summaries"
# Right before writing it, because people may be editing it.
open=$(gh pr list --head "$branch" --base "$default" --state open --json number,body,isCrossRepository \
  --jq 'map(select(.isCrossRepository | not))[0] // empty')
jq -j '.body // ""' <<<"${open:-"{}"}" | python3 "$here/describe.py" "$spec" "$summaries" "$RUN_URL" "$ci" > "$body"

if [ -n "$open" ]; then
  pull_request=$(jq .number <<<"$open")
  gh api -X PATCH "repos/$GH_REPO/pulls/$pull_request" -F body=@"$body" --silent
else
  url=$(gh pr create --draft --base "$default" --head "$branch" \
    --title "$(jq -r .title <<<"$spec")" --body-file "$body")
  pull_request=${url##*/}
  # Who asked for it is the last person who added the label: between waves, the app
  # does. GitHub ignores whoever cannot be assigned.
  person=$(gh api --paginate "repos/$GH_REPO/issues/$number/events" --jq '.[]
    | select(.event == "labeled" and .label.name == "factory:implement-spec" and .actor.type == "User")
    | .actor.login' | tail -n 1)
  [ -z "$person" ] ||
    gh api "repos/$GH_REPO/issues/$pull_request/assignees" -f "assignees[]=$person" --silent ||
    echo "::warning::Could not assign #$pull_request to $person." >&2
fi
echo "$pull_request"
