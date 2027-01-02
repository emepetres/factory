# Factory

The software factory that works on my repos.

The terms of Matt Pocock's
[software-factory skill](https://github.com/mattpocock/skills/blob/main/skills/in-progress/software-factory/SKILL.md)
apply here, such as task, run, trigger and runner. Read it first: it wins over this
file, which only adds the terms it does not cover.

## Language

**Chain**:
A series of runs in which each one triggers the next.
_Avoid_: pipeline, flow

**Verdict**:
What a review run leaves written on the pull request: the result, what it fixed, and the decisions left for a person.
_Avoid_: report, approval (a verdict never approves)

**Resolve**:
The task that merges the base branch into a pull request that has conflicts with it, and solves them.
_Avoid_: rebase, auto-rebase (it rewrites no commits), update (it leaves alone those that are only behind)

**Research**:
The task that answers a question from primary sources, and leaves the answer and the report on the issue.
_Avoid_: investigation, spike, explore (that is another task: it finds out what an issue needs)

**Pass**:
Each time that explore goes over an issue, with the tickets that it opens then. Those tickets are questions that block the issue, and not its sub-issues, as the tickets of a spec are.
_Avoid_: round, iteration

**Return**:
A pass that explore starts on its own, when the tickets of an earlier one have finished, to sum them up.
_Avoid_: callback, second exploration

**Groundwork**:
The task that does work whose result is a fact or something unblocked, and not code to merge. What needs access, or changes something real, it leaves as exact steps for a person.
_Avoid_: chore, legwork (that is the workflow it shares with research), prototype (that is something to see or try)

**Harness**:
The coding agent program a run drives: Claude Code or Copilot CLI.
_Avoid_: engine, agent CLI

**Credential**:
What the harness signs in with. Each one belongs to a single harness, so giving a repo its credential also chooses its harness.
_Avoid_: token, API key, as names for all of them

**Caller**:
The one workflow a repo carries to reach the factory. It names no task.
_Avoid_: door, trigger

**Spec**:
An issue that describes a whole feature, too big for one run. Its tickets are its sub-issues, and each one says which others block it.
_Avoid_: epic, PRD, parent issue

**Integration branch**:
The one branch where the tickets of a spec come together before any of them reaches the default branch.
_Avoid_: feature branch, spec branch

**Wave**:
The tickets of a spec that nothing blocks at a given moment, built at the same time and integrated together before the next ones start.
_Avoid_: batch (the issues that one explore run takes), frontier, round
