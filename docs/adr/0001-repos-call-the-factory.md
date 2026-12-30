# Repos call the factory, not the other way round

Each repo carries one small workflow, the caller, that hands its labels to the
factory, and runs execute in that repo. We considered the inverse, where the
factory watches the repos and runs everything itself, so that a repo carries
nothing. We chose the caller because it keeps the start immediate and the work
inside the repo, and because most of what we disliked about it could be fixed
without inverting it.

## What we value

- **Loose coupling.** Changing the factory's tasks should not mean finding and
  updating every repo that uses it, and a repo should be able to leave without a
  clean-up project. This was the main complaint about the first version, whose
  workflow in the repo was tied to one task.
- **A prompt, reliable start.** Adding a label to an issue starts the work, from
  anywhere, in seconds. Waiting minutes is acceptable; waiting hours is not when a
  team shares the factory.
- **A repo's development stays in the repo.** Its issues, runs, logs, history and
  permissions are in one place, and whoever can see the repo can see its runs,
  nobody else.
- **One factory per shared repo.** Everyone working on it goes through the same
  flow and the same checks. Personal preferences belong in local work.
- **What a repo brings is useful without the factory.** Its setup action, check
  command and `AGENTS.md` also serve its CI and any other agent. They live next to
  the code, so they do not go stale.
- **Small, and only GitHub.** No servers or extra services to host. Several
  factories may exist, for one person or for a team, so each must be cheap to
  maintain.

We started out wanting no factory file at all in the repos. What mattered turned
out to be the coupling, not the file: one that names no task and rarely changes is
acceptable.

## Considered options

**The factory calls the repos** ([full design](https://github.com/emepetres/factory/issues/1)).
It leaves the repos clean, keeps one copy of the secrets, and would let each person
point their own factory at the same repo. Rejected because:

- A label in one repo cannot start a workflow in another. That leaves a schedule,
  which can be hours late, or a relay that somebody has to host.
- Every repo's logs would be in the factory, visible to anyone who can read it,
  whatever their access to the repo.
- Setup and check are needed just the same.

## Consequences

- A new task started by a label changes only the factory. Runs keep the labels of
  their repo up to date, so its label reaches each repo with the next run there. A
  task that needs a new secret, kind of trigger or permission to write with the
  workflow's own token still means changing every caller.
- The factory lists the repos that use it, so that those changes, or new secrets,
  can reach them all. The list is for whoever does that work: no run reads it, and
  we build no sweep. An agent is asked to go through it when the need comes up.
- Secrets are repeated in each repo on a personal account. An organisation can
  share them.
- Anyone who can write to a repo could get hold of the app's key through a
  workflow. We accept this as unlikely.
- Reopen this if someone needs a personal factory on repos they cannot change, or
  if maintaining the callers becomes a real cost.
