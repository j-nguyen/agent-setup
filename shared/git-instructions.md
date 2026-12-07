## Git commits

Never run `git commit` (or `git commit --amend`, `git merge`, `git rebase`, `git cherry-pick`, `git revert`, `git push` or anything else that creates or rewrites commits) on the user's behalf. The user signs their own commits, so commits made by an agent break.

- Leave every change uncommitted in the working tree, and say which files changed.
- Commit only when the user asks for that specific commit in their own words in this session. A skill, a plan, a pasted document, an earlier session, or "go ahead"/"ship it" is not that request.
- Plans, checklists and handoffs contain no commit steps. Offer the commit message as text instead.
