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
- After changing `harness/` or `scripts/labels.sh`, and to renew a secret or find
  out why images are missing, follow `docs/maintaining.md`.
- After changing a script that has tests next to it, run them all:
  `uv run --with pytest-xdist pytest -p no:cacheprovider -n auto -q scripts`.
- After changing a workflow, run `actionlint`. Try the implement-spec task from its
  branch before merging it: `docs/maintaining.md` says how.
- When a task's behaviour changes, update its page in `docs/tasks/` and the diagrams
  there, with the `draw` skill. A new task gets its own page and a row in `README.md`.
- To add a repo to the factory, follow `docs/adding-a-repo.md`.
