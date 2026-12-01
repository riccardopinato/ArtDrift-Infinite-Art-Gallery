# PR #135 merge-freeze evidence checkpoint

Source-only QA freeze set on 2026-12-01 for the cumulative Art Drift museum branch.

## Scope and reproducibility

- User-approved objective: merge the **already verified museum/gallery catalogue**, preserve HOLD and provenances, then open a separate PR for the next Fast Track IA 4.0 wave.
- Canonical PR: https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/pull/135
- Legacy source import jobs in `.github/workflows/museum-only-release.yml` are suppressed only when the PR title includes `[MERGE FREEZE]`. Its offline `museum_only` validation remains active.
- This is not a permanent source-disablement policy. New acquisition work must be on a **different branch and PR**; do not casually remove this gate while certifying #135.
- One generated-report no-op bug was fixed in `tools/artdrift_eu_four_museums.py`: replaying unchanged source/HOLD records must preserve bytes rather than rewriting the timestamp. A regression test prevents bot commit storms.
- The Fast Track IA 4.0 immutable 20-lane HOLD ledger contains 847 distinct Commons file candidates in nine review batches (8×100 +47). No candidate is promoted to a licensed object by this ledger.

## Baseline checks on preceding, unmodified app code

All eight triggered workflows returned success on human-pushed commit `be8df502f959aadea5859760c65bc8232e7ff571`:
- Android analyze/test/internal ARM64 build (run 46648313977)
- Web preview build (run 46648313939)
- Museum-only candidate (run 46648314010)
- Art verified WebP image gate (run 46648314054)
- Fast Track 4.0 immutable ledger (run 46648314012)
- Fast Track 3.0 source-only 20 lanes (run 46648313923)
- Fast Track 3.0 Nationalmuseum wave 4 (run 46648313859)
- Fast Track 3.0 Yale/Europe/Australia verification (run 46648313967)

Subsequent bot-only commits between that green commit and `0830da5bf9ec3a36a9a9d8f43c287d30c939b83c` changed just the `generated_utc` timestamp in the four-European-museum source report. Fix and test commits then introduced the idempotence guard, followed by the merge-freeze guard.

**Critical**: the above previous successful checks are context only. Merge only after all required workflows on the FINAL PR head have succeeded; verify the exact head immediately before calling GitHub merge with a SHA precondition. Do not equate any source-only CI with physical-device acceptance, legal releases, signed app distribution or production Play publication.

## Merge / next PR

Use a controlled squash merge if all source and CI gates pass and the branch stays stable. After verifying `main`, open the next Draft PR containing exclusively Fast Track IA 4.0 follow-on source verification/admission work. Do not retain duplicate old source importer jobs that rewrite reports on no-op reruns.
