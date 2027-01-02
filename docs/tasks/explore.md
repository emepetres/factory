# Explore

Finds out what each issue really needs before anyone builds it. It never starts a
build: a person does, after reading what it found. It may open tickets that other tasks
answer first, so that the person decides with facts. Most issues get none.

![Flow of the explore task](explore.excalidraw.png)

## Trigger

Someone adds `factory:explore` to an issue. The run takes every open issue that has
the label, up to 100, because duplicates only show when issues are read together.

## What it reads

- The issues of the batch, with the comments of people with write access and the
  findings of earlier explorations. Other comments are ignored.
- The [prototypes](prototype.md), the [research](research.md) and the
  [groundwork](groundwork.md) that block them.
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
| `needs-grilling` | Someone has to decide first | Settles the open questions, in a grilling session or however they prefer, and writes on the issue what they decided. Then adds `factory:implement`, or writes a spec and adds `factory:implement-spec` to it if it is too big for one run |
| `needs-info` | A fact is missing that is not in the repo | Answers in a comment, then adds `factory:explore` again |
| `ready-for-human` | It is clear, but an agent cannot do it, or an open pull request already solves it | Does it, or reviews that pull request |
| `ready-to-close` | It is done already, or its claims do not hold | Closes it if they agree |

With `needs-grilling`, the comment says which of the two explore expects. It is a forecast:
what people decide may change it. Nothing stops a person from asking for the build earlier.

It closes duplicates itself, with a link to the issue that stays open. To undo it,
reopen the issue: the factory will not close it as a duplicate again.

## What it triggers next

[Implement](implement.md) only runs when a person adds `factory:implement`, and
[Implement-spec](implement-spec.md) when a person adds `factory:implement-spec` to a spec.

[Research](research.md), [Groundwork](groundwork.md) and [Prototype](prototype.md) may run
without one. When an issue in `needs-grilling` hides a question that agents can clear first,
explore opens a ticket for it: another issue, which blocks this one, has the label of its
type and stands on its own. None is the normal result. The question has to be sharp, its
answer has to change what would be built, and it must not fit in explore's own run.

| Type | What is missing | Who closes the ticket |
|---|---|---|
| `research` | Something that is published | The run |
| `groundwork` | Something has to be done, to get a fact or unblock a decision | The run, or a person if something is left for them |
| `prototype` | People have to see it or try it | A person, once they have written there what they decided |

The comment on the explored issue links the tickets, and says which ones start on their own
and which wait for a person to add `factory:research`, `factory:groundwork` or
`factory:prototype`. When they have their results, people settle the questions that are
still open on the explored issue. The brakes:

- Three tickets for each issue each time that it is explored.
- One prototype for each issue, ever: exploring it again opens no other, and the issue of a
  prototype gets none.
- The same question is not opened twice for an issue.
- Six tickets start on their own in each run. The others wait.
- None starts on its own if the author of the explored issue has no write access, because
  nobody has approved that text.

## Runs at the same time

One explore run at a time in each repo. A label added meanwhile waits for the next
run. If someone closes an issue or asks for its build during the run, their choice
stays: the issue gets the findings, but no tickets and no outcome label, and is not closed
as a duplicate.

## When it fails

Issues left without a result get `factory:blocked` and a comment with a link to the
run. To retry, add `factory:explore` again. Comment on the issue first to guide it.

If the run had opened tickets for an issue and its findings did not get there, it unlinks and
closes them, so that the next one does not open them twice. If the findings did get there,
nothing has to be explored again: the comment says which tickets did not start.

## Where it is defined

[Prompt](../../tasks/explore.md), [workflow](../../.github/workflows/explore.yml) and the
[check of its plan](../../scripts/exploration.py).

## In detail

Every step of the workflow, by its id. It has three jobs: `start` takes the batch,
`explore` finds out what each issue needs, and `finish` writes it on the issues.

![From the label to the plan](explore-detailed-1.excalidraw.png)

![From the plan to the issues](explore-detailed-2.excalidraw.png)

- **Jobs**: nobody has approved these issues, so the agent works in a job that can only
  read and never gets the app's key. The other two write, and run nothing of the
  repo's.
- **Files**: each job starts by getting the factory's files (`factory`, not in the
  diagrams; in `finish`, after `token`). They and the harness come from the commit of the
  workflow that is running.
- **Agent**: the [harness](../../harness/) picks Claude Code or Copilot CLI from the
  repo's credential, and gives it the prompt and Matt Pocock's skills. It leaves
  `/tmp/plan.json`, with an outcome or a duplicate for each issue, and the screenshots
  in `/tmp/evidence/`.
- **Check of the plan**: it needs one entry for each issue of the batch. A duplicate
  has to point at an open issue; if that one is in the batch, it has to be older and
  not a duplicate itself. An issue that a person reopened cannot be a duplicate. With
  `needs-grilling`, it has to say whether a spec is expected (`spec`). Only there can an issue
  have tickets, three at most and one prototype among them, each with its type, title and
  body. If anything is wrong, nothing is published.
- **Tickets**: [`exploration.py`](../../scripts/exploration.py) decides which ones to open
  and which start on their own. `publish` opens them, adds the label of their type, and links
  them as blockers and not as sub-issues, which are the tickets of a spec. It adds the label
  that starts them only after the comment is on the explored issue.
- **How to tell a ticket that explore opened**: the app is its author, and its text starts
  with a mark, `factory:opened-by-explore`, with the explored issue, the run and whether it
  starts on its own. Neither is enough alone: the app opens the tickets of a spec too, and
  anybody can write the mark. `exploration.py opened` reads it.
- **Tokens**: the app's token comments, closes, opens the tickets and
  starts them. The workflow's own moves the labels,
  because GitHub starts no run for what it does.
- **Failures of `finish`**: if `token`, `factory` or `download` fails, nothing is published and it
  goes to `report` too. That one then comments with the workflow's own token if there
  is none from the app.
- **Time**: 10 minutes for `start`, 60 for `explore`, 45 of them for the agent at most,
  and 15 for `finish`.
