
## The tickets

This spec has no tickets yet, so you also split it. Do it before you write the notes. The
`to-tickets` skill of the `mattpocock-skills` plugin says how. You cannot load it as a
skill: read its file, and follow it.

    cat "$RUNNER_TEMP"/harness.*/skills/skills/engineering/to-tickets/SKILL.md

Two of its steps change here:

- **Quiz the user**: nobody answers. Put its questions to your own breakdown, and accept
  what you would recommend.
- **Publish the tickets**: write them to /tmp/preparation/tickets.json, and the workflow
  creates the issues. A JSON array with the tickets in the order they would be built:

      [{"number": 1, "title": "...", "body": "...", "label": "ready-for-agent", "blockers": []},
       {"number": 2, "title": "...", "body": "...", "label": "ready-for-agent", "blockers": [1]}]

  - `number` only names the ticket inside this file, for `blockers`, which are the
    tickets that have to be finished before this one starts. The issue gets another number:
    in the texts, refer to other tickets by their title, never as `#1`.
  - `body` is Markdown with the sections "What to build" and "Acceptance criteria" of the
    skill's issue template. The workflow adds the parent and the blockers.
  - The titles and the bodies are published as they are: no @mentions.
  - `label` is `ready-for-agent`, or `ready-for-human` if a person has to do it: the
    factory never edits `.github/workflows/`, so whatever needs a change there goes in a
    ticket of its own for a person. So does what an agent cannot do for lack of access.
    Say in its body why. Everything blocked by it waits for that person, so block only
    what really depends on it.

Tickets that nothing blocks are built at the same time and then merged: two that would
change the same lines are better one after the other, or as one. Use as few tickets as the
skill's rules allow. A small spec may be a single one.

At the end, run this and correct what it says. The workflow runs it again, and creates
nothing if anything is wrong.

    python3 /tmp/factory/scripts/preparation.py /tmp/preparation --split
