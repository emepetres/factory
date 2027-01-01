#!/usr/bin/env bash
# Prints the jobs of this run as JSON, with the step where each one failed or was
# stopped, if any:
#   [{"name": "build #2", "conclusion": "failure", "step": "Agent", "url": "..."}]
# GitHub gives a job that runs out of time the conclusion `cancelled`.
# Usage: GH_TOKEN=... GH_REPO=... jobs.sh
set -euo pipefail

# The name of a job starts with those of the workflows that called this one.
gh api --paginate "repos/$GH_REPO/actions/runs/$GITHUB_RUN_ID/attempts/$GITHUB_RUN_ATTEMPT/jobs" --jq '.jobs[] | {
  name: (.name | split(" / ") | last), conclusion, url: .html_url,
  step: ([.steps[]? | select(.conclusion | IN("failure", "cancelled", "timed_out")) | .name][0])}' | jq -s .
