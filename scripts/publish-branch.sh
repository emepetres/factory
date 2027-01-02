#!/usr/bin/env bash
# Pushes what integrate.sh left, from a job where no agent has run. It trusts only Git
# on what is in: a ticket is integrated if its commit is in the result. And it fails if the
# workflow files are not the ones that Git gets by merging the default branch into the
# branch: people change them there, and the factory never does. Prints:
#   integrated=[2,3]   the tickets of the wave that are on the branch now
#   moved=true         nothing was pushed, because someone moved the branch meanwhile
# While there is no branch, a wave that integrated nothing does not create it.
# It runs in a clone with every remote branch. DIRECTORY is integrate.sh's, and TICKETS
# has <n>/result.json for each ticket. The standard input is the wave, such as [2, 3].
# Usage: GH_TOKEN=... publish-branch.sh REMOTE_URL BRANCH DEFAULT_BRANCH DIRECTORY TICKETS < wave
set -euo pipefail

usage="usage: publish-branch.sh REMOTE_URL BRANCH DEFAULT_BRANCH DIRECTORY TICKETS"
remote=${1:?$usage} branch=${2:?$usage} default=${3:?$usage} directory=${4:?$usage} tickets=${5:?$usage}

wave=$(jq -r 'join(" ")')
tip=$(cat "$directory/tip") found=$(cat "$directory/found")
[ ! -f "$directory/branch.bundle" ] ||
  git fetch --quiet "$directory/branch.bundle" "refs/heads/$branch" >&2
git switch --quiet --detach "$tip" >&2

integrated=
for ticket in $wave; do
  ! git merge-base --is-ancestor "$(jq -r .commit "$tickets/$ticket/result.json")" HEAD ||
    integrated+="$ticket "
done

if [ -n "$integrated$found" ] || [ -z "$wave" ]; then
  # The default branch as it was merged: it may have moved since.
  base=$(git merge-base "origin/$default" HEAD)
  # It exits with 1 if other files have conflicts, which an agent may have solved.
  merged=$(git merge-tree --write-tree --no-messages "${found:-$base}" "$base") || [ "$?" -eq 1 ]
  git diff --quiet "$(head -n 1 <<<"$merged")" HEAD -- .github/workflows ||
    { echo "::error::The result changes workflow files, which the factory never does: nothing is pushed."; exit 1; }
  status=0
  bash "$(dirname "$0")/push.sh" "$remote" "$branch" "$found" >&2 || status=$?
  [ "$status" -ne 3 ] || { echo "moved=true"; exit; }
  [ "$status" -eq 0 ] || exit "$status"
fi
echo "integrated=$(jq -cs . <<<"$integrated")"
