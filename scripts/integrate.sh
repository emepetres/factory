#!/usr/bin/env bash
# Merges the default branch and the tickets of a wave into a spec's integration branch,
# and leaves it checked out. Git does each merge, and the repo's check runs after it. If
# there are conflicts or the check fails, an agent tries. A ticket that it cannot solve
# is taken out without leaving a trace, and the others go on. If it is the default
# branch, the script fails: nothing can be integrated. It pushes nothing.
#
# Between the default branch and the tickets, an agent tries once to fix the checks that
# failed on the pull request. Whatever it gets, the tickets go on. Without tickets it does
# not try: after the last wave, that is for whoever reads the pull request.
#
# It runs in a clone of the repo, with its remote branches up to date and the setup done.
# The branch is the remote's or, if there is none, starts from the default branch. The
# standard input has one line for each ticket: its number and the commit to merge.
#
# PROMPT is the file with the prompt for merges, and CI_PROMPT the one for those checks.
# AGENT is the command that runs an agent, with the inputs of harness/run.sh in its
# environment. CREDENTIAL is for it only: the check does not get it. MINUTES is how
# long after it starts it may begin another merge or still have an agent at work. A last
# check may take 20 more. The tickets that are left by then are taken out.
#
# What it leaves in DIRECTORY:
#   found, tip       where the remote branch was, empty if nowhere, and where it is now
#   branch.bundle    the commits in between, if there are any
#   failed/<n>.md    why ticket <n> was taken out
#   solved/<n>.md    what the agent says that it did to integrate ticket <n>
#   stopped.md       why the script failed, if a person has to look at it
#   ci/fixed.md      what the agent says that it did about the checks that failed, or
#   ci/failed.md     why it could not fix them
# It has to find there ci/checks.json, from checks.sh, if something is known of them.
# If the directory already has that from an earlier try, whose push was refused because
# the branch had moved, the new commits are merged into that result. Only if that cannot
# be done does it start again, on top of them.
# Usage: CHECK=... PROMPT=... CI_PROMPT=... AGENT=... CREDENTIAL=... integrate.sh BRANCH DEFAULT_BRANCH DIRECTORY < tickets
set -euo pipefail

# No hooks: they are for people's commits, and could reject a merge.
git() { command git -c core.hooksPath=/dev/null "$@"; }

die() { echo "::error::$1"; exit 1; }

# What nobody committed does not count, and could hide that something is missing.
tidy() { git reset --quiet --hard && git clean --quiet -fd; }

# The whole directory, because ignored files, such as dependencies, also change what the
# next check says. An agent may have changed anything in .git too.
keep_copy() {
  rm -rf "$work/copy" && cp -a . "$work/copy" || die "Could not copy the repo."
}
undo() {
  find . -mindepth 1 -maxdepth 1 -exec rm -rf {} + && cp -a "$work/copy/." . ||
    die "Could not undo a merge."
}

# limited SECONDS COMMAND: whatever it leaves running, such as a server, ends with it.
limited() {
  local status=0
  FACTORY_COMMAND=$$ timeout --kill-after=1m "$1" bash -c "$2" < /dev/null || status=$?
  grep -lsz "^FACTORY_COMMAND=$$\$" /proc/[0-9]*/environ | cut -d / -f 3 | xargs -r kill -9 2> /dev/null || true
  return "$status"
}

# In a file, because a process that the check leaves behind would keep a pipe open.
passes_check() {
  local status=0
  tidy || die "Could not clean the repo."
  limited 1200 "$CHECK" > "$work/check.log" 2>&1 || status=$?
  cat "$work/check.log"
  [ "$status" -ne 124 ] || echo "The check ran out of time." | tee -a "$work/check.log"
  return "$status"
}

check_failed() {
  printf 'The repo'\''s check fails %s. It ends like this:\n\n~~~~\n%s\n~~~~\n' \
    "$1" "$(tail -n 30 "$work/check.log" | cut -c 1-300)"
}

# ask PROMPT PROBLEM WORKFLOWS BEFORE [COMMIT...]: an agent works on what is checked out.
# What it leaves has to pass the check, contain those commits and have the same workflow
# files as WORKFLOWS. If not, it says why in `reason`.
ask() {
  local prompt=$1 problem=$2 workflows=$3 before=$4 commit left
  shift 3
  left=$((MINUTES * 60 - SECONDS))
  [ "$left" -ge 300 ] || { reason="$problem There was no time left for an agent to try."; return 1; }
  [ "$left" -le 1800 ] || left=1800
  rm -f "$work/blocked.md" "$work/resolution.md"
  cat > "$work/prompt.md" <<PROMPT
$prompt

The repo's check is \`$CHECK\`. Its last output, if it ran, is in $work/check.log.
What you leave goes in $work/resolution.md or $work/blocked.md.
PROMPT

  echo "An agent tries: $problem"
  PROMPT_FILE=$work/prompt.md MODEL=large EFFORT=medium CREDENTIAL=$credential \
    limited "$left" "$AGENT" ||
    { reason="$problem The agent that tried to solve it failed or ran out of time."; return 1; }
  if [ -s "$work/blocked.md" ]; then
    reason=$(printf '%s The agent that tried says:\n\n%s' "$problem" "$(cat "$work/blocked.md")")
    return 1
  fi

  reason=
  tidy || reason="left a repo that Git cannot read"
  [ "$(git symbolic-ref --quiet HEAD)" = "refs/heads/$branch" ] || reason="left another branch checked out"
  [ "$(git rev-parse HEAD)" != "$before" ] || reason="changed nothing"
  for commit in "$@"; do
    git merge-base --is-ancestor "$commit" HEAD || reason="did not finish the merge, or rewrote commits"
  done
  # Not with `grep -q`: it stops reading, and then the pipe fails as if there were none.
  [ -z "$(git diff "$before" HEAD | grep -E '^\+(<{7}|>{7}) ')" ] || reason="left conflict marks"
  git diff --quiet "$workflows" HEAD -- .github/workflows || reason="edited workflow files"
  [ -z "$reason" ] || { reason="$problem The agent that tried $reason."; return 1; }
  passes_check || { reason=$(check_failed "after what an agent did to solve this: $problem"); return 1; }
}

# solve BEFORE COMMIT MERGED NAME PROBLEM: an agent finishes or repairs the merge of
# COMMIT into BEFORE. MERGED is the tree that Git makes on its own.
solve() {
  local before=$1 commit=$2 merged=$3 name=$4 problem=$5 made=
  # If Git finished the merge, its commit has to stay too.
  git rev-parse --verify --quiet MERGE_HEAD > /dev/null || made=$(git rev-parse HEAD)
  git update-ref refs/factory/head "$before"
  git update-ref refs/factory/incoming "$commit"
  ask "$prompt

## This merge

It brings $name into \`$branch\`. $problem" "$problem" "$merged" "$before" "$commit" $made
}

# One try per wave, which is why a second try of the script never asks again.
fix_checks() {
  local before
  if [ -f "$out/ci/fixed.md" ]; then
    rm "$out/ci/fixed.md"
    echo "An agent did fix them, but someone pushed to \`$branch\` meanwhile, and the fix was lost." > "$out/ci/failed.md"
  fi
  [ ! -f "$out/ci/failed.md" ] && [ -n "$tickets" ] && [ -f "$out/ci/checks.json" ] &&
    jq -e '.failed != []' "$out/ci/checks.json" > /dev/null || return 0

  echo "::group::Fix the checks that failed on the pull request"
  keep_copy
  before=$(git rev-parse HEAD)
  if ask "$(cat "$CI_PROMPT")

## This branch

\`git diff origin/$default...HEAD\` is what the spec has changed so far." "Some checks failed on the pull request." "$before" "$before"; then
    [ -s "$work/resolution.md" ] || echo "It does not say what it did." > "$work/resolution.md"
    cp "$work/resolution.md" "$out/ci/fixed.md"
  else
    undo
    printf '%s\n' "$reason" | tee "$out/ci/failed.md"
    echo "::warning::The checks that failed on the pull request could not be fixed."
  fi
  echo "::endgroup::"
}

# bring_in COMMIT NAME: fails with a `reason`, and then it changes nothing.
bring_in() {
  local commit=$1 name=$2 before merged problem status=0
  echo "::group::Merge $name"
  keep_copy
  before=$(git rev-parse HEAD)
  rm -f "$work/check.log" "$work/resolution.md"

  git merge-tree --write-tree --name-only --no-messages HEAD "$commit" > "$work/merge.txt" || status=$?
  merged=$(head -n 1 "$work/merge.txt")
  if [ "$status" -gt 1 ]; then
    reason="Git cannot merge $name."
  elif tail -n +2 "$work/merge.txt" | grep '^\.github/workflows/' > "$work/workflows.txt"; then
    # The factory writes no workflows, so no agent is needed to say no.
    reason="There are conflicts in workflow files, which the factory never edits: $(paste -sd ' ' "$work/workflows.txt")."
  else
    status=0
    git merge --no-ff -m "Merge $name into $branch" "$commit" || status=$?
    if [ "$status" -ne 0 ]; then
      problem="Merging it has conflicts."
      solve "$before" "$commit" "$merged" "$name" "$problem" && reason=
    elif passes_check; then
      reason=
    elif [ "$(git rev-parse HEAD)" = "$before" ]; then
      reason=$(check_failed "on \`$branch\` as it is, with nothing to merge")
    else
      problem="Git merges it, but then the repo's check fails."
      solve "$before" "$commit" "$merged" "$name" "$problem" && reason=
    fi
  fi
  [ -z "$reason" ] || undo
  echo "::endgroup::"
  [ -z "$reason" ]
}

start_from() {
  git switch --quiet --force --no-track --force-create "$branch" "$1" || die "Could not start from $1."
  tidy
}

reuse() {
  local solved=$1 found=$2
  git rev-parse --verify --quiet "$remote^{commit}" > /dev/null || return 1
  # Someone may have dropped commits on purpose, and the earlier result has them.
  [ -z "$found" ] || git merge-base --is-ancestor "$found" "$remote" || return 1
  start_from "$solved"
  bring_in "$remote" "what was pushed meanwhile"
}

start_over() {
  local start=$remote number commit
  rm -rf "$out/failed" "$out/solved"
  mkdir "$out/failed" "$out/solved"
  git rev-parse --verify --quiet "$start^{commit}" > /dev/null || start=origin/$default
  start_from "$start"

  # Also when there is nothing to merge: the check then speaks of the branch as it is.
  if ! bring_in "origin/$default" "$default"; then
    printf 'Could not bring `%s` into `%s`. %s\n' "$default" "$branch" "$reason" | tee "$out/stopped.md"
    die "$default cannot be brought into $branch."
  fi
  fix_checks
  while read -r number commit; do
    [ -n "$number" ] || continue
    reason="There was no time left in the run to merge it."
    if [ "$SECONDS" -lt $((MINUTES * 60)) ] && bring_in "$commit" "ticket #$number"; then
      [ ! -s "$work/resolution.md" ] || cp "$work/resolution.md" "$out/solved/$number.md"
    else
      printf '%s\n' "$reason" | tee "$out/failed/$number.md"
      echo "::warning::Ticket #$number is taken out of this wave."
    fi
  done <<<"$tickets"
}

# Bash reads all of it before it starts, so an agent cannot change what comes next.
main() {
  local usage="usage: integrate.sh BRANCH DEFAULT_BRANCH DIRECTORY"
  branch=${1:?$usage} default=${2:?$usage} out=${3:?$usage}
  : "${CHECK:?}" "${AGENT:?}" "${PROMPT:?}" "${CI_PROMPT:?}" "${MINUTES:=120}"
  remote=origin/$branch reason=
  credential=${CREDENTIAL:-}
  unset CREDENTIAL
  prompt=$(cat "$PROMPT")
  tickets=$(grep . || true)
  work=$(mktemp -d)
  mkdir -p "$out"

  local solved= found= tip
  if [ -f "$out/tip" ]; then
    solved=$(cat "$out/tip") found=$(cat "$out/found")
    [ ! -f "$out/branch.bundle" ] || git fetch --quiet "$out/branch.bundle" "refs/heads/$branch"
  fi
  rm -f "$out/tip" "$out/branch.bundle" "$out/stopped.md"
  { [ -n "$solved" ] && reuse "$solved" "$found"; } || start_over

  tip=$(git rev-parse HEAD)
  git rev-parse --verify --quiet "$remote" > "$out/found" || true
  # Git makes no empty bundles.
  [ -z "$(git rev-list -n 1 HEAD --not --remotes=origin)" ] ||
    git bundle create --quiet "$out/branch.bundle" "refs/heads/$branch" --not --remotes=origin
  echo "$tip" > "$out/tip"
  rm -rf "$work"
}

main "$@"; exit
