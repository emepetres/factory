#!/usr/bin/env bash
# Pushes HEAD to a branch, only if the branch is still where the run found it. It
# never drops a commit: HEAD has to be on top of the one it expects there. If someone
# moved the branch meanwhile, it exits with 3.
# Usage: GH_TOKEN=... push.sh REMOTE_URL BRANCH EXPECTED_COMMIT
# An empty EXPECTED_COMMIT means that the branch must not exist.
set -euo pipefail

usage="usage: push.sh REMOTE_URL BRANCH EXPECTED_COMMIT"
remote=${1:?$usage} branch=${2:?$usage} expected=${3?$usage}

[ -z "$expected" ] || git merge-base --is-ancestor "$expected" HEAD ||
  { echo "::error::HEAD is not on top of $expected, where $branch was."; exit 1; }

auth=$(printf 'x-access-token:%s' "$GH_TOKEN" | base64 -w0)
echo "::add-mask::$auth"
# No hooks: they are code an agent may have written, and the token is here.
with_auth() {
  git -c core.hooksPath=/dev/null \
    -c "http.https://github.com/.extraheader=AUTHORIZATION: basic $auth" "$@"
}

! with_auth push --force-with-lease="refs/heads/$branch:$expected" "$remote" "HEAD:refs/heads/$branch" || exit 0
now=$(with_auth ls-remote "$remote" "refs/heads/$branch" | cut -f 1)
# It did arrive, now or in an earlier try.
[ "$now" != "$(git rev-parse HEAD)" ] || exit 0
[ "$now" != "$expected" ] || { echo "::error::The push was refused, and not because $branch changed."; exit 1; }
echo "$branch changed during the run."
exit 3
