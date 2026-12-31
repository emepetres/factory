#!/usr/bin/env bash
# Copies the factory's three secrets from KeePassXC to one or more repos.
# Usage: set-secrets.sh OWNER/REPO...
# The entry holds the harness credential as its password, the app's private key
# as the attachment key.pem, and the images token as the attribute images-token.
# FACTORY_KDBX overrides the database's path.
set -euo pipefail

: "${1:?usage: set-secrets.sh OWNER/REPO...}"
db=${FACTORY_KDBX:-$HOME/Sync/Safe/lock73.kdbx}
entry=Proyectos/factory
PATH="$PATH:/c/Program Files/KeePassXC"

[ -f "$db" ] || { echo "KeePassXC database not found: $db. Set FACTORY_KDBX to its path." >&2; exit 1; }

# Shown while typing: it is long, and this window closes afterwards.
read -rp "Master password for $db: " master
clear
# On Windows, keepassxc-cli ends its lines in CRLF.
keepass() { printf '%s\n' "$master" | keepassxc-cli "$@" | tr -d '\r'; }

# Read all of them before writing any.
credential=$(keepass show -q -s -a Password "$db" "$entry") ||
  { echo "Could not read the entry $entry: wrong master password, or no such entry." >&2; exit 1; }
key=$(keepass attachment-export -q --stdout "$db" "$entry" key.pem) ||
  { echo "Could not read the attachment key.pem of $entry." >&2; exit 1; }
images=$(keepass show -q -s -a images-token "$db" "$entry") ||
  { echo "Could not read the attribute images-token of $entry." >&2; exit 1; }
[ -n "$credential" ] || { echo "The entry $entry has no password." >&2; exit 1; }
[[ $key == *"PRIVATE KEY"* ]] || { echo "key.pem in $entry is not a private key." >&2; exit 1; }
[[ $images == github_pat_* ]] || { echo "images-token in $entry is not a fine-grained token." >&2; exit 1; }

for repo; do
  printf '%s' "$credential" | gh secret set HARNESS_CREDENTIAL -R "$repo"
  printf '%s\n' "$key" | gh secret set FACTORY_APP_KEY -R "$repo"
  printf '%s' "$images" | gh secret set FACTORY_IMAGES_TOKEN -R "$repo"
done
