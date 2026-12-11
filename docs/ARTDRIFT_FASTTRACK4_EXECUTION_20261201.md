# Art Drift — Fast Track IA 4.0 MASSIVO: execution checkpoint

Evidence snapshot: 2026-12-01. The canonical PR is [#135](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/pull/135), still Draft. This is a **source-only** enhancement; it is not an art-image licensing certificate, a complete source CI certificate, a merge or a deployment.

## Verified baseline and immutable source research

- Existing app gallery at the first 4.0 import: **5,560 works, 25 represented institutions** within the unmerged PR #135; main remains separate.
- Reused original complete source-research Action [46635345428](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/46635345428) (source commit `a1acaafb6528ced5aad796b64f81a42bde2cd279`), without repeating Wikimedia API requests.
- **848** Commons category file mentions, **847 distinct file page IDs**, 1 overlapping page ID, across **20 research lanes**.
- Exact immutable [source ledger](evidence/ARTDRIFT_FASTTRACK4_FULL_LEDGER_20261201.json) preserves every candidate ID, name, Commons page and provisional image URL, museum-category claim, source artifact shard SHA-256, and individual rights HOLD. **Eight full 100-ID review batches plus one of 47**.
- [Exact Commons file overlap audit](evidence/ARTDRIFT_FASTTRACK4_CATALOG_OVERLAP_20261201.json): **24 catalog files / 6,179 catalog entries** scanned. **0 exact Commons filename/page matches** against the 847 source candidates. This does **not** prove 847 unique new artworks or exclude duplicate paintings photographed from different sources. The remaining 847 are still HOLD.
- The [Fast Track 4.0 workflow](../.github/workflows/artdrift-fasttrack4-resume.yml) passed in [GitHub Actions 46648113618](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/46648113618). It runs source-only Python tests, downloads exactly the pinned previous shards, compares already bundled files and commits only evidence on the existing PR.

## Admission rules for each remaining source ID

A Commons category only generates a source clue. Each new imported artwork must independently pass:

1. Official museum-native accession and proof that the object belongs to that museum.
2. Actual work/artist copyright, and an individual legal basis for commercial reuse of the photographed reproduction (respecting relevant institutional or cultural-heritage rules).
3. Actual authorized downloaded bitmap, decoded pixel/dimension sanity check, WebP generation and original+output SHA-256.
4. App-level identity/deduplication (including alternative photographs of an already represented work), stable canvas/world coordinates, and no loss of existing user favorites.
5. The existing Flutter source-integrity checks, Android/Web CI on exact final HEAD, visual QA and physical-device validation as appropriate.

On failure, record an **individual HOLD**; never relabel an unverified source file as a verified artwork, never turn research metadata into an app record, and never scrape access-controlled sources.

## Ten-step workstream status

| Step | Workstream | Verified status |
|---|---|---|
| 1 | CI and PR baseline | **OPEN:** final exact-head Android/Web/museum CI and merge gate not certified |
| 2 | Reuse + full global source-ID ledger | **PASS:** 847 unique IDs, full immutable provenance |
| 3 | Expand toward 50 institutions | **OPEN:** 25 currently represented; 25 additional *verified* institutions needed |
| 4 | Rights audit per individual image | **HOLD:** all 847 remain candidates, no inferred commercial approval |
| 5 | Official object accession crosswalk | **OPEN:** no automated museum-object admission from this 4.0 ledger |
| 6 | Approved image WebP/sha256 acquisition | **OPEN:** 0 newly admitted from this 4.0 ledger |
| 7 | Deterministic Flutter import | **OPEN:** no catalogue count change from 4.0 source reconciling |
| 8 | Canvas fluidity and offline performance | **OPEN:** preserve shared Drift Core/Gallery consumer pin; Android physical benchmark not certified |
| 9 | Artwork editorial data / six locales | **OPEN:** only generate for independently verified object facts, never rights claims |
| 10 | QA, PR review, merge, distribution | **OPEN:** PR remains Draft; no Play publication |

## Operational sequence

Use the nine disjoint 4.0 review batches as a **queue of source candidates**, not approved additions. Prioritize unrepresented institutions with an official object API or trustworthy object accession page and independently lawful image sources. Start with a bounded 100-ID batch, producing per-object admission/HOLD evidence; run 2–4 genuinely independent source-verification lanes where safe. Serially integrate only passing records into the existing PR, run incremental source checks, then consolidated exact-head CI. Reuse verified work on retry. Do not fork another source-history ledger or open micro-PRs.

The current pipeline optimizes redundant source discovery; it does not skip object/image source verification. It avoids regenerating image candidates already obtained and creates deterministic resume points for future cohorts.

## Shared core and release constraints

The Art Drift `packages/drift_core` is canonical for the paired Gallery Drift consumer. App-only museum/catalogue work must remain Art-only; shared canvas changes require downstream Gallery tests against an explicitly pinned Git SHA. A green CI job is not physical-device acceptance, legal commercial approval, APK signed production identity, or a store release.
