#!/usr/bin/env bash
# Pushes what integrate.sh left, from a job where no agent has run. It trusts only Git
# on what is in: a ticket is integrated if its commit is in the result. Prints:
#   integrated=[2,3]   the tickets of the wave that are on the branch now
#   moved=true         nothing was pushed, because someone moved the branch meanwhile
# While there is no branch, a wave that integrated nothing does not create it.
# It runs in a clone with every remote branch. DIRECTORY is integrate.sh's, and TICKETS
# has <n>/result.json for each ticket. The standard input is the wave, such as [2, 3].
# Usage: GH_TOKEN=... publish-branch.sh REMOTE_URL BRANCH DIRECTORY TICKETS < wave
set -euo pipefail

usage="usage: publish-branch.sh REMOTE_URL BRANCH DIRECTORY TICKETS"
remote=${1:?$usage} branch=${2:?$usage} directory=${3:?$usage} tickets=${4:?$usage}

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
  status=0
  bash "$(dirname "$0")/push.sh" "$remote" "$branch" "$found" >&2 || status=$?
  [ "$status" -ne 3 ] || { echo "moved=true"; exit; }
  [ "$status" -eq 0 ] || exit "$status"
fi
echo "integrated=$(jq -cs . <<<"$integrated")"
