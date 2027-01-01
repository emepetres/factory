#!/usr/bin/env bash
# Pushes HEAD to a branch, only if the branch is still where the run found it. It
# never drops a commit: HEAD has to be on top of the one it expects there.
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
git -c core.hooksPath=/dev/null \
  -c "http.https://github.com/.extraheader=AUTHORIZATION: basic $auth" \
  push --force-with-lease="refs/heads/$branch:$expected" "$remote" "HEAD:refs/heads/$branch"
