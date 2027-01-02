# Implement

Builds an issue and opens a draft pull request with the result.

![Flow of the implement task](implement.excalidraw.png)

## Trigger

Someone adds `factory:implement` to an issue. [Explore](explore.md) does not have to
run first. If it did, the label accepts its proposal and its recommended answers,
except where a person's comment says otherwise.

## What it reads

- The issue, with the comments of people with write access and the findings of the
  explore task. Other comments are ignored.
- Its prototypes, if it had any: what people said about them, and their code. It builds
  what they decided, and writes the code again. See [Prototype](prototype.md).
- The [research](research.md) and the [groundwork](groundwork.md) that block it: the answer,
  the report and what people said there.
- The code on the default branch.

## What it leaves

- A new branch, `agent/issue-<number>-<run>`, with the change and its tests.
- A draft pull request that closes the issue, assigned to whoever added the label. It
  says what was built, what was left out and what the agent decided, with
  screenshots from before and after when the change shows in the UI.
- A comment on the issue with a link to the pull request.
- The pull requests of its prototypes closed, with a link to the new one.

No pull request opens unless the repo's check command passes.

## What it triggers next

[Review](review.md), always: the pull request opens with `factory:review`.

## Runs at the same time

One run at a time for each issue. Adding the label again during a run queues another,
which builds the issue again on a branch and a pull request of its own.

## When it fails

The issue gets `factory:blocked` and a comment that names the step that failed. Any
commits are in the `commits` artifact of the run. To retry, add `factory:implement`
again. It starts from scratch: edit the issue or comment on it first to guide it.

## Where it is defined

[Prompt](../../tasks/implement.md) and
[workflow](../../.github/workflows/implement.yml).

## In detail

Every step of the workflow, by its id. It is a single job.

![Every step of the implement task](implement-detailed.excalidraw.png)

- **Agent**: the [harness](../../harness/) picks Claude Code or Copilot CLI from the
  repo's credential, and gives it the prompt and Matt Pocock's skills. It leaves its
  commits, `/tmp/pr-body.md` and the screenshots in `/tmp/evidence/`.
- **Tokens**: the agent gets none for GitHub. The app's token pushes the branch, opens
  the pull request and comments. Its label starts the review, because GitHub starts no
  run for what the workflow's own token does. That one moves the labels of the issue,
  so that they start nothing.
- **Prototypes**: `prototypes` fetches their code from the pull requests, which keep it when
  the branch is gone, to `refs/factory/prototypes/`. `close-prototypes` runs after the pull
  request is open, so a failed build leaves them open for the retry.
- **Time**: 60 minutes for the job, 45 of them for the agent at most.
- **Commits of a failed run**: `patches` and `upload-patches` keep them whichever step
  fails after `branch`. If `pull-request` is the one that fails, they are also on the
  branch, which is already pushed.
