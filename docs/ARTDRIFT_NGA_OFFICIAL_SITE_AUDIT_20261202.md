# NGA Modern — official website crosscheck (research-only)

Status: **automated evidence collection, not rights approval**. The workflow evaluates original NGA pages with at most three parallel requests, emits a per-object JSON report as a GitHub Actions artifact and **never changes the app catalog**.

An approved institutional page must match NGA artwork native ID and the normalized artwork title; the page must explicitly say its media are public-domain and downloadable. Separate categories record no-download restrictions, mismatched titles, ambiguous media statements and network errors. None is automatically promoted to approved image rights.

The current catalog has 150 source acquisitions, 149 candidates for display and one rights HOLD (46631). Six exact canonical links had previously been established; the remaining links require independent confirmation.

Command: python tools/artdrift_nga_official_site_audit.py --workers 3 --limit 150 --output build/nga-live-official-audit.json
