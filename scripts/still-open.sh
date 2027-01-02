#!/usr/bin/env bash
# Says which of the tickets that a run integrated are still open, because it ended before
# closing them: they would be built again. It says nothing if there is none. If GitHub
# does not tell, it names them all: closing one twice does no harm.
# The standard input is the tickets, such as [2, 3].
# Usage: GH_TOKEN=... GH_REPO=... still-open.sh SPEC < integrated
set -euo pipefail

spec=${1:?usage: still-open.sh SPEC}
integrated=$(cat)

tickets=$(bash "$(dirname "$0")/spec.sh" "$GH_REPO" "$spec" | jq .tickets) || tickets='[]'
jq -r --argjson integrated "$integrated" '
  $integrated - map(select(.state == "CLOSED") | .number)
  | select(. != []) | map("#\(.)") | join(", ")
  | "First, close \(.): already integrated, but still open, so they would be built again."' <<<"$tickets"
