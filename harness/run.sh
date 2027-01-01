#!/usr/bin/env bash
# Checks the inputs, gets the skills and hands over to the adapter of the agent that
# the credential belongs to. Inputs: PROMPT_FILE, MODEL, EFFORT, CREDENTIAL.
# Besides action.yml, scripts/integrate.sh calls it, where a script has to start agents.
set -euo pipefail

# Bump by hand, and run the "Harness check" workflow afterwards.
SKILLS_COMMIT=d1478fcb140db0b93c0c8df17bcfd311844749d0 # mattpocock/skills v1.3.2

fail() { echo "::error::$1"; exit 1; }

[ -s "${PROMPT_FILE:-}" ] || fail "prompt-file is missing or empty: '${PROMPT_FILE:-}'"
[ -n "${CREDENTIAL:-}" ] || fail "credential is empty"
case "${MODEL:-}" in
  large | standard | small) ;;
  *) fail "unknown model: '${MODEL:-}'" ;;
esac
case "${EFFORT:-}" in
  low | medium | high) ;;
  *) fail "unknown effort: '${EFFORT:-}'" ;;
esac
# A credential works with one agent only, so choosing both apart could only clash.
case "$CREDENTIAL" in
  sk-ant-oat*) adapter=claude ;;                  # claude setup-token
  github_pat_* | gho_* | ghu_*) adapter=copilot ;; # a person's Copilot licence
  "{"*) adapter=copilot ;;                        # a providers.json: BYOK
  *) fail "the credential is of no known kind: see docs/maintaining.md in the factory" ;;
esac

# Everything of ours stays outside the project's working copy.
work=$(mktemp -d "$RUNNER_TEMP/harness.XXXXXX")
mkdir "$work/skills"
curl -fsSL --retry 3 "https://codeload.github.com/mattpocock/skills/tar.gz/$SKILLS_COMMIT" |
  tar xz -C "$work/skills" --strip-components=1

# An adapter runs the agent on $PROMPT_FILE with the skills in $work/skills, leaves its
# events in $work/events.jsonl and fails if the agent does. The log is public: it shows
# the agent's text and a short line per tool call, never tool results.
source "$(dirname "$0")/$adapter.sh"
