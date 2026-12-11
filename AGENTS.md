# AGENTS.md

## Release contract

- Follow [the Release Contract](docs/RELEASE_CONTRACT.md) for all authorized releases and release pipeline changes. It supersedes legacy manual changelog/journal requirements; preserve mandatory packaging metadata and existing product-specific gates.

## Branch lifecycle and current development baseline

- Keep the full canonical `AGENTS.md` in `dev` only. In `main` (or `master` where applicable), retain the short release-branch entrypoint that directs agents to the latest `origin/dev:AGENTS.md`. During every authorized release merge, resolve changes or conflicts in `AGENTS.md` deliberately and verify that the release branch still contains only its entrypoint; never overwrite the canonical development guide with the entrypoint when synchronizing branches. This is a documentation rule, not authorization to promote changes or dispatch CI/deployment.

- Before starting each task or resuming interrupted work, fetch the remote refs and read the current agent instructions, relevant contracts, source and backlog from `origin/dev`. Treat it as the authoritative development baseline; do not rely on stale local refs or the release branch. If the remote baseline cannot be verified, report the limitation and do not assume it is current.
- For new implementation, testing, refactoring or documentation work, create a dedicated task branch from the verified latest `origin/dev`. Reuse an existing task branch only for its own unfinished work; reconcile concurrent changes without overwriting them. This workflow takes precedence over older direct-to-dev guidance. Merge into `dev` only within the authorized scope; promote `dev` to the release branch only with explicit owner approval.
- Never delete, force-push or rewrite `main`, `master`, `dev`, `staging`, `release/*`, the default branch or other permanent/protected branches. Never use blanket branch deletion or change repository protection settings as routine cleanup.
- After an authorized successful merge, fetch the actual remote state and verify that the task's complete intended changes are integrated, including squash/rebase merges. Confirm that the temporary branch belongs to the task, has no additional unmerged commits or local changes, is not used by another worktree/agent or dependent branch, and has no open PR. Only then delete its remote and local refs where available (without force); an already-deleted ref is acceptable. If safe deletion cannot be verified or completed, retain the branch and report why. Do not delete unrelated branches.
- Branch cleanup is part of task completion after integration, not permission to merge, push, publish or delete unmerged work. Preserve existing approval, testing, CI, security and release gates. Report remaining cleanup blockers concisely; do not create a cleanup journal.

This is the sole agent instruction file. Do not create AGENT.md, another agent/contributor handbook, duplicate instructions, session journals or dated handoffs. Keep enduring instructions and links only. Technical contracts, durable decisions, open risks and minimal acceptance evidence belong in the relevant documentation owner.

## Read first

- [Overview and roadmap](docs/overview.md).
- [Architecture, routes and product contracts](docs/architecture.md).
- [Setup and logical configuration](docs/setup.md).
- [Testing and CI](docs/testing.md), the actual workflow and [runner-isolation risk](docs/PUBLIC_ACTIONS_RUNNER_ISOLATION_2026-10-18.md).

Verify current source, exact toolchain and dependency graph rather than relying on dated records. Historical plans do not establish current acceptance or publication authority.

## Product and engineering invariants

Keep the project a QA/automation showcase with test-only Stripe checkout, session-backed cart/order state, explicit demo fallback, localization, CSP nonce enforcement, allowlisted status, rate/concurrency limits and deterministic tests. Do not treat demo payment state as real commerce or a durable multi-instance ledger. Changes to checkout, auth, persistence, public routes or security require the relevant architecture decision. Preserve stable UI selectors; use external-boundary fakes rather than live payments. Prefer existing JavaScript modules; do not introduce inline scripts outside the nonce contract. Keep configuration defaults safe and preserve license and upstream attribution.

## Tool-neutral engineering discipline

Communicate with the owner in Russian; code, comments, docs and commits are English.
Select Mode A for feature/refactor or Mode B for testing before work. Analyze actual source, tools,
contracts and relevant owners; record scope, staged plan, rationale, risks and
rollback before implementation. Resolve routine choices autonomously; stop only
for material architecture/API/persistent-format/security/compatibility or agreed
scope decisions, or indispensable missing input. Preserve behavior in refactors.
Update current status and necessary evidence in its owning contract after coherent milestones, not a diary of every step. Keep documentation and executable/configuration commits separate.

Use explicit dependencies, minimal globals, predictable side effects and clear
contracts. Diagnose observed defects before fixing their cause; remove temporary
traces and add regression protection. Never weaken assertions, hide defects behind
flags, swallow failures or mask them with arbitrary sleeps/retries. Do not mock
the domain/subject; fake external boundaries with deterministic clocks/RNG/storage/
network. Tests use Given/When/Then, AAA and order-independent exact outcomes.

Testing requires every scoped artifact/branch/invariant, Positive and applicable
N1–N12 cells, boundaries, interactions, per-file coverage and mutation review before
completion. Do not replace complete planning with arbitrary scenario/test quotas.
Prefer unit/domain, then integration/contracts and critical E2E. Run required stable
checks once at the final gate; known-flaky cases separately and bounded targeted
reruns for diagnosis. Respect actual CI/release gates; no zero-flakiness claim from
repetition alone. Manage only one owned terminal/session at a time, close owned
processes after evidence and never interfere with user/other-agent sessions.
Continue after tool/context interruption only when supported, from repository
evidence; never invent background work. Report changed owners, exact commands and
exit statuses, stable/flaky/skipped results, commits, remaining limits and rollback.
No IDE preset, model preference or forced delegation is required by this policy.

## Repository and release boundaries

Use dev for authorized repository changes and main only for separately approved releases. Refresh refs and check concurrent changes, use normal non-force atomic English commits (feat:, fix:, refactor:, test:, docs:) and keep source/configuration changes separate from documentation. Preserve third-party contributions. Routine solo work does not require feature/task branches or PRs. When a coordinated PR is authorized, describe the resulting change, motivation, security/performance implications and relevant validation; sanitize screenshots and artifacts.

Use the existing public-repository GitHub-hosted CI boundary, never the owner's private runners. Preserve the deterministic fast Unit/Integration/API-Smoke partition, explicitly selected UI lanes, tag-only report/deploy gates and normal GitHub Pages/Azure publication contract. Follow [Testing](docs/testing.md) for executable commands and conditions; do not invent new workflow dispatches or authorize external publication from a docs task. Documentation-only changes require scope/preservation/link/format review, not unrelated app or browser runs.

## Documentation and sensitive evidence

- Update one canonical owner in place. Never append task progress, historical checkpoints, release receipts, test counts, CI run IDs, commit histories, consumed approvals or infrastructure inventories here. No full repository dumps, rolling snapshots or raw command transcripts. Keep concise durable decisions, risks and minimum reproducible acceptance evidence.
- Keep provider metadata to necessary logical roles, required variable names and acceptance outcomes. Do not copy cloud account/project/resource/deployment identifiers, audience values, service identities, private topology, personal paths, credential values or custody details into docs, comments, commits or replies. Never store secret values in Git, including private Git. Preserve required executable configuration without duplication.
- Logs, Allure attachments and screenshots must be scoped, redacted and privacy-safe. Never include secret values, raw payment/customer data, private identifiers or unrelated environment details. Preserve test diagnostic utility without excessive logs or hiding failures. Ask for indispensable owner input in one concise Russian action describing the needed permission or logical setting, never requesting secrets in chat.

## Repository hygiene and publication rules

These rules bind agents, contributors and automated processes. Preserve existing
engineering, Mode A/Mode B, architecture, testing and release requirements.

- One subject has one canonical document. Update its current contract and status
  in place. Do not add session journals, intermediate reports, CI/run histories,
  command transcripts or duplicate handoffs. Create a document only for a distinct
  durable contract, decision or necessary instruction. Consolidate/remove obsolete
  material after preserving decisions, open risks, necessary reproduction evidence
  and live links/anchors; do not move unnecessary content into archive folders.
- Issues are a product backlog: one concrete defect or missing capability, impact,
  safe reproduction, expected/actual behavior, acceptance and current status.
  Closed Issues retain the problem, concise result and material verification limits.
  PRs describe the resulting change and relevant validation. Update only when the
  result changes; close completed/obsolete operational work without hiding defects.
- Never publish agent prompts/transcripts, owner operational requests, unnecessary
  internal architecture discussions, raw terminal/diagnostic logs, repeated CI
  histories, exhaustive commit/build lists or private maintenance/release procedures
  in Issues, PRs, comments or other public material.
- Review code/comments/config, documentation, Wiki, Issues, PRs, Discussions,
  commit messages, release notes, CI logs/artifacts, screenshots and attachments.
  Exclude personal machine/user names and paths, private addresses/device IDs,
  private or unrelated projects, runner/server/storage topology, cloud resource
  and account identifiers, credential names/custody details without a necessary
  public integration purpose, secret values, PII, sensitive diagnostics and
  instructions for exploiting unfixed vulnerabilities. Do not remove required
  runtime configuration as a documentation cleanup.
- Preserve public product URLs, supported platforms, necessary setup/development
  instructions, authorship, licensing, useful contributions and upstream attribution.
  Store necessary sensitive audit/operational evidence only in an approved private
  security record or restricted storage. Never store secret values in Git, even
  private Git. Keep only the smallest useful reproducibility evidence.
- Before every commit or external update, inspect actual text, staged diff and
  attachments for exposure, duplication, stale/unverified claims and unnecessary
  infrastructure references. Stop spreading an actual exposure and notify the
  owner without quoting secret values; identify required revocation/rotation.
- Cleanup authority covers only verified owner-authored unnecessary material.
  Preserve third-party reports, useful discussion and contributions; obtain separate
  permission before deleting/rewriting them. Preserve necessary conclusions in
  their canonical owner before removing comments, and retain referenced Issue IDs.
- Check historical edits, Git history, old CI logs/artifacts and release notes
  separately. Editing or closing current records does not erase old revisions,
  clones, caches or notifications. Record inaccessible/remaining surfaces. Never
  force-push, rewrite shared history or delete releases/tags without separate
  authorization. Verify authorship and exact scope before any authorized deletion.
- Hygiene never weakens implementation, tests/coverage, reproducibility, risk
  analysis, known limitations, artifact integrity or release gates. Source checks,
  compilation, tests, advisory results and actual runtime acceptance are separate
  evidence; never report an unexecuted gate as passed.
- Audit every applicable dependency stack, including runtime, development, tests,
  build, packaging, deployment, CI and retained legacy tools. Use current advisories;
  distinguish version matches from reachable product impact. Record dependency
  paths, severity, fixed versions, upgrade risks and regression requirements in the
  private security record. Apply scoped compatible fixes, update affected lockfiles
  and re-audit; do not use blind upgrades, unjustified overrides or hidden findings.
- Review architecture-relevant source risks and CI least privilege, Action pinning,
  untrusted execution, secrets and artifact integrity. Do not add periodic workflows,
  external services or automatic checks without authorization; never disable required
  protections for a green result. Prefer controlled local review at least monthly,
  before release, after material dependency/CI/architecture/security changes and on
  relevant advisories. Review cadence does not authorize scheduled automation.
- Keep dated scope, checked revisions, tools/versions, confirmed findings, fixes,
  residuals, verification limits and next actions in the existing approved private
  security record. Do not publish detailed audit findings or add a report per run.
  Completion requires the applicable stable gates and explicit current/historical
  coverage; disclose missing evidence and known flaky checks separately.
