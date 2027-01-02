# Review

Reviews a pull request that it did not build, fixes what it can and leaves people
only the decisions.

![Flow of the review task](review.excalidraw.png)

## Trigger

`factory:review` is added to an open pull request. [Implement](implement.md) adds it
to the ones it opens, [Implement-spec](implement-spec.md) to that of a spec when no
ticket is left, and a person can add it to any other.

It does not run on pull requests from forks, which get no secrets, nor while the pull
request has conflicts: solve them, or wait for [Resolve](resolve.md), then add the label
again.

## What it reads

- The diff against the base branch, and the repo's standards.
- The issues that the pull request closes, as its spec. If it closes none, its own
  description.
- What people with write access said on the pull request. What they settled stays
  settled.

## What it leaves

- Its fixes, as new commits on the branch. They are pushed only if the repo's check
  command passes, and existing commits are never rewritten.
- The verdict, as a review on the pull request: a result for the standards and
  another for the spec, with what it fixed. `CHANGES REQUESTED` means that a decision
  is pending. Each decision is a comment on its line, with the options.
- The pull request marked as ready. That means a person can look at it, not that it
  is approved: the verdict neither approves nor blocks.

## What it triggers next

Nothing. A person settles the decisions and merges. To have the result reviewed again,
they add `factory:review` again.

## Runs at the same time

One run at a time for each pull request, counting those of [Resolve](resolve.md). If someone pushes to the branch during the
run, nothing of theirs is overwritten: the fixes go in a pull request of their own, the
verdict says that the newest commits have not been reviewed, and the pull request gets
`factory:blocked`. Merge the fixes if you want them, then add `factory:review` again.

## When it fails

The pull request gets `factory:blocked` and a comment that names the step that failed.
Any fixes it did not push are in the `commits` artifact of the run. To retry, add
`factory:review` again. Comment on the pull request first to guide it.

## Where it is defined

[Prompt](../../tasks/review.md) and [workflow](../../.github/workflows/review.yml).

## In detail

Every step of the workflow, by its id. It is a single job.

![From the label to a checked verdict](review-detailed-1.excalidraw.png)

![Publishing the verdict](review-detailed-2.excalidraw.png)

- **Agent**: the [harness](../../harness/) picks Claude Code or Copilot CLI from the
  repo's credential, and gives it the prompt and Matt Pocock's skills. It leaves its
  fixes as commits, `/tmp/verdict.md`, `/tmp/decisions.json` and the screenshots in
  `/tmp/evidence/`.
- **Push**: it only goes through if the branch is still at the commit that was reviewed
  (`--force-with-lease`), and `verdict` has checked that the fixes are on top of it. If
  GitHub refuses it for another reason, the step fails. If the branch is gone, the pull
  request with the fixes goes to the base branch.
- **Tokens**: the agent gets none for GitHub. The app's token pushes, publishes the
  verdict and comments. The workflow's own moves the labels, because GitHub starts no
  run for what it does.
- **Time**: 105 minutes for the job, 90 of them for the agent at most. That is for large
  pull requests, such as a spec's: small ones take what they need.
