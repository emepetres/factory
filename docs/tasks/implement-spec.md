# Implement-spec

Builds a whole spec, wave by wave, and leaves one reviewed pull request with all its
tickets.

![Flow of the implement-spec task](implement-spec.excalidraw.png)

## Trigger

Someone adds `factory:implement-spec` to a spec. Its tickets are its sub-issues, in the
same repo, and GitHub's relationships say which ones block each other. If it has none, the
task writes them and carries on without asking.

Each run does one wave, and starts the next by adding the label again.

## What it reads

- The spec and its tickets, with the comments of people with write access and the findings
  of the explore task. Other comments are ignored.
- The notes: a comment that the first run leaves on the spec, with what every implementer
  has to know about the code.
- The [prototypes](prototype.md) of the spec and of its tickets, if they had any: what
  people said about them, and their code, to build again what they decided.
- The [research](research.md) and the [groundwork](groundwork.md) that block the spec or
  its tickets, if any.
- The integration branch, `agent/spec-<number>`, or the default one while there is none.
- The checks of the repo's CI that failed on the pull request after the previous wave.

## What it leaves

- The integration branch. What it pushes there passes the repo's check command, and
  existing commits are never rewritten.
- A draft pull request, from the first wave that integrates something. It closes the spec
  and is assigned to the last person who added the label. Each wave rewrites the factory's
  part of its text, and **what people write inside that part is lost**: write above or
  below it.
- A comment on each ticket with what was built and decided. If it is built again, it gets
  another, and the pull request shows the newest. The ticket is closed when it is
  integrated, **before its code is on the default branch**. The spec stays open until the
  pull request is merged: [the reasons](../adr/0003-a-spec-is-built-in-waves.md).
- The pull requests of the prototypes closed: those of a ticket with it, and those of the
  spec at the end.

| Label | On the spec | On a ticket | On the pull request |
|---|---|---|---|
| `factory:implement-spec` | Build what is left | Do not add it: the ticket would be taken for a spec | Does nothing |
| `factory:in-progress` | It is being built | Not used | The same, so [Resolve](resolve.md) leaves it alone |
| `factory:blocked` | It stopped, and a person has to act | It failed, or twice did not fit with the others. No wave builds it until a person resumes the spec | The spec stopped. Resolve leaves it alone too |
| `ready-for-human`, `needs-grilling` or `needs-info` | Taken off at the start | It is for a person: no agent builds it | Not used |
| `prototype` | It has a prototype | It is a question for a person. Close it once it has an answer, or take the label off to have it built | Not used |
| `factory:review` | Not used | Not used | Every ticket is closed: the review starts |

## Steering, stopping and resuming

- **Steer**: edit the spec, a ticket or the notes, or comment on the spec or a ticket. It
  counts for every ticket whose build has not started. To add work, add a ticket: what is
  integrated is not built again. Comments on the pull request are only for the review.
- **Do a ticket yourself**: on the integration branch. Then close it: a closed ticket is
  done, whoever closed it.
- **Stop**: cancel the run. The spec gets `factory:blocked`, and no wave starts. Cancelling
  a run that is still waiting for another **leaves `factory:implement-spec` on the spec**:
  take it off, because adding a label that is already there starts nothing.
- **Resume**: add `factory:implement-spec` again. What is integrated stays. The rest, also
  what failed, is built from scratch.
- **Start from scratch**: with nothing running, delete the integration branch, close the
  pull request and reopen the tickets. To have the notes written again, delete them. Then
  add the label.

## What it triggers next

Itself, while there are open tickets. Then one last run brings the default branch in again
and starts the [Review](review.md) of the whole pull request.

## Runs at the same time

One run at a time for each spec, with up to three tickets at once. If someone pushes to the
integration branch during a run, their commits stay and the wave is merged again on top of
them. If it happens twice in a run, the run fails.

## When it fails

- **A ticket** gets `factory:blocked` and a comment that names the step. Its commits are in
  the `commits-<ticket>` artifact. Those that do not depend on it go on, so **a red run does
  not mean that the spec stopped**: look at the spec's label.
- **A ticket that does not fit with the others** is taken out, and the next wave builds it
  again. The second time, it gets `factory:blocked`. Resuming starts the count again.
- **The repo's CI**: an agent of the next wave tries once to fix what does not fail on the
  default branch too. The wave goes on either way, and the pull request says what happened.
  After the last ticket, CI is for whoever reads the pull request.
- **The spec** stops when no open ticket can be built, the default branch cannot be brought
  in or a step fails. It gets `factory:blocked` and a comment with what is needed. If the run
  ended between integrating some tickets and closing them, the comment names them: **close
  them before resuming**, or they are built twice.

The branches of tickets that were built and not integrated,
`agent/spec-<spec>-ticket-<ticket>-<run>-<attempt>`, **are kept for ever**, even if a later
build is integrated. No run uses them again: delete them when you no longer want them.

## Where it is defined

[Prompts](../../tasks/implement-spec/), [workflow](../../.github/workflows/implement-spec.yml)
and [the script that decides each wave](../../scripts/plan.py).

## In detail

Every step of the workflow, job by job.

![From the label to the plan](implement-spec-detailed-1.excalidraw.png)

![A wave is built](implement-spec-detailed-2.excalidraw.png)

![From the wave to the next run](implement-spec-detailed-3.excalidraw.png)

- **Agents**: the [harness](../../harness/) picks Claude Code or Copilot CLI from the
  repo's credential, and gives each one its prompt and Matt Pocock's skills. Scripts, and
  not agents, decide the order of the tickets and what is integrated.
- **Preparation**: it runs while the spec has no notes. The factory never edits
  `.github/workflows/`, so what needs it goes in a ticket for a person.
- **Workflows**: a ticket whose agent edits them fails. `push` checks it again on the whole
  result, and accepts only what Git gets from the integration and default branches.
- **Nothing to build**: the spec stops if it is closed, if it has notes but no tickets, or
  if its tickets are all closed and there is no integration branch.
- **Tokens**: the agents get none for GitHub, and `prepare` and `merge` never get the app's
  key. The app's token pushes, writes on GitHub and adds the labels that start a run. The
  workflow's own moves the others, because GitHub starts no run for what it does.
- **Closing**: a ticket's branch is deleted with it, unless someone moved it.
- **Time**: 60 minutes for each ticket, 45 of them for its agent at most, and 30 for the
  agent that prepares. `merge` has 180: 30 at most for each agent. After the first 120 of
  merging no agent works, and the tickets that are left are taken out.
