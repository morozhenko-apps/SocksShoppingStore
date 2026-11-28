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
branch `workflow_dispatch`. The external dispatcher owns automatic branch scheduling; the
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

Generated diagnostic snapshots were removed from tracking without changing the
live Razor imports, runtime, tests, workflow or license inputs. Earlier content
remains in Git history; current-tree cleanup is not a historical privacy purge.
Follow the repository publication rules in [the agent guide](SOCKS_AGENT_GUIDE.md#repository-hygiene-and-publication-rules).

<a id="analysis-and-diagnostic-provenance"></a>
<a id="milestones-and-preservation-map"></a>
<a id="cleanup-validation-evidence"></a>

## Demo checkout and dependency provenance — 2026-10-25

Unit regressions exercise the actual checkout service with only external SDK
and logging boundaries substituted. Missing or non-test keys must not dispatch
a checkout; the validated key snapshot must remain stable through dispatch.
Demo fallback and process-local storage are intentional limitations, not real
commerce acceptance. Dependency identities belong in the project manifests;
public-only restore must not silently select an unintended version.

Promo-clock regressions cover exact tick boundaries, offsets, inactive and
non-expiring states, and forward/backward clock changes. Assertions preserve
the existing monetary precision and expiration rule.

## CI toolchain maintenance

The workflow and source-routing contracts own Action pins, permissions, triggers,
runner selection and publication gates. Keep those contracts synchronized when
updating tooling; do not duplicate a version inventory or per-run ledger here.
The local source-routing check is `python3 ci/test_runner_routing.py`.
Revert scoped executable and documentation changes separately when needed.

### Local execution outcome

Historical local checks established source-routing and documentation preservation
for their reviewed revisions. They do not establish current hosted assignment,
full .NET/UI coverage, deployment or release acceptance. Run the applicable gates
above for future changes and report their actual scope.
