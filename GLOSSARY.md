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

**Harness**:
The coding agent program a run drives, such as Claude Code.
_Avoid_: engine, agent CLI

**Caller**:
The one workflow a repo carries to reach the factory. It names no task.
_Avoid_: door, trigger
