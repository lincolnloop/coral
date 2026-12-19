# Approvals: a person decides with a ticked box

Some changes are safe to make without asking: an easy upgrade, where a released version fixes an
alert without a major bump. Most aren't: a major upgrade can change behaviour, and a fix for an
error is only as good as its diagnosis. For those, a task proposes, a person decides, and a later
task acts. The decision is a ticked box in the issue that proposed it.

## The box

A task that proposes something writes one line for it in its issue:

```
- [ ] **Approve** the upgrade of `vite` from 5.4 to 6.3 <!-- coral:approve vite -->
- [ ] **Investigate** this error <!-- coral:investigate missing-guard/shop/cancel-unknown-order-500 -->
```

The marker names the finding by its stable id (`guides/github.md`). A person ticks the box on
GitHub. Ticked, the line reads `- [x]`.

## Keeping a person's ticks when a body is rewritten

A task that rewrites an issue body (the assessment, every day) must not lose a tick:

1. Read the current body, and note every ticked box's marker.
2. Write the new body. Where the same marker appears in it, write it ticked.
3. If a ticked finding is no longer in the new body (its alerts closed, the package moved on),
   say so in the comment on what changed, so the person knows their approval had nothing left to
   act on.

## Acting on a tick

A task that acts on approvals:

1. Lists the open issues its proposals come from, and collects the ticked boxes of its kind.
2. Leaves out every finding already in a coral pull request, open or merged
   (`<!-- coral:finding <id> -->` in its body). A closed, unmerged PR means a person turned it
   down: leave that finding out too, and mention it in the summary.
3. Takes the most important one left, as the task says, and checks it still holds before
   changing anything.
4. When it has made its pull request (or its investigation), comments on the issue with the box:
   `Started: <link>`. That comment is how a person sees a tick was picked up.

A box says what was approved, not who approved it. GitHub's issue history shows who ticked it,
and only people who can edit the issue can tick a box.
