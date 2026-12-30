#!/usr/bin/env bash
# Defines every label of the factory, and creates or corrects them in a repo.
# It never deletes any. Every run executes it, and so does whoever adds a repo.
# Usage: labels.sh OWNER/REPO
set -euo pipefail

repo=${1:?usage: labels.sh OWNER/REPO}

label() { gh label create "$1" -R "$repo" --force --color "$2" --description "$3"; }

label factory:implement 5319E7 "Have the software factory build this issue"
label factory:blocked B60205 "The factory's last run on this issue failed; its comment says how to retry"
label factory:review 0E8A16 "Built by the factory, passes the check, ready for review"
