# Public GitHub Actions runner safety

Source reviewed on 2026-10-24. Historical source evidence is distinct from
current hosted assignment and successful live validation.

<a id="confirmed-issue-and-risk"></a>

## Historical Confirmed Issue And Risk

An older workflow could select private self-hosted execution for public code.
The source correction selects hosted execution directly. No actual untrusted
execution or compromise was established by that source review.

## Planned correction

The implemented source requires GitHub-hosted validation for this public
repository, including direct PR execution and compatible external dispatch.
The existing routing contracts guard against self-hosted selection. Preserve
existing test, report and release semantics when changing workflow admission.

## Rollback

Use scoped ordinary reverts while preserving the public-code trust boundary.
Do not restore unsafe self-hosted selection or change grants, tags or provider
settings as a documentation rollback.

## Local Source Verification Boundary — 2026-10-24

The workflow and `ci/test_runner_routing.py` own the executable routing contract.
Local source checks do not prove actual runner assignment, successful external
dispatch, current green CI or production acceptance. Those remain separate
observations; older branch-divergence counts and command logs are not current
state and must not be copied into this record.
