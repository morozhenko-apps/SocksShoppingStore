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

Mode A. Native PRs into both permanent branches verify the exact prospective integration identity on GitHub-hosted Linux. The external RunnerRouter remains the sole automatic branch-push dispatcher; missing or ambiguous reuse evidence retains normal dispatch. Manual branch checks and annotated-tag verification remain independent. Only superseded PR runs cancel automatically. No release or provider mutation is authorized by this source migration.

<a id="dev-branch"></a>

### Branch And Pull Request Checks

The existing fast Unit/Integration/API-Smoke partition runs once through the in-memory factory, after CI contract checks and NuGet high/critical vulnerability admission. No local push trigger competes with the external dispatcher. Explicit manual UI remains hosted and branch-only.

<a id="main-branch-and-pull-requests"></a>

### Tagged Release Regression And Publication

The existing tag dispatch validates an annotated semantic-version tag against current main HEAD. The release quality job has read-only repository permissions. Run non-UI coverage once, then run UI-Smoke once against the instrumented server on the existing local HTTP port; require graceful server shutdown and real coverage output. Generate the Allure and coverage reports only after successful checks. Publish the .NET app locally, verify empty secret configuration, exclude debugging files and freeze exact app/report ZIPs and a minimal checksum/source manifest. Only the exact three candidate files travel in one run-owned one-day artifact. Raw test results, screenshots and attachments are not uploaded from this public repository; public report generation uses passed synthetic test results without raw attachments, parameters or exception details.

The aggregate gate independently verifies the two immutable candidate digests. The separate hosted Pages and Azure jobs depend on the successful gate and download by exact artifact ID. Pages reconciles and verifies committed destination file bytes; Azure uses the existing publish-profile action and requires its acceptance output, without inventing independent provider readback. The Azure automatic repeat admission is deliberately conservative: a prior ambiguous delivery attempt or repeated run blocks until the destination can be reconciled. This is a safe limitation, not a fully implemented provider retry protocol. After both deliveries report success, a separate job deletes the exact run-owned transport artifact and verifies absence. Failed/ambiguous delivery retains it for retry or one-day expiry. The actual tagged pipeline, UI instrumentation, report sanitization, provider acceptance, retry/reconciliation and cleanup require separate authorized validation; PR CI does not prove them. No additional provider credential or deployment route is introduced. Roll back with scoped executable/docs reverts.

### Manual UI run

Explicit branch workflow_dispatch with run_ui=true selects the hosted UI smoke job without deployment. The existing manually requested UI Allure artifact is a non-release diagnostic output and retains its previous policy. The ordinary quick partition is independent.

The [isolation record](PUBLIC_ACTIONS_RUNNER_ISOLATION_2026-10-18.md) retains the historical risk and distinguishes current source from live runner proof.

## Coverage Collection

Coverage runsettings files live at repo root:

- `coverlet.runsettings`
- `coverlet.integration.runsettings`
- `coverlet.api.runsettings`

Coverage/report generation belongs to the tagged release lane, not ordinary
branch or PR checks. The tagged `coverlet.console` step instruments the
running application for the single UI-Smoke pass; do not confuse it with covering the Selenium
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
Follow the repository publication rules in [the agent guide](../AGENTS.md#repository-hygiene-and-publication-rules).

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
