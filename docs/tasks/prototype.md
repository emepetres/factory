# Prototype

Builds something rough that people can try, to settle a question before anyone builds the
real thing: how a screen should look, whether a flow feels right, whether a technology
works here. People react, and the same label changes it, as many times as they need.

![Flow of the prototype task](prototype.excalidraw.png)

## Trigger

`factory:prototype` is added to an issue, in one of two ways:

- **A person** adds it to any issue. [Explore](explore.md) does not have to run first.
- **Explore** opens a ticket for the prototype, with the question to answer, and adds it
  there. It blocks the explored issue, and stays open until a person closes it.

Adding it again changes the prototype that the issue already has. To start from scratch,
close its pull request first.

## What it reads

- The issue, with the comments of people with write access, the findings of the explore
  task and what earlier runs of this task said. Other comments are ignored.
- The [research](research.md) and the [groundwork](groundwork.md) that block it, if any.
- What people with write access said on the prototype's pull request.
- The code on the default branch, or on the prototype's branch if there is one.

## What it leaves

- A draft pull request labelled `prototype`, on a branch `agent/prototype-<issue>-<run>`.
  It is throwaway code without tests: nobody merges it, and its checks may fail.
  Later runs add commits to the same one.
- A comment on the issue: what the prototype says about the question, what to look at,
  with screenshots, how to run it and what to decide. Demos in a single HTML file are in
  the `evidence` artifact too.

The factory deploys nothing. If the repo deploys a preview of each pull request, this one
gets it like any other.

## What it triggers next

If [explore](explore.md) opened the ticket, the last of its tickets to end brings explore
back to the issue that it blocks, to sum them up. That happens once: changing the prototype later does not.
It does not wait for people to try it.

People try it, and then:

1. To change it, they say on the issue what they think and add `factory:prototype` again.
2. When it has answered the question, they write there what they decided. If the issue blocks
   another one, they close it and go back to that one.
3. On the issue to build, they settle the questions that are still open, in a grilling
   session or however they prefer, and write what they decided.
4. They add `factory:implement` to it, or write a spec and add `factory:implement-spec` to
   that if it is too big for one run. [Implement](implement.md) gets the conversation and the
   prototype's code, builds it properly and closes the prototype's pull request.
   [Implement-spec](implement-spec.md) does the same with the prototypes of the spec and of
   its tickets.

[Resolve](resolve.md) leaves the pull request alone, and [Explore](explore.md) does not
take it for a solution.

## Runs at the same time

One run at a time for each issue. Adding the label again during a run queues another. If
someone pushes to the prototype's branch during the run, theirs stays and the run fails.

## When it fails

The issue gets `factory:blocked` and a comment that names the step that failed. Any
commits are in the `commits` artifact of the run, and a prototype that already existed
stays as it was. To retry, add `factory:prototype` again. Comment on the issue first to
guide it.

## Where it is defined

[Prompt](../../tasks/prototype.md) and
[workflow](../../.github/workflows/prototype.yml).

## In detail

Every step of the workflow, by its id. They are a single job. Another one, `come-back`, brings
[explore back](explore.md#coming-back) if this was the last ticket to end.

![Every step of the prototype task](prototype-detailed.excalidraw.png)

- **Agent**: the [harness](../../harness/) picks Claude Code or Copilot CLI from the
  repo's credential, and gives it the prompt and Matt Pocock's skills. The `prototype`
  skill decides what to build. It leaves its commits, `/tmp/prototype.md` and, in
  `/tmp/evidence/`, the screenshots and demos.
- **Which prototype**: `branch` looks for an open pull request labelled `prototype`, opened
  by the factory from a branch with the number of the issue. The label `prototype` on the
  issue tells the other tasks that it has one.
- **Check of the result**: `result` wants the comment, a clean working tree, the earlier
  commits untouched and no changes in `.github/workflows/`. A first prototype also needs
  commits. The repo's check command does not run.
- **Push**: it only goes through if the branch is still where the run found it
  (`--force-with-lease`).
- **Tokens**: the agent gets none for GitHub. The app's token pushes, opens the pull
  request and comments. The workflow's own moves the labels of the issue, because GitHub
  starts no run for what it does.
- **Time**: 60 minutes for the job, 10 more for `come-back`, and 45 of them for the agent at most.
