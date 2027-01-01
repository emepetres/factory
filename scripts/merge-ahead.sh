#!/usr/bin/env bash
# Leaves checked out, on no branch, all that Git can merge on its own of a wave, so that
# the repo's setup installs what the tickets need before integrate.sh merges them one by
# one: a script cannot call that action after each merge. Nothing here is kept.
# The standard input is integrate.sh's.
# Usage: merge-ahead.sh BRANCH DEFAULT_BRANCH < tickets
set -euo pipefail

branch=${1:?usage: merge-ahead.sh BRANCH DEFAULT_BRANCH}
default=${2:?usage: merge-ahead.sh BRANCH DEFAULT_BRANCH}

start=origin/$branch
git rev-parse --verify --quiet "$start^{commit}" > /dev/null || start=origin/$default
git switch --quiet --detach "$start"
for commit in "origin/$default" $(cut -d ' ' -f 2); do
  git -c core.hooksPath=/dev/null merge --quiet --no-edit "$commit" || git merge --abort
done
