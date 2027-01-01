# Factory

My software factory: agents that turn labelled issues in my repos into reviewed
pull requests, on GitHub Actions. Under construction.

- `harness/`: the action that runs a coding agent on a prompt file: Claude Code or
  Copilot CLI, whichever the repo's credential belongs to. Another agent is another
  script here.
- `tasks/`: the prompt of each task. The rest of a task is its reusable workflow
  in `.github/workflows/`: `explore.yml`, `implement.yml` and `review.yml`.
- `.github/workflows/factory.yml`: what repos call. It decides which task each
  label starts.
- `scripts/labels.sh`: defines the factory's labels. Every run brings those of its
  repo up to date.
- `scripts/ticket.sh`: prints an issue with the comments that tasks may read.
- `scripts/upload-images.sh`: uploads the screenshots that a text shows.
- `docs/`: how to add a repo and how to maintain the factory.
- `repos.txt`: lists the repos that use the factory and the credential of each, for
  whoever has to change something in all of them. No run reads it.
- `GLOSSARY.md`: what the words mean here.
