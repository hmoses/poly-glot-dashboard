# App Store reporting gate

The dashboard uses its authorized reporting credential, not the release-signing/sync credential. Ordinary app access is not proof of Analytics Reports access. Do not publish credentials, tokens, signed download URLs or private report archives.

Run offline tests before publishing:
- python3 scripts/test_asc_reporting_guard.py
- python3 scripts/test_conversion_environment.py
- python3 scripts/validate_conversion_snapshot.py
- python3 scripts/validate_dashboard.py
- node --test scripts/test-production-telemetry.cjs

The scheduled 5 a.m. Pacific Mac refresh uses the dashboard reporting credential and configured active ongoing report and historical snapshot requests. Check availability with python3 fetch_analytics.py --check-asc-reporting. Refresh recent Apple aggregate evidence with python3 scripts/refresh_asc_report_health.py. If Apple is still generating the historical snapshot, retain the previous cumulative data/analytics.json; publish the dated recent-only status separately. Once historical report rows exist, run python3 fetch_analytics.py --asc-only. Product telemetry can be refreshed separately with --posthog-only; a production-data failure must never be represented as zero users.

The private archive is outside the Git repository (default ~/.config/polyglot/asc-report-archive). Persist it on the Mac; a temporary GitHub runner cannot replace the persistent archive after Apple expires historical instances. A gap, permission error, missing core reports, pagination cycle, or loss of known event days prevents replacing aggregate lifetime metrics. Recent counts are events for the displayed dates, not lifetime totals or unique-visitor conversion. Do not add overlapping rolling figures to older totals. Do not request another snapshot simply because the current snapshot is still generating.

## Independent release status
Run `python3 scripts/refresh_release_status.py` before any report-backfill check, using the existing authorized ASC credential. The read-only fetch paginates iOS/macOS version inventories and validates exact attached public builds. It atomically writes `data/release-status.json` only when both platform inventories are verified; otherwise retain the previous snapshot. Never derive release or App Review state from historical `analytics.json`. The dashboard uses newer verified public-build evidence if the independent ASC snapshot is older or unavailable; review status is marked unverified when missing and historical when older than 48 hours. No private data or credential is published. Use the manual GitHub workflow scope `release` if Actions is available; the 5 a.m. Pacific automation runs the independent release refresh even when cumulative analytics is blocked. Test before publishing:
- python3 scripts/test_release_status.py
- node --test scripts/test-release-status.cjs

## Conversion evidence (not a single joined funnel)

The public dashboard separates Apple impressions, product-page views, first-time downloads, and the download-report source field. Unknown source rows stay unattributed; source totals appear only when the first-time raw rows reconcile to the report count. Redownloads and updates are separate, never new downloads or paying customers. The recent-only report coverage panel is not added to the historical snapshot. No impression/download, TikTok/ASC, or client checkout ratio is represented as a matched cohort.

PostHog reports opt-in, release-qualified event occurrences (app opens, first prompt, first actual provider handoff, first collected response, first successful comparison, returns, checkout and restore); all source event totals and classified groups must reconcile before displaying production metrics. Sandbox, unverified, unknown-environment and unpublished observations are diagnostic only. Missing or unqualified events are unavailable, never assumed zero customers. Legacy daily-free-send observations remain diagnostic history, not a current product capability.

Apple [subscription-event](https://developer.apple.com/documentation/analytics-reports/subscription-event) counts separate free-trial starts, conversions from free trial to full or contingent price, full or contingent price starts/reactivations, and paid-offer starts. Only exact report subtype labels with reconciled counts and dated events qualify. Generic Subscribe, Renew and Cancel events and client entitlements cannot substitute. A paid transition's date is not its original free-trial cohort: the mature trial-to-paid rate remains unavailable until an authoritative matching cohort is loaded via Private Operations.

Apple [subscription-state](https://developer.apple.com/documentation/analytics-reports/subscription-state) uses the latest dated State Metric rows, never a legacy generic Active label; the paid-state count includes reported paid offers, full, preserved and contingent prices, while explicitly classified free trials are separate. Missing state categories remain unavailable; old paid observations are not reused when the newest snapshot lacks them. The displayed figures are reported state observations, not unique people. Unknown/malformed current rows fail closed. The legacy revenue estimate key is retained but set to null; storefront price multiplied by lifecycle events (or a truncated event sample) is not measured revenue.

For privacy-safe ordered activation, checkout/retry outcomes, restore, D1/D7/D30 retention, authoritative mature Apple trial cohorts, and MRR/churn use the private Neon operations report. Public event totals and unknown attribution cannot establish these cohort metrics. No production identifiers, prompts, credentials, or private reports are exported to the dashboard.

Regressions (offline):
- `python3 scripts/test_apple_subscription_state.py`
- `node --test scripts/test-funnel-evidence.cjs scripts/test-production-telemetry.cjs`
- `node --test scripts/test-funnel-browser.cjs` (Playwright Chromium/WebKit installed; current test dependency pinned in the dashboard regression workflow). Tests render the actual dashboard at 390- and 1,440-pixel viewport widths using only the saved public data and synthetic qualified/excluded/malformed fixtures; all external requests are blocked.

## Subscription report format compatibility
The Standard report returned on December 28, 2026 uses Event Name / Event Group
and a singular Free trial state, differing from the documented field names.
Normalize the verified free-trial activation alias and exact state labels;
never infer a paid event from an unfamiliar value or a StoreKit success.
Conflicting event columns, malformed counts, or undated rows fail closed.
Known aliases normalize before deduplication. Raw subscription rows stay in
the private archive. The rolling report health file contains only aggregate
subscription evidence and the fetch timestamp. Run
`python3 scripts/refresh_asc_report_health.py --subscriptions-only` to verify
and refresh only the subscription subsection while historical backfill is
pending. The usual health refresh includes this same read. The dashboard
selects independently newer dated event/state reports, explicitly marking
recent-only event scope; it does not add historical and rolling counts or
convert missing paid categories into zero.
