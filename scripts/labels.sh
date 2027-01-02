#!/usr/bin/env bash
# Defines every label of the factory, and creates them in a repo. It corrects the
# `factory:` ones, and leaves the others as they are if the repo already has them:
# they may belong to its team. It never deletes any. Every run executes it, and so
# does whoever adds a repo.
# Usage: labels.sh OWNER/REPO
set -euo pipefail

repo=${1:?usage: labels.sh OWNER/REPO}

label() { gh label create "$1" -R "$repo" --force --color "$2" --description "$3"; }

label factory:explore 1D76DB "Ask the software factory to explore this issue before anyone builds it"
label factory:prototype D4C5F9 "Ask the software factory for a prototype of this issue, or to change the one it has"
label factory:research C5DEF5 "Ask the software factory to answer this issue from primary sources"
label factory:groundwork BFDADC "Ask the software factory to do the legwork of this issue, which needs no code to merge"
label factory:implement 5319E7 "Ask the software factory to build this issue"
label factory:implement-spec 5319E7 "Ask the software factory to build this spec, ticket by ticket, in one pull request"
label factory:review 0E8A16 "Ask the software factory to review this pull request"
label factory:in-progress FBCA04 "The software factory is working on this now"
label factory:blocked B60205 "The factory's last run here needs a person; its comment says what to do"

# What an explored issue needs next. The names are those of the triage skill where
# it has one.
existing=$(gh label list -R "$repo" --limit 1000 --json name --jq '.[].name')
outcome() {
  grep -qixF -- "$1" <<<"$existing" ||
    gh label create "$1" -R "$repo" --color "$2" --description "$3" ||
    echo "Could not create $1: another run may have just done it."
}

outcome ready-for-agent 0E8A16 "Clear enough for an agent to build it, once a person approves"
outcome needs-grilling D93F0B "Someone has to make decisions before this is built"
outcome needs-info FBCA04 "Waiting for information that only someone else has"
outcome ready-for-human 0E8A16 "Clear, but a person has to do it"
outcome ready-to-close CFD3D7 "Already done, or its claims do not hold: close it if you agree"

# Not outcomes, but they may be the team's too. They say what an issue is, and the first
# one also goes on the pull request with the prototype.
outcome prototype D4C5F9 "Throwaway code to answer a question: never merge it"
outcome research C5DEF5 "A question answered from its sources, in a comment"
outcome groundwork BFDADC "Work that leaves a fact or unblocks something, and no code to merge"
