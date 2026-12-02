# Art Drift — NGA Modern: 10-step evidence/release gate

Project baseline: App Factory Core `44bdca48b0c27ee4692780ff666102dac2221b2b`; Master v27; Golden Index v31.
Branch: `feature/artdrift-fasttrack4-wave1-source-crosswalk-20261201`; PR #137. All evidence is source/branch-scoped; not a claim about main.

| Step | Evidence / result | State |
| --- | --- | --- |
| 1. Consolidate PR | Cumulative PR body reconciled to actual source imports and HOLD lanes | IN PROGRESS |
| 2. Source rights | 150 source acquisitions retained, 143 displayable and 7 official-page media-download HOLDs (46631, 46615, 46616, 76206, 52350, 195681, 57652) | BLOCKING COMMERCIAL RELEASE |
| 3. Museum links | Pinned institutional metadata and native IDs; canonical link sweep of every NGA page is outstanding | PARTIAL |
| 4. Source/bitmap integrity | 150 historical bitmap digests; 143 distributed WebPs permitted; 7 must be physically absent | NEW EXACT-HEAD CI REQUIRED |
| 5. Infinite canvas | Existing bounded prefetch and progressive images preserved; no new FPS claim until physical measurements | PHYSICAL QA PENDING |
| 6. Search and World Tour | MuseumCatalog provides NGA records, existing search/world-museum tour consume approved records | CI PENDING |
| 7. Six locale editorial | 143 records x 6 locales = 858 source-factual captions; 7 HOLD excluded | NEW EXACT-HEAD CI REQUIRED |
| 8. QA on Android | Need exact APK SHA, device model/OS, offline/on-line pan/zoom, revisit, favorites, crash/log and frame measurements | NOT VERIFIED |
| 9. Merge & signed RC | Exact-head CI + rights/image exclusion + physical QA + stable signing required; no main merge yet | BLOCKED |
| 10. Play Store | Internal/closed tests, store listing, privacy/data declarations and exact-artifact distribution checks | BLOCKED |

**Mandatory safety:** an image that is hidden from the runtime but physically bundled into APK/AAB is not omitted from distribution. The 46631 WebP must be physically removed from any commercially distributed artifact until official NGA evidence resolves the rights conflict.

**No external provider change:** no new paid AI API, no new billing/cloud, no Gallery Drift/shared Core edits. Walters/Cleveland not re-imported; Paris rights-HOLD candidates remain excluded.

Known actual native contracts: original 2400-work canvas layout/camera unchanged; new museum content is additive. Pre-existing mobile prefetch maxConcurrent=3/maxQueued=18; real frame latency is not certified merely by that code.

**2026-12-02 packaging correction:** exact held WebP `assets/museums/thumbs/ngamodern_18000046631.webp` deleted from app assets; retained proof hash in source manifest. 148 NGA modern WebPs remain eligible for Flutter packaging. CI/Android build and physical device still require fresh validation.

**Official canonical museum URL verification (partial):** 18/148 exact NGA object pages independently identified for native IDs 157928, 164923, 46573, 130841, 54131, 71239; 130 generic ID-only URLs remain unverified. These six URLs are pinned in the actual catalog and importer, subject to strict path matching. The generic links must not be reported as verified. Rights HOLD native 46631 is not counted.

**Canvas quality correction:** at zoom > 1.65 the app and prefetch share one source-width selector. When allowed, both request the museum-provided 800px target/full rendition (with 400px fallback); Web same-origin thumbnail packs stay local. Prior 3 concurrent / 18 queued warmup limits remain. This is a source-consistency fix, NOT a measured 60 FPS claim.

**2026-12-02 real package gate:** both Android and Web CI now run a fail-closed audit against the **built APK/Web output** rather than only the source manifest. Require exactly 148 original NGA WebPs, per-file byte SHA-256 against acquisition evidence, identical packaged NGA JSON/editorial pack, and zero rights-HOLD WebP. CI saves the package audit JSON and APK SHA-256 as artifacts. The signed release workflow also requires this audit before accepting its signing certificate; it is **not automatically dispatched**.

**2 Dec rights correction:** the NGA official artwork page for `ngamodern:46615` (*Judgment of Paris*, Dufresne) also states media not available for download. It is now the second source-specific hard HOLD; its WebP is removed from assets. Current source acquisition remains 150, **148 eligible/packaged**, **888 translated short/detail pairs**, **2 holds**. Official page evidence: `docs/evidence/ARTDRIFT_NGA_OFFICIAL_MEDIA_WEBSITE_20261202.json`. Direct HTTP site audit from GitHub Actions was blocked by 403; its report recorded no additional verified links. Current directly checked canonical links: **18/148**, **130** remain to review. A new APK must be built: earlier internal APK containing 46615 is not a distributable candidate.

**Museum-link UX fallback:** 18 NGA modern canonical artwork links go directly to their verified page. The 130 generic numeric links are not misrepresented as confirmed object URLs: the artwork button now opens NGA's official collection search for that title, with label `Cerca l’opera nel catalogo NGA`. The title query is URI-escaped; no external third-party or API is used.

## 2 December 2026 — supplemental 5 NGA media-download HOLDs (supersedes historical counts)

Official NGA object pages retrieved through indexed/cached web (not live HTTP) report the media unavailable for download for NGA `46616`, `76206`, `52350`, `195681`, `57652`. Together with prior 46631 and 46615, seven historical source IDs are individual RIGHTS HOLDs. The five newly blocked source identities are disabled in catalog, import and Dart rights gate; five physical WebPs are deleted from the PR branch and 30 localized caption records removed. Retain all 150 pinned source acquisition SHA-256 records. The NEW binary gate requires **143 real NGA WebPs, 858 localized text pairs, zero HOLD assets**. The previously checked 18 positive pages remain, with **125 still lacking individual object-page review**. HOLD is a precautionary distribution decision, not a copyright verdict. Evidence: `docs/evidence/ARTDRIFT_NGA_OFFICIAL_MEDIA_WEBSITE_20261202.json`. Previous `d321bc0` APK contains the five newly disputed images and is obsolete for distribution. New exact-head CI and actual APK/Web extraction, physical device, stable signing and Play readiness remain distinct gates.
