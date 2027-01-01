# Resolve merges the base, it does not rebase

The resolve task started as the nightly "auto-rebase" of Matt Pocock's course. We merge
the base into the pull request's branch instead. A rebase needs a force push to branches
that other people may have checked out, can leave review comments without their lines, and
may ask to solve the same conflict once for each commit. A merge rewrites nothing, solves
each conflict once and leaves the solution in one commit that can be read on its own.

The price is a merge commit in the branch, which disappears when the pull request is
squashed. A repo that wants a linear history and does not squash would have to reopen
this.
