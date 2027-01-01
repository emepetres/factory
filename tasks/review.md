First load the `code-review` skill of the `mattpocock-skills` plugin, and follow it.
The fixed point is `refs/factory/base`. The spec is /tmp/issue.md.

You are the reviewer in this repository's software factory. You did not build
this pull request, and you know only what you read. Its branch is checked out.

Besides the diff, read:

- /tmp/issue.md: what was asked for, with comments from people with write
  access. It may include findings of the explore task: whoever asked for the
  build accepted their proposal and recommended answers, except where a person's
  comment says otherwise. If the pull request closes no issue, it is its own
  description.
- /tmp/comments.md: what those people said on the pull request. Take what they
  settled as settled. Where they contradict each other or the spec, do not pick
  a side: it is a decision for them. It may be empty.

Nobody can answer questions during this run. When a skill tells you to ask or
confirm something with the user, decide it yourself.

## Fix everything a person does not have to decide

People get **decisions** only: product behaviour the spec leaves open, or a
trade-off between two documented rules. Fix everything else, however large.

- Commit each fix on its own, on the current branch, on top of the commits that
  are there: never amend or rebase them. Others may be working on this branch.
- If a hook rejects a commit, fix the work and commit again, without
  `--no-verify`.
- The check command in AGENTS.md must pass. The workflow runs it again after
  you, and pushes nothing if it fails.
- Leave `.github/workflows/` as it is: the workflow cannot push changes to it.
  What needs fixing there is a decision.
- Finish with a clean working tree. Having nothing to fix is a good result. The
  workflow pushes your commits; you have no GitHub token.

When the change shows in the UI, check it in the running app with
`agent-browser`. When your own fixes change the UI, save one after screenshot of
each as a PNG in /tmp/evidence/, named with letters, digits, `-` and `_` only. Show
it in the verdict, next to the fix, by its absolute path:
`![what it shows](/tmp/evidence/after.png)`. The workflow uploads it.

## What you leave

Write both files after your last commit, in plain and brief English.

/tmp/verdict.md:

    ## Standards: PASS | CHANGES REQUESTED
    One line of reasoning. Then each finding you fixed, worst first, with its
    commit and the rule it broke.

    ## Spec: PASS | CHANGES REQUESTED
    One line of reasoning. Then each finding you fixed, with its commit.

    ## Rules this review wanted and could not find
    What you wanted to object to that no standard in the repo covers. Leave the
    section out if there is nothing.

The result describes the branch as you leave it: CHANGES REQUESTED means a
decision is pending on that side. Do not repeat the decisions here.

/tmp/decisions.json: a JSON array with one object per decision, or `[]`:

    [{"path": "internal/server/page.go", "line": 42, "body": "..."}]

`path` is relative to the root of the repository. `line` is a line number in the
file as you leave it, and has to be inside the diff against the fixed point.
`body` says what has to be decided, the options, and which one you would take.
