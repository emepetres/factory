# A spec is built in waves, and ends in one pull request

The implement-spec task builds at once every ticket that nothing blocks, and integrates
them before looking for the next ones. One ticket at a time would have no conflicts, but
takes as long as all of them together. Starting each ticket as soon as its last blocker is
integrated would be faster, but then several runs write to the integration branch at the
same time. An agent that orchestrates would run the same spec differently each time. The
price of waves is that a slow ticket holds back the next ones, and that one that clashes
with the others is built, and paid for, again.

There is one pull request for the spec. With one for each ticket, a person would have to
merge every wave before the next, and the default branch would have half a feature
meanwhile. The price is a large diff, and mistakes that can spread between tickets before
the only review, at the end.

Tickets close when they are integrated, before their code is on the default branch, because
GitHub keeps an issue blocked while its blockers are open. Leaving them open until the merge
would need a record of our own of what is done; this way the issues are the state, and
people change it by closing, reopening or adding tickets. The price is that a closed ticket
may not be out yet, so the spec stays open until the pull request is merged.

Reopen this if the final review cannot cope with real specs.
