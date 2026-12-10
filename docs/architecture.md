# Architecture

This is a classic ASP.NET Core MVC app structured by responsibility:

- Controllers (`SocksShoppingStore/Controllers`): HTTP endpoints and UI orchestration
- Middleware (`SocksShoppingStore/Middleware`): cross‑cutting pipeline concerns
- Services (`SocksShoppingStore/Services`) and options (`SocksShoppingStore/Options`): core app helpers and configuration options
- Data (`SocksShoppingStore/Data`): in‑memory product source
- Models (`SocksShoppingStore/Models`): domain and view models
- Views (`SocksShoppingStore/Views`): Razor UI; `wwwroot` for static assets

## Request Pipeline (Program.cs)

- HTTPS redirection and static files with cache headers (7 days)
- Request localization (EN/RU) via query string and cookie providers
- Free‑tier guard middleware to avoid accidental costs/deploy exposure
- Security headers middleware (CSP, frame, sniffing, referrer, permissions)
- Cookie policy (Lax SameSite, HttpOnly, Secure based on environment)
- Concurrency limiter middleware (in‑process cap, fast‑fail on saturation)
- Rate limiter (global default + named `api` policy) with friendly 429 body
- Session and MVC routing
- Operational endpoints: `GET /healthz`, `GET /robots.txt`, `GET /_status` (IP allowlisted)

## HTTP entrypoints

### UI

- Catalog:
  - `GET /` (`HomeController.Index`)
- Product details:
  - `GET /Products/Details?id=<int>` (`ProductsController.Details`)
- Cart:
  - `GET /Cart` (`CartController.Index`)
- Checkout:
  - `GET /Checkout` (`CheckoutController.Index`)
  - `POST /Checkout` (validate + store draft in session)
  - `GET /Checkout/Review` (view draft)
  - `POST /Checkout/Confirm` (redirect to Stripe Checkout OR fallback finalize)
  - `GET /Checkout/ReturnSuccess` (finalize after success)
  - `GET /Checkout/PaymentFailed` (cancel)
  - `GET /Checkout/ThankYou` (display last order)

### JSON API

- Products:
  - `GET /api/products` (`ProductsApiController.GetAllProducts`)
  - `GET /api/products/{id}` (`ProductsApiController.GetProduct`)

### Operational

- Health:
  - `GET /healthz`
- Robots:
  - `GET /robots.txt`
- Status/metrics:
  - `GET /_status` (IP allowlist)

### Webhooks

- Stripe webhook:
  - `POST /webhooks/stripe` (`StripeWebhookController.Handle`) — optional; verifies Stripe signature if `Stripe:WebhookSecret` is configured


## Core application flows

### Catalog browsing

Controller: `HomeController.Index`.

Inputs:

- `q` — substring search in product name/description
- `sort` — `name_asc|name_desc|price_asc|price_desc`
- `minPrice` / `maxPrice`
- `page` / `pageSize`

Important:

- Products are localized based on `CultureInfo.CurrentUICulture`.

UI implementation:

- The catalog grid uses a **Load more** button.
- Client-side script is `SocksShoppingStore/wwwroot/js/site.js`:
  - Fetches `/api/products?page=N&pageSize=M&q=...&sort=...&minPrice=...&maxPrice=...`
  - Appends cards into `#catalog-grid`.

### Products API: caching / ETag

Controller: `ProductsApiController`.

Behavior:

- Filtering/sorting/paging as above.
- Response sets:
  - `ETag` computed from JSON SHA-256
  - `Last-Modified` (a process-wide timestamp)
  - `Cache-Control: public, max-age=60`
  - `X-Total-Count` (before paging)
- Supports conditional requests:
  - `If-None-Match` and `If-Modified-Since` → `304`

### Cart

Storage:

- Session key: `Cart` (serialized `ShoppingCart`)

Implementation notes:

- `ShoppingCart.RemoveItem` does **not** decrement below 1 (use `DeleteItem` to remove completely).
- `ShoppingCart.SetQuantity` deletes item if `quantity <= 0`.

Controller: `CartController`.

AJAX behavior:

- Add to cart links have `js-add-to-cart` and are intercepted by `wwwroot/js/site.js`.
- AJAX uses `Accept: application/json` to get a JSON response.
- JSON responses include cart summary and (if applicable) updated item subtotal.

ReturnUrl rules:

- `AddToCart` prefers explicit `returnUrl` if local.
- Else it uses safe `Referer` fallback (not from `/Cart`).

### Checkout (Stripe test-mode)

Controller: `CheckoutController`.

Session keys:

- `OrderDraft` — `Order` created from checkout form + current cart
- `LastOrder` — finalized order shown on Thank You

Stripe session flow:

- `POST /Checkout/Confirm`:
  - Attempts to create a Stripe Checkout session using `StripeCheckoutService`.
  - If successful:
    - Saves draft in `PaymentSessionStore` keyed by Stripe session id
    - Redirects user to `session.Url`
  - If Stripe fails (missing key, invalid key, network, etc.):
    - Falls back to local finalize:
      - `LastOrder` set
      - `Cart` cleared
      - `OrderDraft` cleared
      - Redirect to `ThankYou`

Stripe constraints:

- `StripeCheckoutService` refuses non-test secret keys.
  - `Stripe:SecretKey` must start with `sk_test_`.

Webhook:

- `StripeWebhookController` validates signature with `Stripe:WebhookSecret`.
- It marks a session as completed in `PaymentSessionStore` on `checkout.session.completed`.


## Localization

Supported UI cultures: `en`, `ru`.

Culture providers:

- Query string provider
- Cookie provider

Culture switch endpoint:

- `POST /Localization/Set` (writes `CookieRequestCultureProvider.DefaultCookieName`)

Product localization:

- Implemented via `Services/ProductCatalogLocalizer`.
- RU translations are a simple in-memory map by product id.

---

The legal controller serves static TOS/privacy pages. The localization controller uses a safe local redirect. Navbar search remains near the language selector; the catalog uses explicit Load more, not infinite scroll.

## Middleware

- `SecurityHeadersMiddleware`: sets CSP with per‑request nonce, denies framing, `nosniff`, strict referrer and permissions
- `FreeTierGuardMiddleware`: if enabled and not allowlisted path, returns 503 (blocks on Azure or full site per config)
- `ConcurrencyLimiterMiddleware`: bounding concurrent requests with `SemaphoreSlim`, returns 429 when saturated

## Services and Data

- `ProductCatalogLocalizer`: replaces product names/descriptions per culture (EN default, RU mapped)
- `IProductRepository`: abstraction for product storage
- `LegacyProductRepository`: wraps legacy in-memory list (default)
- `JsonProductRepository`: optional JSON file storage (configurable path)
- `StripeCheckoutService`: creates Stripe Checkout session (guards against non-test secret keys)
- `PaymentSessionStore`: in-memory store for Stripe session → order draft status
- `RequestMetrics`: rolling latency window + counts and p50/p95/p99 latency; exposed via IP-allowlisted `/_status`

## Configuration

[Setup](setup.md#configuration) owns logical configuration and local overrides. Application option groups are:

- `FreeTier`: feature toggle, Azure detection, allowlist paths
- `RateLimiting`: `GlobalPerMinute`, `ApiPerMinute`
- `Concurrency`: `MaxConcurrentRequests`
- `Status`: `AllowIPs`, `LatencyWindowSize`
- `Legal`: controller name and contact email
- `Repository`: provider `InMemory|Json` and JSON path
- `Stripe`: publishable/secret keys, webhook secret, and return paths
- `HttpsRedirect:Enabled`: allow disabling HTTPS redirect (used by CI HTTP runs)

Testing details live in `docs/testing.md`.

## Payment state scope and verification plan — 2026-10-25

Status: SOURCE/DEMO GUARD VERIFIED LOCALLY; current demo contract unchanged. Audit F08 identifies
process-local PaymentSessionStore state, not a demonstrated defect in this QA
showcase. The product contract specifies Stripe test-mode checkout;
StripeCheckoutService already rejects missing/non-sk_test_ keys before creating
the SDK client. No live checkout or durable order-processing contract is promised.

Payment drafts/completion flags and session-backed cart/order state can disappear
on restart, deployment or another process. Do not copy this store as a durable
payment receipt, fulfillment ledger or multi-instance synchronization mechanism.
Real commerce/persistence would require its own owner-selected data, hosting,
migration, idempotency and recovery design. The initially offered SQLite choice
was premature; no owner response is needed to preserve the existing demo.

Plan: keep in-memory semantics and existing key guards; add a minimal injectable
SDK session-creation boundary so real guard behavior can be tested without any
Stripe network, including on a regression; cover missing/live/non-test/case/prefix
keys plus allowed test-key delegation and propagated provider failure. Run the
documented fast Unit/Integration/API-Smoke gate with the real .NET8 runtime and
UI/browser/external Stripe disabled. Record commands, results and rollback in
Testing. Keep docs/source commits separate. No database, schema, checkout policy,
key, provider, publication or production feature is added. Revert the scoped
testability commit for source rollback; documentation retains the demo limits.

The SDK boundary receives the same validated key snapshot even if mutable options
change during logging; the refactor must not introduce a check/use gap. A
deterministic logging interleaving regression covers that invariant.

Public-only restore also reproduced NU1603: declared Stripe.net42.30.0 does not
exist in the public feed and resolves approximately to43.0.0. Align the reference
to the exact already-effective43.0.0; compare resolved package identities before
and after to prove no package graph upgrade. Keep that provenance correction in
its own executable commit, then repeat only affected/final fast gates. Do not
silence warnings or move to another SDK generation.

The default transport still uses the existing Stripe client; only that external call is injectable. All missing/non-test checks use one key snapshot, before the adapter, and in-memory payment/session behavior is unchanged. The original F08 remains a documented demo limitation, not an accepted production persistence design.

## Deterministic promo clock follow-up — 2026-10-25

Mode A. Preserve the existing QA demo, tax/shipping rules and inclusive promo expiry boundary (active at exactly ExpiresUtc, expired only afterward). Inject .NET TimeProvider with TimeProvider.System as the backward-compatible default; register the default explicitly for application composition. Read time once per expiry check. Add table-driven real TotalsCalculator cases for active/inactive, no expiry, before/equal/after expiry, alternate offsets, repeated clock advance/rollback, and retain existing totals assertions. No payment storage, currency, external Stripe or API behavior change. Final gate: focused tests and existing complete Unit/Integration/API-Smoke group once; docs/source commits separate. Rollback is scoped source revert; no data migration.
