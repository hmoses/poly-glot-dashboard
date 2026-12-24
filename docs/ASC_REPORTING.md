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
