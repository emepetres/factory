#!/usr/bin/env bash
# Prints which tickets of a wave were built, as JSON. Each of the others gets
# `factory:blocked`, so that no wave builds it again until a person asks, and a
# comment with the step that failed. It looks from outside the jobs that built them,
# because one that runs out of time, or loses its runner, cannot speak for itself.
# The standard input is the wave, such as [2, 3].
# Usage: GH_TOKEN=... LABELS_TOKEN=... GH_REPO=... SPEC=... built.sh < wave
set -euo pipefail
: "${LABELS_TOKEN:?}" "${SPEC:?}"

wave=$(cat)
# GitHub may take a moment to say how a job ended.
for _ in 1 2 3 4 5; do
  jobs=$(GH_TOKEN=$LABELS_TOKEN bash "$(dirname "$0")/jobs.sh" | jq 'map(select(.name | startswith("build #")))')
  jq -e 'any(.conclusion == null)' <<<"$jobs" > /dev/null || break
  sleep "${RETRY:-5}"
done

tickets=$(jq --argjson jobs "$jobs" 'map(. as $ticket
  | ($jobs | map(select(.name == "build #\($ticket)"))[0]) // {} | .ticket = $ticket)' <<<"$wave")

for ticket in $(jq -r 'map(select(.conclusion != "success") | .ticket) | join(" ")' <<<"$tickets"); do
  text=$(jq -r --argjson ticket "$ticket" '.[] | select(.ticket == $ticket)
    | (if .conclusion == "cancelled" then "was cancelled or ran out of time" else "failed" end) as $what
    | "[The build](\(.url // env.RUN_URL)) of this ticket \($what) at step `\(.step // "unknown")`. " +
      "Any commits it made are in the `commits-\($ticket)` artifact of its run.\n\n" +
      "To have it built again, add `factory:implement-spec` to its spec, #\(env.SPEC). It starts from " +
      "scratch: edit this ticket or comment on it to guide it."' <<<"$tickets")
  GH_TOKEN=$LABELS_TOKEN gh issue edit "$ticket" --add-label factory:blocked >&2
  gh issue comment "$ticket" --body "$text" >&2 ||
    echo "::warning::Could not comment on #$ticket." >&2
done

jq -c 'map(select(.conclusion == "success") | .ticket)' <<<"$tickets"
