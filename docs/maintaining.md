# Maintaining the factory

You do every step except those marked **Javi**. Run the commands in Bash, from the
root of this repo.

## After changing `harness/`

Run the check on that branch and read its result. It runs each harness, and spends
usage of both.

```bash
gh workflow run harness-check.yml --ref <branch>
```

## Trying implement-spec before merging it

Repos call the factory at `@main`, so a branch of the factory is tried from a branch of
a repo in `repos.txt`, with a workflow that calls the task directly. It uses the repo's
real secrets and spends its quota: keep the tickets tiny. Everything is public.

1. Run the tests and `actionlint`, then push your factory branch. The trial takes every
   file of the task from that branch, except the review, which runs from `main`.
2. In the repo, create a throwaway spec and its tickets, and link them. Without tickets,
   the first run creates them: delete those too at the end. `$ID` is the `id` of an
   issue, not its number:

   ```bash
   gh api repos/$REPO/issues -f title="Trial: ..." -f body="..." --jq '"\(.number) \(.id)"'
   gh api repos/$REPO/issues/$SPEC/sub_issues -F sub_issue_id=$ID
   gh api repos/$REPO/issues/$TICKET/dependencies/blocked_by -F issue_id=$ID
   ```

3. Add `factory:implement-spec` to the spec yourself, so that the pull request has
   somebody to be assigned to. If the repo does not have the label, create it. While
   `main` does not know it, it only leaves a skipped run.
4. In a fresh clone, push a branch `trial/spec-<number>` from the default branch, with
   this as `.github/workflows/factory-trial.yml`. Copy `permissions`, `check` and
   `secrets` from the repo's caller:

   ```yaml
   name: factory-trial
   on:
     push:
       branches: [trial/spec-<number>]
   permissions: # those of the caller
   jobs:
     trial:
       concurrency:
         group: implement-spec-<number>
       uses: emepetres/factory/.github/workflows/implement-spec.yml@<factory branch>
       with:
         spec: <number>
         check: <the caller's>
       secrets: # those of the caller
   ```

5. That push starts the first wave. Each run ends by adding the label, which starts
   nothing here: start the next one with an empty commit. It waits if the last one has
   not ended.

   ```bash
   git commit --allow-empty -m "Trial: next wave" && git push
   ```

   When the spec stops, resume it as a person would: add the label yourself, then push.
   Who added it last decides whether failed tickets are built again.

   To try a failure that only CI catches, commit a workflow with a check of its own,
   `on: pull_request`, to `agent/spec-<number>` between two waves, and wait for it to end
   before starting the next one.

   The last run finds no open ticket and adds `factory:review`, which starts a real
   review. To skip it, do not start that run.

**Never merge the trial's pull request**: in life-ledger, `main` is deployed.

When you finish, cancel what is still running, then close the pull request and delete
the issues (`gh issue delete`, or close them if you cannot), the branches `trial/spec-*` and
`agent/spec-*` of this trial, and the label `factory:implement-spec` if `main` does not
define it yet. Check that nothing is left:

```bash
gh api --paginate repos/$REPO/branches --jq '.[].name'
gh issue list -R $REPO --search "Trial in:title" --state open
gh pr list -R $REPO
gh label list -R $REPO --search factory:
```

## After merging a new label

Run `scripts/labels.sh` for every repo in `repos.txt`. Otherwise the label reaches
each one with its next run, and one that starts a task cannot be used until then.

```bash
for repo in $(cut -d' ' -f1 repos.txt); do bash scripts/labels.sh "$repo"; done
```

## When the nightly run stops

In a public repo, GitHub disables workflows with a clock after 60 days without activity.
The caller is a single workflow, so labels probably stop starting tasks too, although
GitHub does not say so. New activity may not be enough to turn it on again: do it by hand.

```bash
gh workflow enable factory.yml -R <repo>
```

A commit that changes the `cron` line of the caller also does it, if its author can write
to the repo.

## Secrets

The three live in KeePassXC, in the entry `Proyectos/factory`, and each repo has a
copy.

| Secret | In the entry | What it is |
|---|---|---|
| `HARNESS_CREDENTIAL` | One of the [credentials](#credentials) | What the coding agent signs in with |
| `FACTORY_APP_KEY` | Attachment `key.pem` | Private key of the app `carnero-factory` |
| `FACTORY_IMAGES_TOKEN` | Attribute `images-token` | Javi's personal token, only to upload images |

When one changes, **Javi** updates the entry. Then copy them to every repo, in a
window of its own:

```bash
mintty -h error -e bash scripts/set-secrets.sh $(cut -d' ' -f1 repos.txt)
```

**Javi** types the KeePassXC master password there, so it never reaches you. The
window closes if it worked and stays open with the error if not.

Done when `gh secret list -R <repo>` shows the new dates in each repo.

## Credentials

`repos.txt` gives the credential of each repo, and that decides its harness. To move a
repo to another one, change its line and copy its secrets again.

| In `repos.txt` | In the entry | Harness | What it is |
|---|---|---|---|
| `claude` | Password | Claude Code | Token from `claude setup-token` |
| `copilot` | Attribute `copilot` | Copilot CLI | Javi's fine-grained token, which spends his Copilot licence |
| `copilot-byok` | Attribute `copilot-byok` | Copilot CLI | JSON with a model provider of our own. It needs no Copilot licence |

**`copilot`.** **Javi** creates it at
<https://github.com/settings/personal-access-tokens/new>: resource owner `emepetres`,
no repository access beyond public ones, and only the account permission
`Copilot Requests`. The models it uses are in `harness/copilot.sh`.

**`copilot-byok`.** A Copilot
[`providers.json`](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/use-byok-models)
whose models have the ids `large`, `standard` and `small`, each with the name the
provider knows it by in `wireModel`. Set the real limits of each model. Each one needs
tool calls and the efforts `low`, `medium` and `high`, and `large` also needs images:
the tasks look at screenshots. Runs hide the URL and the key in their logs, and use
nothing of GitHub's Copilot service.

```json
{
  "providers": [
    { "name": "company", "type": "openai", "baseUrl": "https://example.com/v1", "apiKey": "..." }
  ],
  "models": [
    {
      "id": "large", "provider": "company", "wireModel": "...",
      "maxPromptTokens": 200000, "maxOutputTokens": 32000,
      "capabilities": { "supports": { "toolCalls": true, "streaming": true, "vision": true, "reasoning_effort": ["low", "medium", "high"] } }
    }
  ]
}
```

GPT models may need `"wireApi": "responses"` in the provider.

The harness check has secrets of its own in this repo: `HARNESS_CREDENTIAL` for
`claude`, `HARNESS_CREDENTIAL_COPILOT` for `copilot` and `HARNESS_CREDENTIAL_BYOK` for
`copilot-byok`, whose JSON goes in one line. **Javi** pastes each one when this asks:

```bash
gh secret set HARNESS_CREDENTIAL_COPILOT -R emepetres/factory
```

## The images token

GitHub takes uploaded images from people, not from apps, so the factory uploads its
screenshots with a personal token of Javi's. It does nothing else with it: the app
still writes every text.

It is a person's token on the machine where the agent works, so keep it to the
factory's repos and to the one permission below.

### When images are missing

A text that says "Some images could not be uploaded" comes from a run with a
warning for each image, which carries GitHub's answer. The images are still in the
artifacts of that run: `evidence`, or `ticket-<number>` if it was building a spec.

- `Bad credentials`: the token expired, was revoked, or the repo lacks the secret.
  Renew it, or copy the secrets again.
- `Not Found`: the repo is not among the token's selected repositories, or the token
  lacks its permission.
- No answer, after an error reading the file: the agent named an image it did not
  save. Nothing to maintain.

### Create it

**Javi**, at <https://github.com/settings/personal-access-tokens/new>:

| Field | Value |
|---|---|
| Token name | `carnero-factory-images` |
| Description | `Uploads the factory's screenshots. Nothing else.` |
| Resource owner | `emepetres` |
| Expiration | Custom, one year from today |
| Repository access | Only select repositories: those in `repos.txt` |
| Permissions | Repositories, `Pull requests`: Read and write. GitHub adds `Metadata` |

**Generate token** shows it once. Save it in KeePassXC as the protected attribute
`images-token` of `Proyectos/factory`, with its expiry date in the notes. Then copy
the secrets as above.

### Renew it

Before the date in the notes. **Javi** opens
<https://github.com/settings/personal-access-tokens>, chooses
`carnero-factory-images` and **Regenerate token**, for another year. Check that its
repositories and its permission are still those above. The old value stops working:
save the new one and its date in KeePassXC, and copy the secrets.

### If it leaks

**Javi** deletes it on that same page first. Then create it again.

### Retire it

When [cli/cli#14309](https://github.com/cli/cli/issues/14309) says that apps can
upload images: use the app's token in `scripts/upload-images.sh`, take
`FACTORY_IMAGES_TOKEN` out of the callers first and then out of the workflows, and
delete the secret from each repo, the token from GitHub and this section.
