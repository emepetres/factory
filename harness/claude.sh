# Claude Code adapter. run.sh sources it.

# Bump by hand, and run the "Harness check" workflow afterwards.
CLAUDE_VERSION=2.1.358

case "$MODEL" in
  large) model=opus ;;
  standard) model=sonnet ;;
  small) model=haiku ;;
esac

npm install --global --silent --prefix "$work/claude" "@anthropic-ai/claude-code@$CLAUDE_VERSION"

export CLAUDE_CODE_OAUTH_TOKEN=$CREDENTIAL DISABLE_AUTOUPDATER=1
unset CREDENTIAL

# `fromjson?` skips anything that is not an event.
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
