# Art Drift — Fast Track 4 / Getty, Yale, Belvedere: deep source acquisition

**Factory baseline** `16325e4eb1d4115e6c8e2f855d6e5d95ddc740d1` — `main` also contains the already-merged World Tour PR #129 and Walters 100-image PR #132.

## Verified source gateway results, 30 November 2026

Initial official-provider probe: [Actions #46397915651](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/46397915651), four concurrent jobs.

- **Walters:** Official `art.csv` (28,745,960 B) + `media.csv` (6,480,497 B) successfully downloaded. Exactly 100 physical verified WebP previews and 600 locale entries already **on main** in merged PR #132. Do not duplicate or re-import that set.
- **Getty:** Official Linked Art object `Irises` GET HTTP 200 (442,248 B). Getty SPARQL probe returned 401; no claim that SPARQL bulk harvesting succeeded. The Getty API states that **image-specific** `VisualItem.subject_to.classified_as.id` must be CC0; CC0 collection metadata does not clear all images, and Getty written text may have separate rights.
- **Yale Center for British Art:** Official OAI Identify 200, ListMetadataFormats 200, large initial LIDO ListRecords timed out. Use bounded OAI identifiers (LIDO, then optional OAI-DC fallback) and treat each as metadata-only until IIIF image and rights per object are checked.
- **Belvedere:** Official Open Content URL and an object URL returned HTTP 403 to GitHub runner. Do not circumvent access controls or declare 0 artworks from one blocked host. Commons categories are alternative *discoverable candidates*, but even individual CC0 Commons files do not establish that the real Belvedere object and metadata match.

## New independent 3-way source discovery

[GitHub Actions 46398603555](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/46398603555) runs Getty ActivityStream, Yale OAI ListIdentifiers, Belvedere Wikimedia Commons metadata under bounded source-only workers.

- 100 candidate **target** per institution, never promise an exact count until real artifacts are inspected.
- Each artifact contains original source identifiers, response hashes when supported, error/HOLD reasons, and provenance. No private GitHub secrets, paid API, generation or Cloudflare write.
- No new gallery image is published: every source candidate stays `HOLD` until exact per-image rights, actual decoded image dimensions, deduplication against current source-native IDs, truthful six-locale descriptions, Android/Web runtime validation and canonical app asset registry.
- Qwen3 4B is appropriate **after** real image-backed, fully sourced batches have passed those gates. Machine generation or structural JSON validation alone cannot certify artwork narratives.
- Keep all homogeneous source/image/catalog work in this existing cumulative PR #135; parallel provider lanes write distinct source artifacts, then one controlled ordered integration. Do not fork new micro-PRs. PR #135 remains Draft until real checks pass and any required review gates are met.

## Product scope

Art-only catalog expansion. No changes to GalleryDrift, Drift Core, persisted cameras, favorites, preview paths for existing museum records, approved UI, MoMA or Tate rights policies. Preserve the World Tour source-balance quota.

## Cumulative Yale source-to-image expansion (second 30 November batch)

- Source: tools/artdrift_fasttrack4_yale_paintings.py; official OAI LIDO, 1000 distinct source IDs per window with offsets 1000 and 2000. Preserve the existing 60 exact source IDs.
- GitHub Action: .github/workflows/artdrift-fasttrack4-yale-wave2-cumulative.yml. Two independent bounded source lanes and a single sequential image/rights/fingerprint/Flutter consolidation job. May commit verified images to the same PR #135 branch only.
- Admissions: real official IIIF manifest, public-domain object statement, per-canvas image CC0, exact title, genuine decoded JPEG, optimized WebP, SHA256 hashes, and six source-fact-bound locale captions. No synthesized images.
- Limits: up to 100 candidate paintings per new source window and 500 maximum total cumulative approved assets. This is a safety bound, NOT an assertion that 500 are already imported. World Tour keeps its 160-per-museum diversity quota.
- Qwen: can draft richer descriptions or flag cross-language discrepancies only after artwork facts and rights are verified. No paid endpoint and no model execution asserted without a real log. AI cannot change license HOLD into PASS.
- The current 60 Yale records remain only in PR #135 until merged; count any further imports only after verified publication in the branch.

## Exact source-backed Yale cumulative import — PR #135

- Imported branch commit `7f43ce4817981a219902c1520d6827c895da46fe` (NOT main).
- Yale Center for British Art: 177 uniquely keyed source works and 177 verified genuine CC0 image-backed WebP previews, 1,062 source-bound microcaptions in it/en/fr/es/de/pt.
- Increment over prior 60 works in branch: +117. Data: `assets/museums/catalog_fasttrack_yale_20261130_001.json`, `assets/gallery/editorial_yale_6lang.json`; image-rights SHA256 audit: `docs/evidence/ARTDRIFT_YALE_SOURCE_IMAGE_RIGHTS_20261130.json`.
- QA rejected/held: 22 source-image errors, 23 not-public-domain images, 1 source LIDO-vs-IIIF title disagreement. These statuses are source evidence, not published art.
- The World Tour deliberately caps Yale at 160 in its source-balance selector; the other 17 Yale paintings remain in the canonical museum catalog, not deleted.
- Main remains untouched by this record; run all exact-HEAD Android/Web/asset gates before any merge and do not claim a Google Play release, AdMob revenue or Pro purchases.

## Museum-first 50-institution source scouting and 27 verified Smithsonian paintings

- Museum diversity source research completed successfully across **50 distinct museum category queries**, of which 27 returned candidate Commons files. 1,191 source *references*, 1,190 unique Commons file IDs and one cross-category duplicate (Louvre and Musée d’Orsay); **zero newly app-visible artworks from this research-only dataset**. Machine report: `docs/evidence/ARTDRIFT_50_MUSEUMS_SOURCE_HOLD_20261130.json`. Categories are not authenticated museum object IDs and do not clear commercial rights.
- Independently of that research-only batch, the official Smithsonian source data produced **27 genuine, decoded, SHA-256-verified CC0 painting thumbnails**, all net-new catalog identities: 24 in **Hirshhorn Museum and Sculpture Garden** and 3 in **Smithsonian National Museum of African American History and Culture**. Source artist/copyright/media rights audit and original-image hashes: `docs/evidence/ARTDRIFT_SMITHSONIAN_PAINTINGS_IMAGE_RIGHTS_20261130.json`. Commit `52faed393eafa232be0e85ee51f01993c2c13ad1` on PR #135, **not main**.
- Other Smithsonian candidates: three artworks with unclear underlying artist-rights held; three official image delivery errors held. Do not equate 558 Smithsonian objects from the old source listing with 558 published paintings.
- Historical 4,500-key color-manifest fingerprints, existing source identities and existing image files are preserved. Net-new source IDs are explicitly `pixel_manifest_additive`. New source files have a verified <=32KB WebP quota, while legacy files retain the 22KB fixture.
- Current branch app catalog arithmetic: 4,500 original + 300 Cleveland + 100 Walters + 177 Yale + 27 Smithsonian = **5,104 distinct works**, subject to PR/post-merge tests and user device acceptance. Smithsonian six-language texts remain `DRAFT_SOURCE_BOUND`, not approved editorial packs.
- Getty and Belvedere remain rights/image HOLD. **No production Play billing or AdMob activated**. Do not merge this draft merely to advertise commercial readiness.

## Subsequent confirmed integrations, 30 November 2026

- **Smithsonian National Museum of African Art**: 3 pre-1800 Ethiopian Orthodox paintings passed the original Smithsonian CC0 file and artist-date safety gates; 30 Smithsonian original-source paintings now bundled in all, from 3 separate museums. Workflow run [46425919123](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/46425919123) PASS; commit `56682a1d47d1abde1f15ade83640584b65f92c04`; SHA256 audit `docs/evidence/ARTDRIFT_SMITHSONIAN_PAINTINGS_IMAGE_RIGHTS_20261130.json`.
- **Nationalmuseum, Stockholm**: official museum CC0 LIDO source pinned to commit `84ab04e38fb82b459134f6755fa48710c00d43df`, one-to-one museum source identifiers cross-matched with the museum-contributed Public Domain Commons file names and image-level licensing. Source run [46426765292](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/46426765292): 100 source-rights-matched candidates, 99 genuine decoded and SHA256-verified WebP thumbnails (<=32 KB), 1 file HOLD. Integration run [46426829143](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/46426829143) PASS for Flutter analysis/tests and release Web build; bot commit `b9d7bbded8f40b6d2fac4bd959d303d7be4663eb`. Source rights audit `docs/evidence/ARTDRIFT_NATIONALMUSEUM_SOURCE_IMAGE_RIGHTS_20261130.json`.
- **Exact total in open Draft PR #135**: 4,500 original + 300 Cleveland + 100 Walters + 177 Yale + 30 Smithsonian + 99 Nationalmuseum = **5,206 unique source IDs and 16 distinct actual institution names**. Still 34 real museums to reach the 50-institution target. 1,190 Commons discovery-only file candidates do not count as added artworks or museums.
- Minneapolis Institute of Art is metadata-only **HOLD**: official CC0 metadata from `artsmia/collection` was accessible in workflow [46422898837](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/46422898837), but no actual officially hosted PDM media URLs were retrieved from old or current sites in runs 46422898837/46423316923. **Zero** Mia paintings admitted.
- Historical 4,500-key color-score manifest and original bundled thumbnails remain unmodified. These numbers refer only to **PR branch data, not `main`, an installed APK or a Play Store release**. No production AdMob or Play billing configured.

## Two more source-licensed Finnish National Gallery museum collections — confirmed branch

- Source run [46431057194](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/46431057194) independently downloaded, decoded, verified SHA256 and checked per-file CC0/PD against exact archived Finnish National Gallery inventory accession records; 16 of 17 inventory-matched painting images qualified. One image error remains HOLD; none fabricated.
- Exact source-image import in PR #135: 11 Ateneum Art Museum (Helsinki) paintings plus 5 Sinebrychoff Art Museum (Helsinki) paintings, **16 entirely new museum source identities**. All are real 32KB-bounded offline WebPs.
- Full Flutter package analysis/tests and Web build succeeded in the source-to-app integration action; new data commit `ae12a84d338d1db716e26c2080c44dc73d2a0933`. Audit `docs/evidence/ARTDRIFT_FNG_SOURCE_IMAGE_RIGHTS_20261130.json` includes corresponding real original-image and WebP SHA256 values and museum source IDs.
- The branch now has **5,222** named source painting records across **18** actual institutions; +32 additional museums needed for the 50-museum target.
- **No Google Play release, store licensing certification, or merchant billing SDK activation** is claimed. Historical institutional records don't prove current on-display status. PR remains Draft until CI/rights signoff.
