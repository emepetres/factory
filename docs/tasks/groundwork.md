# Groundwork

Does work whose result is a fact or something unblocked, and not code to merge. It
investigates, measures, runs things and prepares short scripts. What an agent cannot do is
left as exact steps, so that the part of a person is short.

It is for what has to be done to find it out. If the answer is published somewhere, that is
[Research](research.md). If people have to see it or try it, it is a
[Prototype](prototype.md).

![Flow of the groundwork task](groundwork.excalidraw.png)

## Trigger

`factory:groundwork` is added to an issue, in one of two ways:

- **A person** adds it to any issue. [Explore](explore.md) does not have to run first.
- **Explore** opens a ticket with what has to be done, which blocks the explored issue, and
  adds it there.

Adding it again goes on from the last run, with what people commented since: for example,
what came out of the steps that it left them.

## What it reads

- The issue, with the comments of people with write access, the findings of the explore
  task and what earlier runs of this task did. Other comments are ignored.
- The [prototypes](prototype.md), the [research](research.md) and the other groundwork that
  block the issue.
- The code on the default branch, as far as the work depends on it.
- The web.

## What it leaves

One comment on the issue: the result first, then the steps for a person if something is
left, and the full report folded below, with what it ran and the scripts. Each run leaves a
new one that stands on its own. There is no branch and no pull request.

A ticket that explore opened is closed if nothing is left for a person. If something is, it
stays open until they have done it. An issue that a person wrote always stays open: whoever
asked closes it.

| Label | When |
|---|---|
| `groundwork` | Always: it tells the other tasks what the issue is |
| `ready-for-human` | Something is left for a person. A run that leaves nothing takes it off |

**What it leaves for a person**: whatever needs an account, a key, hardware or private data,
and whatever changes something real. The agent has no credentials, and it may change nothing
outside its machine. Repos may be public, so the comment carries no secrets and no private
data, and the steps say what not to paste back.

**If the work needs a lot of code**, it was a prototype: the run says so and stops. The step
for a person is to add `factory:prototype`.

## What it triggers next

If [explore](explore.md) opened the ticket, the last of its tickets to end brings explore
back to the issue that it blocks, to sum them up. That happens once: running it again later does not.
It does not wait for the steps of a person.

A person follows the steps, if there are any, and writes on the issue what came
out. Then they close it or take `ready-for-human` off, or add `factory:groundwork` again for
the factory to go on from there.

If the issue blocks another one, [Explore](explore.md), [Prototype](prototype.md),
[Implement](implement.md) and [Implement-spec](implement-spec.md) read the result, and what
people wrote below it, when they work on that other one. Closed or open, it makes no
difference to what they read.

## Runs at the same time

One run at a time for each issue. Adding the label again during a run queues another.

## When it fails

The issue gets `factory:blocked` and a comment that names the step that failed. If it had
`ready-for-human`, it keeps it. To retry, add `factory:groundwork` again. Comment on the
issue first to guide it. If the result was already published, the comment says that nothing
has to run again.

## Where it is defined

[Prompt](../../tasks/groundwork.md) and
[workflow](../../.github/workflows/legwork.yml), which [Research](research.md) shares.

## In detail

Every step of the workflow. It has four jobs: `start` marks the issue, `agent` does the
work, `finish` writes the result on the issue, and `come-back` brings
[explore back](explore.md#coming-back) if this was the last ticket to end.

![Every step of the groundwork task](groundwork-detailed.excalidraw.png)

- **Jobs**: the agent reads the web, where anybody writes, so it works in a job that can
  only read and never gets the app's key. The other two write, and run nothing of the
  repo's.
- **Agent**: the [harness](../../harness/) picks Claude Code or Copilot CLI from the
  repo's credential, and gives it the prompt. It leaves `answer.md`, `steps.md` and
  `report.md` in `/tmp/report/`, which are in the `report` artifact too.
- **Is something left for a person?** The agent says it with `steps.md`: an empty file means
  that nothing is. If the file is missing, the run fails, because nobody would know.
  [`report.py`](../../scripts/report.py) puts the steps in the comment after the mark
  `factory:for-a-person`, which the agent cannot write itself, and the workflow looks for
  that mark to add or take off `ready-for-human`.
- **The comment**: the same script takes the effect out of mentions, HTML tags and marks of
  the factory that the agent may bring from a page. Blocks of code stay as they are, so that
  people can copy the commands. If the report does not fit, it cuts it and says where the
  rest is.
- **Closing**: only if that mark is not there and
  [`exploration.py`](../../scripts/exploration.py) says that explore opened the issue. It
  looks at who the author is and at another mark that only the workflow writes, so no text
  can make a run close what a person wrote.
- **Files of the factory**: all of them come from the commit of the workflow that is
  running, the harness included.
- **Tokens**: the agent gets none for GitHub. The app's token comments and closes. The workflow's own
  moves the labels, because GitHub starts no run for what it does.
- **Time**: 10 minutes for `start`, 60 for `agent`, 45 of them for the agent itself at
  most, and 10 for each of the other two.
