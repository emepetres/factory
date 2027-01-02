#!/usr/bin/env bash
# Closes the pull requests with the prototypes of an issue that is now built properly.
# Usage: GH_TOKEN=... GH_REPO=... close-prototypes.sh ISSUE INTEGRATION_BRANCH
set -euo pipefail

usage="usage: close-prototypes.sh ISSUE INTEGRATION_BRANCH"
issue=${1:?$usage} branch=${2:?$usage}

open=$(bash "$(dirname "$0")/prototypes.sh" "$GH_REPO" "$issue" < /dev/null |
  jq -rs 'map(select(.state == "OPEN") | .number) | join(" ")')
for number in $open; do
  gh pr close "$number" --comment "This prototype has done its job: #$issue is built properly in \`$branch\`." < /dev/null
done
