# Factory

The software factory that works on my repos.

## Language

**Task**:
A kind of work the factory performs, defined once and run many times: implement, review, explore.
_Avoid_: flow, job, workflow (a workflow is the GitHub Actions file that wires a task up)

**Run**:
One execution of a task on one runner, from its trigger to its finish.
_Avoid_: session, execution

**Trigger**:
The event that starts a run: a label, a clock, or another run.

**Runner**:
The disposable machine a run executes on.
_Avoid_: server, sandbox, box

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
