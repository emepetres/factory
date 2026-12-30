#!/usr/bin/env bash
# Defines every label of the factory, and creates or corrects them in a repo.
# It never deletes any. Every run executes it, and so does whoever adds a repo.
# Usage: labels.sh OWNER/REPO
set -euo pipefail

repo=${1:?usage: labels.sh OWNER/REPO}

label() { gh label create "$1" -R "$repo" --force --color "$2" --description "$3"; }

label factory:implement 5319E7 "Ask the software factory to build this issue"
label factory:review 0E8A16 "Ask the software factory to review this pull request"
label factory:in-progress FBCA04 "The software factory is working on this now"
label factory:blocked B60205 "The factory's last run here needs a person; its comment says what to do"
