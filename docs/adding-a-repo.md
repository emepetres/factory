# Adding a repo

How a repo joins the factory. You do every step except those marked **Javi**.
`emepetres/life-ledger` is the working example of every file named here.

## 1. Check that the repo qualifies

- It is software, personal and public. The credentials are approved for public
  repos only.
- It has tests that prove something. If not, stop: writing them is earlier work,
  in its own PR.

## 2. Open a PR with what the repo brings

- **Check command**: one command that runs the linters and the tests. The repo's
  CI runs this same command.
- `.github/actions/setup/action.yml`: installs what the check and the app need on
  `ubuntu-24.04`, one step per stack. The repo's CI uses it too. Leave it out if
  the runner already has everything.
- `AGENTS.md`: names the check command and asks for it before every commit. If the
  repo has a UI, it links a document that says how to start the app on a Linux
  runner and sign in with throwaway credentials. Follow that document yourself
  once, to prove it.
- `.github/workflows/factory.yml`, the caller: copy life-ledger's and change only
  `check`.

  ```bash
  gh api repos/emepetres/life-ledger/contents/.github/workflows/factory.yml \
    -H 'Accept: application/vnd.github.raw'
  ```

Done when CI passes on the PR, running the check command through the setup action.

Then merge it, without waiting for Javi: `issues` workflows only run from the default
branch.

## 3. Configure GitHub

In Bash, from the root of this repo, with `REPO=owner/name`:

```bash
bash scripts/labels.sh $REPO

# Only collaborators can create issues: an issue is a prompt.
gh api graphql -f id="$(gh api repos/$REPO --jq .node_id)" -f query='
  mutation($id: ID!) {
    updateRepository(input: {repositoryId: $id, issueCreationPolicy: COLLABORATORS_ONLY}) {
      repository { issueCreationPolicy }
    }
  }'
```

**Secrets.** Add `owner/name credential` to `repos.txt`, with one of the credentials
in [maintaining.md](maintaining.md#credentials): it decides which harness works on the
repo. Ask Javi which one. Then, also from the root of this repo, open the script in a
window of its own:

```bash
mintty -h error -e bash scripts/set-secrets.sh $REPO
```

**Javi** types the KeePassXC master password there, so it never reaches you. The
window closes if it worked and stays open with the error if not. `mintty` returns
as soon as it opens, whatever happens inside: wait for Javi, then look at the
dates in `gh secret list`.

**The app.** **Javi** opens <https://github.com/settings/installations>, configures
`carnero-factory` and adds the repo to its selected repositories.

**The images token.** **Javi** opens
<https://github.com/settings/personal-access-tokens>, edits
`carnero-factory-images` and adds the repo to its selected repositories. The
token itself stays the same.

Done when the mutation answered `COLLABORATORS_ONLY`, `gh secret list -R $REPO`
shows `HARNESS_CREDENTIAL`, `FACTORY_APP_KEY` and `FACTORY_IMAGES_TOKEN` updated
just now, and Javi says that the repo is added to the app and to the token.

## 4. Prove it with a real issue

Agree with Javi on a small, well-defined issue and add `factory:implement` to it.

Done when the run opens a draft PR, and the review run that follows leaves its
verdict there and marks it ready. If either fails, its comment on the issue or the
PR names the step. If the step is `token`, the app is
not installed on the repo or its key is wrong. If a text says that some images
could not be uploaded, see [the images token](maintaining.md#the-images-token).

## 5. Land it in the list

Land the line you added to `repos.txt`, in a PR to this repo.

## Leaving

Delete the caller, the three secrets and the `factory:` labels from the repo. The
other labels in `scripts/labels.sh` may be in use without the factory: ask first.
**Javi** removes it from the selected repositories of the app and of the images
token. Then take it off `repos.txt`.
