# Pull requests

A pull request is the hand-off: everything a reviewer needs is in it, and nothing else is. A
reviewer should be able to merge, or decide not to, from the PR alone.

## Before opening one

- **One open coral PR per task and project**, unless the task says otherwise. List the open ones
  first (`guides/github.md`). Never add commits to an open PR, even coral's own: a reviewer
  part-way through it won't notice them.
- **Someone may already be doing it by hand.** Look at the open PRs people made: if one already
  makes the same change, leave it out, and say so in the PR and the summary.
- **The branch** is `coral/<task>-<YYYY-MM-DD>`, from `origin/<main>`, one commit per change a
  reviewer might want to revert alone. Commit with the project's hooks; never skip them.

## Opening it

Push the branch, and open the PR with the `coral` label, from a body written to the run
directory first:

```sh
git -C <clone> push -u origin <branch>
gh pr create -R <repo> --head <branch> --base <main> --label coral --title '<title>' --body-file <run dir>/pr-body.md
```

Add `--draft` when a check that matters ran nowhere: a draft says it isn't ready to merge.

## The body

In this order, each section short, and left out when it has nothing to say:

1. **What and why**, in two or three sentences, with a link to the issue it comes from (`Refs
   #12`, never `Closes`: that issue holds other findings).
2. **Effect**: what stops happening once it's merged, with the figures (alerts closed, by
   severity; errors that stop).
3. **Changes**: the table or list the task describes, derived by a script, not written by hand.
4. **Verified**: each check, and where it ran:

   | Check | Result |
   |---|---|
   | `make test` | passed here |
   | `npm run build` (frontend) | passed here |
   | integration tests | CI (`.circleci/config.yml`) |
   | browser tests | not run: needs a display |

5. **Not in this PR**: what was left out, and why (blocked, already in another PR, needs approval).
6. **Revert**: how to undo it (each commit alone, or the whole range).
7. The markers (`<!-- coral:task … -->`, one `<!-- coral:finding … -->` per finding), and the
   line saying coral wrote it (`guides/github.md`).

## After opening it

- Check the clone out to the main branch again, and delete the local branch.
- Put the PR's link in the summary's `links`.
- Never merge it, approve it, or enable auto-merge. That is a person's.
