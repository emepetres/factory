#!/usr/bin/env bash
# Copies the factory's three secrets from KeePassXC to one or more repos.
# Usage: set-secrets.sh OWNER/REPO...
# repos.txt says which harness credential each repo gets. The entry holds Claude's as
# its password and the others as attributes, the app's private key as the attachment
# key.pem, and the images token as the attribute images-token.
# FACTORY_KDBX overrides the database's path.
set -euo pipefail

: "${1:?usage: set-secrets.sh OWNER/REPO...}"
db=${FACTORY_KDBX:-$HOME/Sync/Safe/lock73.kdbx}
entry=Proyectos/factory
PATH="$PATH:/c/Program Files/KeePassXC"

declare -A wanted # The credential of each repo, by name.
for repo; do
  name=$(tr -d '\r' <"$(dirname "$0")/../repos.txt" | awk -v repo="$repo" '$1 == repo { print $2 }')
  case $name in
    claude | copilot | copilot-byok) wanted[$repo]=$name ;;
    *) echo "repos.txt gives $repo no known credential: '$name'." >&2; exit 1 ;;
  esac
done

[ -f "$db" ] || { echo "KeePassXC database not found: $db. Set FACTORY_KDBX to its path." >&2; exit 1; }

# Shown while typing: it is long, and this window closes afterwards.
read -rp "Master password for $db: " master
clear
# On Windows, keepassxc-cli ends its lines in CRLF.
keepass() { printf '%s\n' "$master" | keepassxc-cli "$@" | tr -d '\r'; }

# Read all of them before writing any.
declare -A credentials
for name in "${wanted[@]}"; do
  attribute=$name
  [ "$name" != claude ] || attribute=Password
  credentials[$name]=$(keepass show -q -s -a "$attribute" "$db" "$entry") ||
    { echo "Could not read $attribute of $entry: wrong master password, or it is not there." >&2; exit 1; }
  [ -n "${credentials[$name]}" ] || { echo "$attribute of $entry is empty." >&2; exit 1; }
done
# In one line, so that GitHub masks it whole in the logs.
if [ -n "${credentials[copilot-byok]:-}" ]; then
  credentials[copilot-byok]=$(jq -ce . <<<"${credentials[copilot-byok]}") ||
    { echo "copilot-byok of $entry is not valid JSON." >&2; exit 1; }
fi
key=$(keepass attachment-export -q --stdout "$db" "$entry" key.pem) ||
  { echo "Could not read the attachment key.pem of $entry." >&2; exit 1; }
images=$(keepass show -q -s -a images-token "$db" "$entry") ||
  { echo "Could not read the attribute images-token of $entry." >&2; exit 1; }
[[ $key == *"PRIVATE KEY"* ]] || { echo "key.pem in $entry is not a private key." >&2; exit 1; }
[[ $images == github_pat_* ]] || { echo "images-token in $entry is not a fine-grained token." >&2; exit 1; }

for repo; do
  printf '%s' "${credentials[${wanted[$repo]}]}" | gh secret set HARNESS_CREDENTIAL -R "$repo"
  printf '%s\n' "$key" | gh secret set FACTORY_APP_KEY -R "$repo"
  printf '%s' "$images" | gh secret set FACTORY_IMAGES_TOKEN -R "$repo"
done
