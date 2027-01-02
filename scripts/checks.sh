#!/usr/bin/env bash
# Looks at the repo's CI on a spec's pull request as it is now, without waiting for what
# is still running. Writes in OUTPUT what checks.py decides, or nothing if there is
# nothing to say, and in LOGS the end of the log of each job that failed, as <job>.log.
# Logs are the output of code that others wrote: data to read, and never to run or to
# publish as they are.
# Usage: GH_TOKEN=... GH_REPO=... checks.sh BRANCH DEFAULT_BRANCH OUTPUT LOGS
set -euo pipefail

usage="usage: checks.sh BRANCH DEFAULT_BRANCH OUTPUT LOGS"
branch=${1:?$usage} default=${2:?$usage} output=${3:?$usage} logs=${4:?$usage}
mkdir -p "$(dirname "$output")" "$logs"
work=$(mktemp -d)

gh api graphql -f owner="${GH_REPO%/*}" -f name="${GH_REPO#*/}" \
  -f branch="$branch" -f base="$default" -f ref="refs/heads/$default" -f query='
  query($owner: String!, $name: String!, $branch: String!, $base: String!, $ref: String!) {
    repository(owner: $owner, name: $name) {
      pullRequests(headRefName: $branch, baseRefName: $base, states: OPEN, first: 10) { nodes {
        isCrossRepository headRef { target { ...Checks } }
      } }
      ref(qualifiedName: $ref) { target { ... on Commit { history(first: 20) { nodes { ...Checks } } } } }
    }
  }
  fragment Checks on Commit { oid statusCheckRollup { contexts(first: 100) { totalCount nodes {
    ... on CheckRun {
      name databaseId status conclusion detailsUrl
      checkSuite { app { slug } workflowRun { event workflow { name resourcePath } } }
    }
    ... on StatusContext { context state targetUrl }
  } } } }' > "$work/answer.json"

python3 "$(dirname "$0")/checks.py" "$GITHUB_WORKFLOW_REF" < "$work/answer.json" > "$work/checks.json"
[ -s "$work/checks.json" ] || { echo "There are no checks to look at."; exit; }
mv "$work/checks.json" "$output"
jq . "$output"
! jq -e 'any(.. | .contexts? // empty; .totalCount > (.nodes | length))' "$work/answer.json" > /dev/null ||
  echo "::warning::A commit has more than 100 checks. The rest were not looked at."

# Ten are enough to see what is wrong. Without its log, a check still has its name.
for job in $(jq -r '[.failed[].job // empty][:10] | join(" ")' "$output"); do
  # Not with gh, which refuses to print the colours that logs have.
  if curl -fsSL --retry 2 --max-time 120 -H "Authorization: Bearer $GH_TOKEN" \
    "${GITHUB_API_URL:-https://api.github.com}/repos/$GH_REPO/actions/jobs/$job/logs" > "$work/log"; then
    # Without times and colours, and without the clean-up that comes after the error.
    last=$(grep -an '##\[error\]' "$work/log" | tail -n 1 | cut -d : -f 1) || true
    head -n "${last:-1000000000}" "$work/log" | tail -n 300 |
      sed -E 's/^[0-9T:.-]+Z //; s/\x1b\[[0-9;]*[A-Za-z]//g' | cut -c 1-500 > "$logs/$job.log"
  else
    echo "::warning::Could not read the log of job $job."
  fi
done
rm -rf "$work"
