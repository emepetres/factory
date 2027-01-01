#!/usr/bin/env bash
# Merges the default branch and the tickets of a wave into a spec's integration
# branch, and leaves it checked out. The repo's check runs after each merge. If one
# has conflicts or its check fails, it says which and fails. It pushes nothing.
#
# It runs in a clone of the repo, with its remote branches up to date. The branch is
# the remote's or, if there is none, starts from the default branch. The standard
# input has one line for each ticket: its number and the commit to merge.
# Usage: CHECK=... integrate.sh BRANCH DEFAULT_BRANCH < tickets
set -euo pipefail

branch=${1:?usage: integrate.sh BRANCH DEFAULT_BRANCH}
default=${2:?usage: integrate.sh BRANCH DEFAULT_BRANCH}
: "${CHECK:?}"

fail() { echo "::error::$1"; exit 1; }

# No hooks: they are for people's commits, and could reject a merge.
git() { command git -c core.hooksPath=/dev/null "$@"; }

# bring_in COMMIT NAME
bring_in() {
  echo "::group::Merge $2"
  if ! git merge --no-ff -m "Merge $2 into $branch" "$1"; then
    git status --short
    git merge --abort || true
    fail "$2 cannot be merged into $branch without solving conflicts."
  fi
  bash -c "$CHECK" < /dev/null || fail "The repo's check fails with $2 merged into $branch."
  echo "::endgroup::"
}

start=origin/$branch
git rev-parse --verify --quiet "$start^{commit}" > /dev/null || start=origin/$default
git switch --quiet --no-track --force-create "$branch" "$start"

# Also when there is nothing to merge: the check then speaks of the branch as it is.
bring_in "origin/$default" "$default"
while read -r number commit; do
  bring_in "$commit" "ticket #$number"
done
