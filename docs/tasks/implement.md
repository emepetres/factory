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
- The code on the default branch.

## What it leaves

- A new branch, `agent/issue-<number>-<run>`, with the change and its tests.
- A draft pull request that closes the issue, assigned to whoever added the label. It
  says what was built, what was left out and what the agent decided, with
  screenshots from before and after when the change shows in the UI.
- A comment on the issue with a link to the pull request.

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
