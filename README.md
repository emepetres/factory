# Factory

My software factory: agents that turn labelled issues in my repos into reviewed
pull requests, on GitHub Actions. Under construction.

## Tasks

![How the tasks connect](docs/tasks/overview.excalidraw.png)

| Task | Starts with | What it leaves |
|---|---|---|
| [Explore](docs/tasks/explore.md) | `factory:explore` on an issue | What the issue really needs, a label that says what comes next, and sometimes tickets for the three tasks below, to find out more first. Then it comes back to sum them up |
| [Prototype](docs/tasks/prototype.md) | `factory:prototype` on an issue | A draft pull request to try and never merge, and what to decide |
| [Research](docs/tasks/research.md) | `factory:research` on an issue | A comment with the answer, and the full report with its sources folded below |
| [Groundwork](docs/tasks/groundwork.md) | `factory:groundwork` on an issue | A comment with the result, and exact steps for a person if something is left |
| [Implement](docs/tasks/implement.md) | `factory:implement` on an issue | A draft pull request, which starts the review |
| [Implement-spec](docs/tasks/implement-spec.md) | `factory:implement-spec` on a spec | One draft pull request with all its tickets, which starts the review at the end |
| [Review](docs/tasks/review.md) | `factory:review` on a pull request | Its fixes, and a verdict with the decisions left for a person |
| [Resolve](docs/tasks/resolve.md) | Every night, or **Run workflow** | The pull requests with conflicts, up to date with their base |

## What is here

- `harness/`: the action that runs a coding agent on a prompt file: Claude Code or
  Copilot CLI, whichever the repo's credential belongs to. Another agent is another
  script here.
- `tasks/`: the prompt of each task, and a directory for implement-spec, which has
  several. The rest of a task is its reusable workflow
  in `.github/workflows/`: `explore.yml`, `prototype.yml`, `implement.yml`,
  `implement-spec.yml`, `review.yml`, `resolve.yml`, and `legwork.yml` for research
  and groundwork. In explore, prototype and `legwork.yml`, the last
  job is `come-back.yml`, which brings explore back to an issue.
- `.github/workflows/factory.yml`: what repos call. It decides which task each
  label starts, and what the clock starts.
- `scripts/labels.sh`: defines the factory's labels. Every run brings those of its
  repo up to date.
- `scripts/ticket.sh`: prints an issue with the comments that tasks may read, and the
  prototypes, the research and the groundwork that block it.
- `scripts/report.py`: writes the comment with an answer and its report, and the steps
  left for a person.
- `scripts/exploration.py`: checks the plan of the explore task, and decides which tickets it
  opens, which ones are its own and when it comes back. `scripts/come-back.sh` asks it, and
  adds the label.
- `scripts/prototypes.sh`: finds the pull requests with the prototypes of an issue.
- `scripts/pull-request.sh`: the same for a pull request and the issues it closes.
- `scripts/plan.py`: decides the next wave of a spec. Most of the others next to it are
  steps of the implement-spec task too. Each one says at its top what it does.
- `scripts/upload-images.sh`: uploads the screenshots that a text shows.
- `docs/`: what each task does, how to add a repo and how to maintain the factory.
- `repos.txt`: lists the repos that use the factory and the credential of each, for
  whoever has to change something in all of them. No run reads it.
- `GLOSSARY.md`: what the words mean here.
