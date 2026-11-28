# Testing

This repo uses a layered NUnit test suite (Unit / Integration / API / UI) with Allure reporting and coverage collection in CI.

Documentation/source review: 2026-10-24. Commands and CI lanes below follow the
tracked TestSettings and workflow; this review does not prove a live UI run,
report publication, runner assignment or deployment. [Setup](setup.md) owns
server/configuration details and current-session PowerShell variables.


## Test Project Structure

All tests live in `SocksShoppingStore.Tests`:

- `Unit/` — controller/service/model unit tests.
- `Integration/` — integration tests, typically via `WebApplicationFactory<Program>`.
- `API/` — API “smoke” tests for `/api/*` routes.
- `UI/` + `PageObjects/` — Selenium UI smoke tests.

## Test Settings

Tests read settings from (in order of precedence):

- Environment variables
- `SocksShoppingStore.Tests/appsettings.Test.json` (copied to the test output directory)

Supported keys:

- `BASE_URL` / `BaseUrl` — base URL for UI/API tests (e.g., `http://127.0.0.1:5123`)
- `RUN_UI_TESTS` / `RunUi` — enable UI tests (`1/true`)
- `IGNORE_CERT_ERRORS` / `IgnoreCertErrors` — allow insecure localhost only when explicitly enabled
- `USE_TEST_FACTORY` / `UseTestFactory` — run Integration/API against in-memory host via `WebApplicationFactory<Program>`

## Running Tests Locally

### Fast (no external server)

Run only Unit, Integration and API-Smoke through the in-memory host:

```bash
USE_TEST_FACTORY=1 RUN_UI_TESTS=0 dotnet test \
  SocksShoppingStore.Tests/SocksShoppingStore.Tests.csproj -c Release \
  --filter "TestCategory=Unit|TestCategory=Integration|TestCategory=API-Smoke"
```

PowerShell uses current-process variables, not `setx`:

```powershell
$env:USE_TEST_FACTORY = '1'
$env:RUN_UI_TESTS = '0'
dotnet test SocksShoppingStore.Tests/SocksShoppingStore.Tests.csproj -c Release --filter "TestCategory=Unit|TestCategory=Integration|TestCategory=API-Smoke"
```

### UI Smoke (requires a running server)

First start the application as described in Setup. In the test session select
its actual `BASE_URL`, set `RUN_UI_TESTS=1`, `USE_TEST_FACTORY=0` and, for trusted
HTTPS or ordinary HTTP, `IGNORE_CERT_ERRORS=0`:

```bash
BASE_URL=http://127.0.0.1:5123 RUN_UI_TESTS=1 USE_TEST_FACTORY=0 \
  IGNORE_CERT_ERRORS=0 dotnet test \
  SocksShoppingStore.Tests/SocksShoppingStore.Tests.csproj -c Release \
  --filter "TestCategory=UI-Smoke"
```

For HTTPS use the server's printed URL after trusting the development certificate.
For HTTP keep `HttpsRedirect__Enabled=false` on the server. See Setup for the
complete PowerShell test session and relaxed CI-style HTTP server configuration.
UI tests are explicit browser/server work, separate from the ordinary fast gate.
The declared `UI-Regression` category can be selected for an intentional local
regression run; it is not part of the branch/PR fast filter.

## Categories and Conventions

Categories used across the suite:

- `Unit`
- `Integration`
- `API-Smoke`
- `UI-Smoke`
- `UI-Regression` (explicit local regression selection)

Tests also carry cross-cutting Positive, Negative, Boundary and Security labels.
Directory placement alone does not choose a runtime category.

Allure conventions:

- Test classes declare suite labels (e.g., `[AllureSuite("Unit")]`, `[AllureSuite("UI")]`).
- Each test includes an English `[AllureDescription(...)]` describing What/Steps/Expected.
- UI failures attach a screenshot (see `SocksShoppingStore.Tests/BaseTest.cs`).

## CI Workflow

Source authority: `.github/workflows/test-and-report.yml`; the public-runner
selection contract is `ci/test_runner_routing.py`. All three jobs declare
`ubuntu-latest`; dispatch accepts only `runner=hosted`. No workflow edit or live
run is part of documentation cleanup.

<a id="dev-branch"></a>

### Branch And Pull Request Checks

The `quick` job runs for pull requests targeting main and for routed/manual
branch `workflow_dispatch`. external CI scheduler owns automatic branch scheduling; the
workflow has no direct push trigger. It runs the fast Unit + Integration +
API-Smoke filter with `USE_TEST_FACTORY=1` and `RUN_UI_TESTS=0`, plus the Python
runner contracts. Ordinary branch/PR jobs do not collect or publish reports,
start UI smoke or deploy. A newer run for the same branch/PR cancels the old one.

<a id="main-branch-and-pull-requests"></a>

### Tagged Release Regression And Publication

The `main-tests` job is selected only by tag `workflow_dispatch`, then checks
that `vX.Y.Z` is an annotated tag on current origin/main HEAD. Tagged runs are
not auto-cancelled. This job:

- starts the app over HTTP on `http://127.0.0.1:5123` with
  `FreeTier__Enabled=false`, both rate limits set to 1000 and
  `HttpsRedirect__Enabled=false`;
- runs non-UI tests through the factory with `coverlet.runsettings`;
- runs `UI-Smoke` separately against the server without test-process coverage;
- aggregates Allure results, generates Allure and ReportGenerator HTML, and
  publishes the report site to the `gh-pages` branch;
- publishes/deploys the application through the existing Azure step;
- includes the separate running-server `coverlet.console` UI instrumentation
  step and result collection. Its existence is not a fresh coverage measurement.

Exact commands, permissions, secrets and ordering remain in the unchanged
workflow. A documentation change does not establish that any job succeeded.

### Manual UI run

Explicit `workflow_dispatch` with `run_ui=true` selects the separate hosted
`manual-ui` job, including on a branch. It starts the app and runs UI-Smoke; it
does not publish reports or deploy to Azure. It may run alongside the selected
branch/release job; normal fast verification does not need this input.

The [isolation record](PUBLIC_ACTIONS_RUNNER_ISOLATION_2026-10-18.md) retains the
historical risk and the distinction between current source and live runner proof.

## Coverage Collection

Coverage runsettings files live at repo root:

- `coverlet.runsettings`
- `coverlet.integration.runsettings`
- `coverlet.api.runsettings`

Coverage/report generation belongs to the tagged release lane, not ordinary
branch or PR checks. The additional `coverlet.console` step instruments the
running application for UI coverage; do not confuse it with covering the Selenium
test process. Local scoped collection remains available:

```bash
# Unit/Integration report with the existing settings
USE_TEST_FACTORY=1 RUN_UI_TESTS=0 dotnet test \
  SocksShoppingStore.Tests/SocksShoppingStore.Tests.csproj -c Release \
  --filter "TestCategory=Unit|TestCategory=Integration" --settings coverlet.runsettings

# API-only report
USE_TEST_FACTORY=1 RUN_UI_TESTS=0 dotnet test \
  SocksShoppingStore.Tests/SocksShoppingStore.Tests.csproj -c Release \
  --filter "TestCategory=API-Smoke" --settings coverlet.api.runsettings
```

Generated TestResults, coverage and Allure outputs remain local/CI artifacts
under the existing scoped ignores; preserve useful source/run/result summaries
rather than committing raw generated output. No blanket XML/text ignore is needed.

## UI Stability Notes

- UI tests assume the cookie consent banner may appear and will click `#cookie-accept` if present.
- Header readiness is detected via `a[aria-label='Cart']`.
- Prefer stable, semantic selectors when changing UI; avoid brittle DOM-dependent selectors.

## Repository Hygiene — 2026-10-24

Generated diagnostic snapshots were removed without changing the live Razor
imports, runtime, tests or license inputs. Earlier content remains in Git
history; current-tree cleanup is not a historical privacy purge. Follow the
repository publication rules in the agent guide.

<a id="analysis-and-diagnostic-provenance"></a>
<a id="milestones-and-preservation-map"></a>
<a id="cleanup-validation-evidence"></a>

## Demo checkout and dependency provenance — 2026-10-25

Source `b97fc95d004f9bbeb6b1410c8e2c4c6773415247` adds12 deterministic Unit regressions:3 missing-key,6 non-test/case/prefix keys,1 allowed test-key/options delegation,1 external failure,1 options-change interleaving. The actual StripeCheckoutService is exercised; only SDK session creation/logging are external fakes, so a guard regression cannot send a real request. A validated key snapshot prevents logging/config mutation from substituting a live key. Existing missing/non-test rejection, demo fallback and process-local storage remain unchanged. F08 is a current demo limitation; no persistent-store/product choice is required unless scope becomes real commerce.

Public-only restore originally warned NU1603 for nonexistent Stripe.net42.30.0 and selected43.0.0. Commit `146ef5be9566c2116b839ec08c399429e0efa17a` pins that already-effective version exactly; every resolved package identity remains identical, and NU1603 is gone. This is not a move to another runtime graph.

Actual SDK8.0.426/.NET8: restore exit0; focused StripeCheckoutGuardTests exit0/12 passed; final USE_TEST_FACTORY=1 RUN_UI_TESTS=0 dotnet test SocksShoppingStore.Tests/SocksShoppingStore.Tests.csproj -c Release --no-restore -p:UseSharedCompilation=false --filter "TestCategory=Unit|TestCategory=Integration|TestCategory=API-Smoke" exit0/108 passed/0 failed/0 skipped. The inherited page-object nullable warnings and in-process HTTPS-port warnings remain visible; no warning suppression. Browser/UI, real Stripe/customer, external server, release and provider acceptance were not run. No separately configured flaky group was identified/run. Revert the two executable commits separately; no provider/data/database rollback.

Promo-clock gate diagnostic: the first compile found CS0182 because decimal literals are not valid CLR attribute arguments. Table values now use integer attribute constants converted by NUnit into the existing decimal expected-value parameters; assertions and money precision remain unchanged. Repeat the affected complete fast gate after this test-declaration correction.

Final .NET8 fast gate exits0:118 passed/0 skipped, including10 new clock cases. Exact tick-before/equal/after, offsets, inactive/no-expiry and forward/backward clock states preserve the existing rule. Initial attribute compile failure was corrected without assertion changes. Inherited nullable/page-object/HTTPS warnings remain. No real Stripe/browser/customer data.

## Build toolchain maintenance integration

The owner approved a scoped integration of the already validated maintenance into the current release branch through a reviewable PR. This authorization supersedes ordinary temporary-branch restrictions for this integration only. Build/CI tool versions change; application behavior, public contracts, data, credentials and immutable release identities remain unchanged. Upstream Actions keep their supported internal runtime; project Node tooling uses the exact maintained LTS pin.

Plan:

- [x] Inspect current release source, owning instructions, prior maintenance evidence and deployment triggers. Start from the current release head to preserve its unique commits.
- [x] Record this plan before executable edits, with documentation and executable changes committed separately.
- [x] Apply only the reviewed Actions, Node and required compatibility/security corrections; adapt references to existing release workflows. Exclude unrelated accumulated development work.
- [x] Review complete diff and source invariants, run applicable final stable checks once, and reuse previous suite evidence only with exact source/lock equivalence. Keep native/store and release-only acceptance separate.
- [ ] Create the scoped PR; integrate only after its exact-head required checks and existing production-admission conditions pass. Preserve concurrent release changes and never bypass branch protection.

Rollback uses an ordinary revert of the scoped maintenance commits; no tag movement, resource recreation or provider/data rollback is part of this task. Existing automatic Git deployment ownership and triggers are preserved. A source/PR pass alone does not establish effective production Node or native/store acceptance.

Validation result: PASS. Source review preserves workflow events, permission/runner/release conditions and existing release-side commits. Executable source/lock bytes match the previously validated development maintenance, excluding explicitly reviewed documentation, workflow and non-executable housekeeping differences; its complete consumer-suite evidence remains applicable. New source contracts and diff checks were executed on this release-based branch. Remote PR/release results are tracked separately and are not implied by local checks.

- `python3 ci/test_runner_routing.py` — exit0 (STABLE_SOURCE).
- `git diff --check 7521257a675d2e4794730ad3fdf510219a8ce396` — exit0 (STABLE_SOURCE).
