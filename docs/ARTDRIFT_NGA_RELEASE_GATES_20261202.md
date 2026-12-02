# Art Drift — NGA Modern: 10-step evidence/release gate

Project baseline: App Factory Core `44bdca48b0c27ee4692780ff666102dac2221b2b`; Master v27; Golden Index v31.
Branch: `feature/artdrift-fasttrack4-wave1-source-crosswalk-20261201`; PR #137. All evidence is source/branch-scoped; not a claim about main.

| Step | Evidence / result | State |
| --- | --- | --- |
| 1. Consolidate PR | Cumulative PR body reconciled to actual source imports and HOLD lanes | IN PROGRESS |
| 2. Source rights | 150 NGA images acquired; 149 displayable; object 46631 on individual HOLD despite dataset `openaccess=1` | BLOCKING COMMERCIAL RELEASE |
| 3. Museum links | Pinned institutional metadata and native IDs; canonical link sweep of every NGA page is outstanding | PARTIAL |
| 4. Source/bitmap integrity | Hash and catalog tests; 150 WebP asset files; independent recorded source hashes | CI PENDING |
| 5. Infinite canvas | Existing bounded prefetch and progressive images preserved; no new FPS claim until physical measurements | PHYSICAL QA PENDING |
| 6. Search and World Tour | MuseumCatalog provides NGA records, existing search/world-museum tour consume approved records | CI PENDING |
| 7. Six locale editorial | 149 records x 6 locale = 894 source-factual short/detail pairs; excludes HOLD | CI PENDING |
| 8. QA on Android | Need exact APK SHA, device model/OS, offline/on-line pan/zoom, revisit, favorites, crash/log and frame measurements | NOT VERIFIED |
| 9. Merge & signed RC | Exact-head CI + rights/image exclusion + physical QA + stable signing required; no main merge yet | BLOCKED |
| 10. Play Store | Internal/closed tests, store listing, privacy/data declarations and exact-artifact distribution checks | BLOCKED |

**Mandatory safety:** an image that is hidden from the runtime but physically bundled into APK/AAB is not omitted from distribution. The 46631 WebP must be physically removed from any commercially distributed artifact until official NGA evidence resolves the rights conflict.

**No external provider change:** no new paid AI API, no new billing/cloud, no Gallery Drift/shared Core edits. Walters/Cleveland not re-imported; Paris rights-HOLD candidates remain excluded.

Known actual native contracts: original 2400-work canvas layout/camera unchanged; new museum content is additive. Pre-existing mobile prefetch maxConcurrent=3/maxQueued=18; real frame latency is not certified merely by that code.

**2026-12-02 packaging correction:** exact held WebP `assets/museums/thumbs/ngamodern_18000046631.webp` deleted from app assets; retained proof hash in source manifest. 149 NGA modern WebPs remain eligible for Flutter packaging. CI/Android build and physical device still require fresh validation.

**Official canonical museum URL verification (partial):** 6/149 exact NGA object pages independently identified for native IDs 157928, 164923, 46573, 130841, 54131, 71239; 143 generic ID-only URLs remain unverified. These six URLs are pinned in the actual catalog and importer, subject to strict path matching. The generic links must not be reported as verified. Rights HOLD native 46631 is not counted.

**Canvas quality correction:** at zoom > 1.65 the app and prefetch share one source-width selector. When allowed, both request the museum-provided 800px target/full rendition (with 400px fallback); Web same-origin thumbnail packs stay local. Prior 3 concurrent / 18 queued warmup limits remain. This is a source-consistency fix, NOT a measured 60 FPS claim.

**2026-12-02 real package gate:** both Android and Web CI now run a fail-closed audit against the **built APK/Web output** rather than only the source manifest. Require exactly 149 original NGA WebPs, per-file byte SHA-256 against acquisition evidence, identical packaged NGA JSON/editorial pack, and zero rights-HOLD WebP. CI saves the package audit JSON and APK SHA-256 as artifacts. The signed release workflow also requires this audit before accepting its signing certificate; it is **not automatically dispatched**.
