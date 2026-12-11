# Contributor and agent entrypoint

## Branch lifecycle and current development baseline

- Before starting each task or resuming interrupted work, fetch the remote refs and read the current agent instructions, relevant contracts, source and backlog from `origin/dev`. Treat it as the authoritative development baseline; do not rely on stale local refs or the release branch. If the remote baseline cannot be verified, report the limitation and do not assume it is current.
- For new implementation, testing, refactoring or documentation work, create a dedicated task branch from the verified latest `origin/dev`. Reuse an existing task branch only for its own unfinished work; reconcile concurrent changes without overwriting them. This workflow takes precedence over older direct-to-dev guidance. Merge into `dev` only within the authorized scope; promote `dev` to the release branch only with explicit owner approval.
- Never delete, force-push or rewrite `main`, `master`, `dev`, `staging`, `release/*`, the default branch or other permanent/protected branches. Never use blanket branch deletion or change repository protection settings as routine cleanup.
- After an authorized successful merge, fetch the actual remote state and verify that the task's complete intended changes are integrated, including squash/rebase merges. Confirm that the temporary branch belongs to the task, has no additional unmerged commits or local changes, is not used by another worktree/agent or dependent branch, and has no open PR. Only then delete its remote and local refs where available (without force); an already-deleted ref is acceptable. If safe deletion cannot be verified or completed, retain the branch and report why. Do not delete unrelated branches.
- Branch cleanup is part of task completion after integration, not permission to merge, push, publish or delete unmerged work. Preserve existing approval, testing, CI, security and release gates. Report remaining cleanup blockers concisely; do not create a cleanup journal.

Read [the agent guide](docs/SOCKS_AGENT_GUIDE.md) before work. Its engineering
requirements and [publication rules](docs/SOCKS_AGENT_GUIDE.md#repository-hygiene-and-publication-rules)
apply to all contributors, agents and automated processes.
