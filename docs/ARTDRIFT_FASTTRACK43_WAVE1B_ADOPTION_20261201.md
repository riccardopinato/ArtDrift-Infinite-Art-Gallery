# Art Drift — Fast Track IA 4.3: Wave 1-B source-only adoption

Date: 2026-12-01. Same cumulative Art Drift Draft PR #137. Art-only scope; no Gallery Drift photo access, no shared Drift Core change.

## Factory baseline and actual source consumer

App-Factory-Core main SHA: 44bdca48b0c27ee4692780ff666102dac2221b2b. Master v27 / Golden Index v31. Central 4.3 code is merged, but a separate Golden certification is not implied.

New files:
- tools/artdrift_fasttrack43_wave1b_adapter.py — uses the pinned central Core Walters source normalizer directly, not a local copied engine; preserves actual 100 records and 600 localization slots from existing source material.
- tools/artdrift_fasttrack43_wave1b_run.py — genuinely executes the pinned central Fast Track 4.3 activate(), pack(), restore() and dry-run cache maintenance.
- tools/test_artdrift_fasttrack43_wave1b_adapter.py — source preservation, single Italian locale change, 52 rights HOLD checks and per-museum invalidation tests.
- .github/workflows/artdrift-fasttrack43-wave1b.yml — exact-HEAD source-only consumer CI, artifact-producing, read-only repo permissions, immutable Core source checkout.

## Scope of measured activation

Input is existing Art Drift main-approved bytes: assets/gallery/editorial_walters_6lang.json, 100 Walters editorial records, six language slots each (600). Before execution, Git verifies the original source blob ID fe7037badf562d90a2ee03fd902ea9db58c8eb33 at source commit 1c5d178992db99df59715461cae994cdd30b15df.

The CI executor schedules 200 slots, intentionally interrupts, exports/restores the SQLite + CAS checkpoint to a new directory using a checksum, resumes 400 slots, performs an unchanged zero-work run, introduces one synthetic Italian edit, and reverts it to observe genuine QA/compilation cache hits. The local checkpoint digest is a same-job integrity witness, not a cross-runner authentication channel.

All source-only metrics are stored as inspectable GitHub Actions artifacts. Workers are chosen by the Core algorithm based on CPU/memory and pending work; speedup claims are limited to detected and completed source-only stage work. There is NO Qwen inference, image-rights confirmation, editorial QA certification, release build certification or app publishing under this workflow.

## Original Wave 1-B 52-candidate rights queue retained intact

For the existing 52 work hypotheses, the adapter creates one unique SHA256 dependency digest per Wikidata item incorporating source-hypothesis metadata, the corresponding first-party institution-media-policy record and any of the five observed museum-object checks. This is a separate rights-review index: it is NOT passed to the editorial compiler as six fictitious translations.

The 16 researched museum-image policies and the already observed five priority museum source facts are retained. The candidate individual photographic media rights remain HOLD. None of the 52 are admitted; the existing real staged Yale WebP also remains outside the app catalog.

## Release and governance boundary

Do not merge PR #137 or claim new artworks, new museums, delivered translations, app install tests or Play Store readiness on this CI alone. Existing Android, Web, exact-HEAD CI, visual/runtime review, official object identity, individual source-photo reuse rights, real image bytes and cross-catalog artwork dedup gates remain in force. 4.3 only accelerates incremental source-bound computation and the repeatable HOLD research inventory.
