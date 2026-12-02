# NGA Modern — official website crosscheck (research-only)

Status: **automated evidence collection, not rights approval**. The workflow evaluates original NGA pages with at most three parallel requests, emits a per-object JSON report as a GitHub Actions artifact and **never changes the app catalog**.

An approved institutional page must match NGA artwork native ID and the normalized artwork title; the page must explicitly say its media are public-domain and downloadable. Separate categories record no-download restrictions, mismatched titles, ambiguous media statements and network errors. None is automatically promoted to approved image rights.

The current catalog has 150 source acquisitions, 149 candidates for display and one rights HOLD (46631). Six exact canonical links had previously been established; the remaining links require independent confirmation.

Command: python tools/artdrift_nga_official_site_audit.py --workers 3 --limit 150 --output build/nga-live-official-audit.json

Result from first direct-source batch: 150/150 NOT VERIFIED, 232 responses HTTP 403. This is a network-access limitation, **not** evidence that rights are denied or public-domain. The next audit version has a 403 circuit breaker after a first six-object wave to avoid needless repeat traffic. Manual page evidence for **18** approved-media URLs and **2** separate media-download HOLDs is recorded in `docs/evidence/ARTDRIFT_NGA_OFFICIAL_MEDIA_WEBSITE_20261202.json`.
