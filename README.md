# Factory

My software factory: agents that turn labelled issues in my repos into pull
requests, on GitHub Actions. Under construction.

- `harness/`: the action that runs a coding agent on a prompt file. Swapping the
  agent means rewriting this directory and the first line of each prompt.
- `tasks/`: the prompt of each task. The rest of a task is its reusable workflow
  in `.github/workflows/`, such as `implement.yml`, which repos call.
- `GLOSSARY.md`: what the words mean here.
