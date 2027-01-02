# Explore

Finds out what each issue really needs before anyone builds it. It never starts a
build: a person does, after reading what it found. It may open tickets that other tasks
answer first, so that the person decides with facts, and then it comes back to sum them up.
Most issues get none.

![Flow of the explore task](explore.excalidraw.png)

## Trigger

`factory:explore` is added to an issue, in one of two ways:

- **A person** adds it. They can do it again at any time, for example to get a new summary
  once they have done their part.
- **The factory** adds it when the tickets that explore opened for the issue have finished:
  see [Coming back](#coming-back).

The run takes every open issue that has
the label, up to 100, because duplicates only show when issues are read together.

## What it reads

- The issues of the batch, with the comments of people with write access and the
  findings of earlier explorations. Other comments are ignored.
- The [prototypes](prototype.md), the [research](research.md) and the
  [groundwork](groundwork.md) that block them, each with its status: one whose last run
  failed says so.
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

When the issue has tickets, the comment also sums them up: what each one found, with a link
to it, what a person has to try or do, and what failed. It stands on its own, so nobody has
to read the earlier ones.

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
`factory:prototype`. If any starts on its own, it also says that explore will come back, and
that it is better to wait before deciding. The brakes:

- Three tickets for each issue each time that it is explored.
- Two passes in a row may open tickets: the one that a person starts and the first return.
  The second return only sums up, and names what it would have opened. When a person adds
  `factory:explore`, the count starts again.
- One prototype for each issue, ever: exploring it again opens no other, and the issue of a
  prototype gets none.
- The same question is not opened twice for an issue.
- Six tickets start on their own in each run. The others wait.
- None starts on its own if the author of the explored issue has no write access, because
  nobody has approved that text.

## Coming back

When no agent is left working on the tickets of a pass, the last run to end adds
`factory:explore` to the explored issue, and explore leaves a new comment there. Any outcome
is possible, `ready-for-agent` too.

- **It waits** for the tickets that are about to start on their own or running, also when a
  person started them. It does not wait for those that need a person: to start them, to
  follow the steps of a groundwork, or to try a prototype.
- **A ticket that failed or was cancelled** counts as finished.
- **It happens once for each pass.** Running a ticket again, changing a prototype or closing
  a ticket later does not bring it back. If a person adds `factory:explore` when the tickets
  have finished, that run is the return. If they add it while some are still running, explore
  comes back once more when those finish.
- **It does not happen** if somebody closed the issue or asked for its build meanwhile.
- **If no ticket ever started**, there is nothing to sum up, and it waits until a person
  starts one.
- **A run that never started, or died without saying so**, counts as failed after six hours.
  Nobody is left to notice it then, so the nightly run does: it marks the ticket with
  `factory:blocked`, and explore comes back. **Run workflow** does the same.

## Runs at the same time

One explore run at a time in each repo. A label added meanwhile waits for the next
run. If someone closes an issue or asks for its build during the run, their choice
stays: the issue gets the findings, but no tickets and no outcome label, and is not closed
as a duplicate.

If the tickets of an issue finish while explore works on others, the label waits for the next
run, which takes it once.

## When it fails

Issues left without a result get `factory:blocked` and a comment with a link to the
run. To retry, add `factory:explore` again. Comment on the issue first to guide it.

If the run had opened tickets for an issue and its findings did not get there, it unlinks and
closes them, so that the next one does not open them twice. If the findings did get there,
nothing has to be explored again: the comment says which tickets did not start, and explore
comes back when the others have finished.

A return that fails is not tried again on its own: a person adds the label, as with any other.

## Where it is defined

[Prompt](../../tasks/explore.md), [workflow](../../.github/workflows/explore.yml) and its
[decisions](../../scripts/exploration.py): if the plan is good, which tickets to open and when
to come back. [`come-back.yml`](../../.github/workflows/come-back.yml) is the job that brings
it back.

## In detail

Every step of the workflow, by its id. It has four jobs: `start` takes the batch,
`explore` finds out what each issue needs, `finish` writes it on the issues, and `come-back`
looks if their tickets have finished already.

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
- **Who asked**: `start` reads in the events of each issue who added `factory:explore`, and
  counts how many times in a row it was the app. Nobody can write that in a text. The agent
  is told if it came back and if it may open no more tickets, and `exploration.py` opens none
  whatever it asks for.
- **When to come back**: `come-back` is the last job of every run of explore, research,
  groundwork and prototype, also after a failure or a cancellation. Each run first marks its own
  end, by taking `factory:in-progress` off, and then
  [`come-back.sh`](../../scripts/come-back.sh) looks at the others. So of two that end
  together, the last one to mark it sees them both finished. Both may ask, and the label is
  only one.
- **Which pass has had its return**: one whose tickets were all quiet, and at least one had
  run, at some moment when explore took the label off the issue. It comes from the events of
  the issues, so nothing has to be written down.
- **Tokens**: the app's token comments, closes, opens the tickets,
  starts them and brings explore back. The workflow's own moves the other labels,
  because GitHub starts no run for what it does.
- **Failures of `finish`**: if `token`, `factory` or `download` fails, nothing is published and it
  goes to `report` too. That one then comments with the workflow's own token if there
  is none from the app.
- **Time**: 10 minutes for `start`, 60 for `explore`, 45 of them for the agent at most,
  15 for `finish` and 10 for `come-back`.
