# Factory

- Write everything in this repo in English, with the terms in `GLOSSARY.md`.
- Keep it small: between two options that work, take the smaller one. Code of
  our own is shell, or Python with uv.
- This repo and its run logs are public, and other repos call it at `@main`: a push
  to `main` is live in all of them.
- After changing `harness/`, run the check on that branch and read its result:
  `gh workflow run harness-check.yml --ref <branch>`. It spends subscription usage.
- To add a repo to the factory, or to set its secrets again, follow
  `docs/adding-a-repo.md`.
