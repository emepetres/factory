# Copilot CLI adapter. run.sh sources it. The credential is a person's GitHub token,
# which spends their Copilot licence, or a providers.json with a provider of our own
# (BYOK), which needs no GitHub account.

# Bump by hand, and run the "Harness check" workflow afterwards.
COPILOT_VERSION=1.0.129

if [[ $CREDENTIAL == "{"* ]]; then
  jq -e . <<<"$CREDENTIAL" >/dev/null 2>&1 || fail "the credential is not valid JSON"
  # GitHub only masks the secret as a whole.
  jq -r '.providers[]? | .apiKey, .bearerToken, .headers[]?, .baseUrl,
    (.baseUrl // "" | capture("//(?<host>[^/]+)").host) | values | "::add-mask::\(.)"' <<<"$CREDENTIAL"
  model=$(jq -r --arg id "$MODEL" 'first(.models[]? | select(.id == $id) | "\(.provider)/\(.id)") // empty' <<<"$CREDENTIAL")
  [ -n "$model" ] || fail "the credential declares no model with the id '$MODEL'"
  export COPILOT_PROVIDERS_CONFIG="$work/providers.json"
  (umask 077 && printf '%s' "$CREDENTIAL" >"$COPILOT_PROVIDERS_CONFIG")
  # Otherwise, where it finds a GitHub login, some subagents use GitHub's models.
  export COPILOT_OFFLINE=true
else
  # Not Claude's: on Copilot, its large model costs twice as much as this one.
  case "$MODEL" in
    large) model=gpt-6.2-sol ;;
    standard) model=gpt-6.1-terra ;;
    small) model=gpt-6-luna ;;
  esac
  export COPILOT_GITHUB_TOKEN=$CREDENTIAL
fi
unset CREDENTIAL

npm install --global --silent --prefix "$work/copilot" "@github/copilot@$COPILOT_VERSION"

export COPILOT_HOME="$work/copilot-home" COPILOT_AUTO_UPDATE=false

# `fromjson?` skips anything that is not an event.
status=0
"$work/copilot/bin/copilot" --model "$model" --reasoning-effort "$EFFORT" \
  --allow-all --no-ask-user --disable-builtin-mcps --plugin-dir "$work/skills" \
  --secret-env-vars=COPILOT_GITHUB_TOKEN --output-format json <"$PROMPT_FILE" |
  tee "$work/events.jsonl" |
  jq --unbuffered -Rr 'fromjson? |
    if .type == "session.start" then "Copilot CLI \(.data.copilotVersion), \(.data.selectedModel)"
    elif .type == "session.skills_loaded" then
      "Skills: \([.data.skills[] | select(.commandName // "" | startswith("mattpocock-skills:"))] | length) of mattpocock-skills"
    elif .type == "assistant.message" then
      (.data.content | select(. != "")),
      (.data.toolRequests[]? | "> \(.name) \(.arguments | tostring | .[:200])")
    elif .type == "session.error" then "Error: \(.data.message)"
    elif .type == "result" then "Result: exit code \(.exitCode), \((.usage.sessionDurationMs // 0) / 1000 | round) s"
    else empty end' || status=$?

[ "$status" -eq 0 ] || fail "the agent exited with code $status"
# No result at all is a failure too.
jq -Rne '[inputs | fromjson? | select(.type == "result")] | last | .exitCode == 0' \
  "$work/events.jsonl" >/dev/null || fail "the agent finished with an error"
