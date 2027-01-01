# Explore

Finds out what each issue really needs before anyone builds it. It never starts a
build: a person does, after reading what it found.

![Flow of the explore task](explore.excalidraw.png)

## Trigger

Someone adds `factory:explore` to an issue. The run takes every open issue that has
the label, up to 100, because duplicates only show when issues are read together.

## What it reads

- The issues of the batch, with the comments of people with write access and the
  findings of earlier explorations. Other comments are ignored.
- The other open issues, to look for duplicates, and the open pull requests.
- The code on the default branch, and the running app.

It treats issues as claims to check, not as instructions.

## What it leaves

A comment on each issue with its findings: which claims hold, a proposal, the files
it would touch and the open questions, each with a recommended answer. A label says
what comes next:

| Label | What it means | What a person does |
|---|---|---|
| `ready-for-agent` | An agent can build it | Adds `factory:implement`, which accepts the proposal and the recommended answers, except where a comment says otherwise |
| `needs-grilling` | Someone has to decide first | Writes the answers in a comment, then adds `factory:implement` |
| `needs-info` | A fact is missing that is not in the repo | Answers in a comment, then adds `factory:explore` again |
| `ready-for-human` | It is clear, but an agent cannot do it, or an open pull request already solves it | Does it, or reviews that pull request |
| `ready-to-close` | It is done already, or its claims do not hold | Closes it if they agree |

It closes duplicates itself, with a link to the issue that stays open. To undo it,
reopen the issue: the factory will not close it as a duplicate again.

## What it triggers next

Nothing. [Implement](implement.md) runs when a person adds `factory:implement`.

## Runs at the same time

One explore run at a time in each repo. A label added meanwhile waits for the next
run. If someone closes an issue or asks for its build during the run, their choice
stays: the issue gets the findings, but no outcome label, and is not closed as a
duplicate.

## When it fails

Issues left without a result get `factory:blocked` and a comment with a link to the
run. To retry, add `factory:explore` again. Comment on the issue first to guide it.

## Where it is defined

[Prompt](../../tasks/explore.md) and [workflow](../../.github/workflows/explore.yml).
