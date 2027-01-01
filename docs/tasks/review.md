# Review

Reviews a pull request that it did not build, fixes what it can and leaves people
only the decisions.

![Flow of the review task](review.excalidraw.png)

## Trigger

`factory:review` is added to an open pull request. [Implement](implement.md) adds it
to the ones it opens, and a person can add it to any other.

It does not run on pull requests from forks, which get no secrets, nor while the pull
request has conflicts: solve them, then add the label again.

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

One run at a time for each pull request. If someone pushes to the branch during the
run, nothing of theirs is overwritten: the fixes go in a pull request of their own, the
verdict says that the newest commits have not been reviewed, and the pull request gets
`factory:blocked`. Merge the fixes if you want them, then add `factory:review` again.

## When it fails

The pull request gets `factory:blocked` and a comment that names the step that failed.
Any fixes it did not push are in the `commits` artifact of the run. To retry, add
`factory:review` again. Comment on the pull request first to guide it.

## Where it is defined

[Prompt](../../tasks/review.md) and [workflow](../../.github/workflows/review.yml).
