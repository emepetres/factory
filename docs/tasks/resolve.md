# Resolve

Brings the pull requests that have conflicts up to date with their base, so that in the
morning people can review and merge them.

![Flow of the resolve task](resolve.excalidraw.png)

## Trigger

Every night, from the clock in the repo's caller. A person can also start it with
**Run workflow**, in the repo's Actions, or from a terminal:

```bash
gh workflow run factory.yml -R OWNER/REPO
```

That helps after merging a pull request that leaves others with conflicts. There is no
label, because GitHub starts no `pull_request` run while there are conflicts.

Either way it takes every open pull request that has conflicts with its base, drafts
included, whoever opened it. It leaves out:

- those without conflicts, even if they are behind their base;
- those from forks, and those of other bots, which update their own;
- those with `factory:blocked` or `factory:in-progress`;
- [prototypes](prototype.md), which are never merged.

## What it reads

- What each side changed since they parted, and why, from their commits.
- The pull request's description, the issues it closes, and what people with write
  access said on both. What they settled stays settled.

## What it leaves

- A merge commit on the branch, which brings its base in. It keeps what both sides
  wanted, and changes other lines only when the merge needs it. It is pushed only if
  the repo's check command passes, and existing commits are never rewritten:
  [the reasons](../adr/0002-resolve-merges-the-base.md).
- A comment that says how each conflict was solved, and where to look twice.

A draft stays a draft.

## What it triggers next

Nothing. Nobody has reviewed the merge: to have it reviewed, a person adds
`factory:review`. A `factory:review` that was added during the conflicts started
nothing: take it off and add it again.

## Runs at the same time

One sweep at a time in each repo, with up to three pull requests at once. Resolve and
[Review](review.md) never work on the same pull request at the same time. If someone
pushes to the branch during the run, theirs stays and the merge is discarded: the next
night starts again from there.

Each pull request is brought up to date with its base, not with the others. Merging one
may leave another with conflicts again.

## When it fails

The pull request gets `factory:blocked` and a comment when a person has to step in:

- both sides want different things and nothing says which one wins;
- the base seems to have made the pull request pointless: it is never closed;
- the conflicts are in `.github/workflows/`, which the factory does not edit;
- a step failed, such as the check.

Nothing is pushed. Solve the conflicts, or comment on the pull request to guide the next
run, and remove `factory:blocked`. Until then, every night skips it.

## Where it is defined

[Prompt](../../tasks/resolve.md) and [workflow](../../.github/workflows/resolve.yml).

## In detail

Every step of the workflow, by its id. It has two jobs: `find` looks for the pull
requests with conflicts, and `resolve` runs once for each.

![Every step of the resolve task](resolve-detailed.excalidraw.png)

- **Conflicts**: Git finds them, in `find` and again in `start`, because a run may have
  waited for others. No agent starts unless there are some.
- **Agent**: the [harness](../../harness/) picks Claude Code or Copilot CLI from the
  repo's credential, and gives it the prompt and Matt Pocock's skills. It leaves the
  merge commit and `/tmp/resolution.md`, or only `/tmp/blocked.md`.
- **Check of the result**: `result` wants both sides in the history, no conflict marks
  and the workflow files as Git merged them.
- **Push**: it only goes through if the branch is still at the commit that was merged
  (`--force-with-lease`). If GitHub refuses it for another reason, the step fails.
- **Tokens**: the agent gets none for GitHub. The app's token pushes, so that the repo's
  CI runs, and comments. The workflow's own moves the labels, because GitHub starts no
  run for what it does.
- **Time**: 10 minutes for `find` and 45 for each pull request, 30 of them for the agent
  at most.
