# Factory

- Write everything in this repo in English, with the terms in `GLOSSARY.md`.
- Keep it small: between two options that work, take the smaller one. Code of
  our own is shell, or Python with uv.
- Design every task for a repo that a team shares, although today's repos have one
  owner: the company factory will start as a copy of this one. While a run works,
  others may push, comment or change labels, and whoever reads its result may not
  have started it. Never overwrite or lose anyone's work. This is about how a task
  behaves, not a reason to add features nobody uses yet.
- This repo and its run logs are public, and other repos call it at `@main`: a push
  to `main` is live in all of them.
- After changing `harness/`, run the check on that branch and read its result:
  `gh workflow run harness-check.yml --ref <branch>`. It spends subscription usage.
- After merging a new label in `scripts/labels.sh`, run the script for every repo in
  `repos.txt`. Otherwise it reaches each one with its next run, and a label that
  starts a task cannot be used until then.
- To add a repo to the factory, or to set its secrets again, follow
  `docs/adding-a-repo.md`.
