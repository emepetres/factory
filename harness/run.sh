#!/usr/bin/env bash
# Claude Code adapter. Inputs: PROMPT_FILE, MODEL, EFFORT, CREDENTIAL.
set -euo pipefail

# Bump by hand, and run the "Harness check" workflow afterwards.
CLAUDE_VERSION=2.1.358
SKILLS_COMMIT=d1478fcb140db0b93c0c8df17bcfd311844749d0 # mattpocock/skills v1.3.2

fail() { echo "::error::$1"; exit 1; }

[ -s "${PROMPT_FILE:-}" ] || fail "prompt-file is missing or empty: '${PROMPT_FILE:-}'"
[ -n "${CREDENTIAL:-}" ] || fail "credential is empty"
case "${MODEL:-}" in
  large) model=opus ;;
  standard) model=sonnet ;;
  small) model=haiku ;;
  *) fail "unknown model: '${MODEL:-}'" ;;
esac
case "${EFFORT:-}" in
  low | medium | high) ;;
  *) fail "unknown effort: '${EFFORT:-}'" ;;
esac

# Everything of ours stays outside the project's working copy.
work=$(mktemp -d "$RUNNER_TEMP/harness.XXXXXX")
mkdir "$work/skills"
curl -fsSL --retry 3 "https://codeload.github.com/mattpocock/skills/tar.gz/$SKILLS_COMMIT" |
  tar xz -C "$work/skills" --strip-components=1
npm install --global --silent --prefix "$work/claude" "@anthropic-ai/claude-code@$CLAUDE_VERSION"

export CLAUDE_CODE_OAUTH_TOKEN=$CREDENTIAL DISABLE_AUTOUPDATER=1
unset CREDENTIAL

# The log is public: show the agent's text and a short line per tool call,
# never tool results. `fromjson?` skips anything that is not an event.
status=0
"$work/claude/bin/claude" -p --model "$model" --effort "$EFFORT" \
  --permission-mode bypassPermissions --plugin-dir "$work/skills" \
  --output-format stream-json --verbose <"$PROMPT_FILE" |
  tee "$work/events.jsonl" |
  jq --unbuffered -Rr 'fromjson? |
    if .type == "system" and .subtype == "init" then
      "Claude Code \(.claude_code_version), \(.model), skills \([.plugins[]? | select(.name == "mattpocock-skills") | .version] | join(","))"
    elif .type == "assistant" then
      .message.content[] |
      if .type == "text" then .text
      elif .type == "tool_use" then "> \(.name) \(.input | tostring | .[:200])"
      else empty end
    elif .type == "result" then
      "Result: \(if .is_error then "error" else .subtype end), \(.num_turns) turns, \((.duration_ms // 0) / 1000 | round) s"
    else empty end' || status=$?

[ "$status" -eq 0 ] || fail "the agent exited with code $status"
# The agent can report an error and still exit 0. No result at all is a failure too.
jq -Rne '[inputs | fromjson? | select(.type == "result")] | last | .is_error == false' \
  "$work/events.jsonl" >/dev/null || fail "the agent finished with an error"
