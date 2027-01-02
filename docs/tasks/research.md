# Research

Answers a question from primary sources: official documentation, source code, standards. It
is for facts that are published somewhere, so that whoever decides, or builds, starts from
them.

![Flow of the research task](research.excalidraw.png)

## Trigger

`factory:research` is added to an issue, in one of two ways:

- **A person** adds it to any issue. [Explore](explore.md) does not have to run first.
- **Explore** opens a ticket with the question, which blocks the explored issue, and adds it
  there.

Adding it again answers again, with what people commented since.

## What it reads

- The issue, with the comments of people with write access, the findings of the explore
  task and what earlier runs of this task answered. Other comments are ignored.
- The [prototypes](prototype.md), the [groundwork](groundwork.md) and the other research
  that block the issue.
- The code on the default branch, as far as the question depends on it.
- The web.

## What it leaves

One comment on the issue: the answer first, and the full report folded below it, with a
source for each claim. Each run leaves a new one that stands on its own. There is no branch
and no pull request.

A ticket that explore opened is closed when the run ends. An issue that a person wrote stays
open: whoever asked closes it.

The issue also gets the label `research`, which tells the other tasks what it is.

Repos may be public, so the comment carries no secrets and no private data.

## What it triggers next

If [explore](explore.md) opened the ticket, the last of its tickets to end brings explore
back to the issue that it blocks, to sum them up. That happens once: running it again later does not.

If the issue blocks another one, [Explore](explore.md),
[Prototype](prototype.md), [Implement](implement.md) and
[Implement-spec](implement-spec.md) read the research when they work on that other one.
Closed or open, it makes no difference to what they read.

## Runs at the same time

One run at a time for each issue. Adding the label again during a run queues another.

## When it fails

The issue gets `factory:blocked` and a comment that names the step that failed. To retry,
add `factory:research` again. Comment on the issue first to guide it. If the answer was
already published, the comment says that nothing has to run again.

## Where it is defined

[Prompt](../../tasks/research.md) and [workflow](../../.github/workflows/legwork.yml), which
[Groundwork](groundwork.md) shares: it takes the name of the task as an input.

## In detail

Every step of the workflow. It has four jobs: `start` marks the issue, `agent` answers the
question, `finish` writes the answer on the issue, and `come-back` brings
[explore back](explore.md#coming-back) if this was the last ticket to end.

![Every step of the research task](research-detailed.excalidraw.png)

- **Jobs**: the agent reads the web, where anybody writes, so it works in a job that can
  only read and never gets the app's key. The other two write, and run nothing of the
  repo's.
- **Agent**: the [harness](../../harness/) picks Claude Code or Copilot CLI from the
  repo's credential, and gives it the prompt and Matt Pocock's skills. The `research` skill
  decides how to work. It leaves `answer.md` and `report.md` in `/tmp/report/`, which are in
  the `report` artifact too.
- **The comment**: [`report.py`](../../scripts/report.py) writes it. It fails if either file
  is missing, and takes the effect out of mentions, HTML tags and marks of the factory that
  the agent may bring from a page. Blocks of code stay as they are, so that people can
  copy them. If the report does not fit in a comment, it cuts it and
  says where the rest is.
- **Closing**: only if [`exploration.py`](../../scripts/exploration.py) says that explore
  opened the issue. It looks at who the author is and at a mark that only the workflow
  writes, so no text can make a run close what a person wrote.
- **Files of the factory**: all of them come from the commit of the workflow that is
  running, the harness included.
- **Tokens**: the agent gets none for GitHub. The app's token comments and closes. The workflow's own
  moves the labels, because GitHub starts no run for what it does.
- **Time**: 10 minutes for `start`, 60 for `agent`, 45 of them for the agent itself at
  most, and 10 for each of the other two.
