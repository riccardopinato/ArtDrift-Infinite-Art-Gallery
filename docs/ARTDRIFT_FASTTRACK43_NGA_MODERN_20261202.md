# NGA Modern — Fast Track IA 4.3 official Open Access pixels (2 Dec 2026)

Only the National Gallery of Art Washington, not Walters/Cleveland/Paris. Source `NationalGalleryOfArt/opendata` commit `c9bedb4c3d639ac12bd0aeeb8a510e9295ee69fd`, pinned data: `objects.csv`, `published_images.csv`, `objects_constituents.csv`, `constituents.csv`.

Per-item admission requires: accessioned real Painting; explicit work year 1870–1955; an actual artist relation for **every** contributor with verified NGA birth/death and death <=1955; official image UUID/IIIF host; **published_images.openaccess=1, primary**; source JPEG downloaded and decoded; compact WebP <=32KB decoded and SHA256; unique museum-native ID, title-artist and exact pixel SHA relative to existing packs. Color ranking uses actual HSV and balances authors; it does not recolor the artwork. No new titles or translations invented; the app retains its original visual 2,400-work playlist.

The NGA policy expressly allows commercial and noncommercial use of the **Open Access subset**, not every `published_images` record. `openaccess=0` is never admitted, even if a published image URL is available. The official CSV hashes, photograph IDs, per-artist historical death years, source/object IDs, bitmap hashes and admission decisions are written in `docs/evidence/ARTDRIFT_FT43_NGA_MODERN_20261202.json` only after real source acquisition.

The earlier separate 29-NGA curated records remain unchanged and behind their existing feature flag; this new rights-gated source `ngamodern` is explicitly separate. Only a **real** output image and full Flutter tests permit the branch-only automatic data commit. No main merge or Play release; no modifications to Gallery Drift or shared Drift Core. Factory baseline: `44bdca48b0c27ee4692780ff666102dac2221b2b`.

## Actual import checkpoint — 2 December 2026
- PR #137 data commit `af0874ea486d50766424614ba39a06c07fbf46e4`, exact original input snapshot `NationalGalleryOfArt/opendata@c9bedb4c3d639ac12bd0aeeb8a510e9295ee69fd` (source committer 2026-12-01 11:00:48Z).
- 454 prequalified museum/artist/primary-photo identities, 320 image download attempts, **150 new decoded WebP** with individually recorded `openaccess=1`, 150 independent WebP hashes and 76 distinct displayed artist attributions. New binary sum **3,547,532 bytes**. Final Flutter full test suite `146 PASS`, run https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/46887619054. Catalog source total **5,875** on PR branch, not main. 40 prior Lenbachhaus paintings retained. Historical curated 29 NGA flags and original 2,400 canvas playlist unchanged.
- Dataset filtering excluded 444 objects lacking verified source-contributor lifetime, 179 duplicates/overlaps; 170 of 320 downloads were not admitted (including insufficient geometry or WebP preview budget). Per-record holds retained in the evidence JSON.
- **Additional item-level caution before commercial release:** current NGA webpage https://www.nga.gov/artworks/46631-nude-seated (fetched/crawled months before the 2026-12-01 CSV) displays `This object’s media is not available for download` despite the later official CSV reporting `openaccess=1` for the image. This is a source inconsistency and requires an item-specific rights reconciliation; do not treat dataset/Flutter green as legal certification or automatic Play authorization. A different spot check https://www.nga.gov/artworks/164923-still-life-oranges-and-lemons-blue-gloves explicitly says the media is public domain. The existing `/artworks/<native-id>` generic object links have not been independently proven to resolve and should be checked or replaced with grounded canonical object links before release.
- Source implemented / CI green does not equal physical device acceptance, final rights reconciliation, final editorial translations or Play ready. The PR is still Draft and no Gallery Drift/shared Core code was changed.

## 2 December 2026 follow-up — fail-closed rights + six-locale editorial

- Museum website for `46631` (*Nude Seated*) reports that its media are not available for download. New pinned NGA CSV remains `openaccess=1`; the disagreement is unresolved.
- App catalogue record `46631` now has `commercially_approved=false` and `worldwide_distribution_reviewed=false`; the Dart rights gate independently blocks this native ID, even if metadata flags are modified.
- **150 acquired genuine WebPs remain in the draft branch, 149 admitted into app listing.** The held WebP must be removed from a commercial artifact; keeping it inside a built APK is not permitted by our release gate.
- `assets/gallery/editorial_nga_modern_6lang.json` adds source-bound factual captions for 149 visible NGA paintings, 894 locale records in six languages. See `docs/ARTDRIFT_FASTTRACK43_NGA_EDITORIAL_20261202.md`.
- Physical-device QA, canonical art-object link sweeps, exact-head CI and public Play release are still distinct unverified steps.

**Packaging gate completed:** held item 46631 has no `bootstrap_asset`; its WebP is removed from the Flutter asset directory on this PR head. The acquisition digest and source record remain in the pinned evidence manifest. This is a package-level exclusion, not a retroactive loss of the original 150 acquisitions.

## Rights correction and physical removal — 2 December 2026

The NGA page for `46615` (*Judgment of Paris*) explicitly says its media are not available for download. This conflicts with the pinned CSV `openaccess=1`, just as for object `46631`. **Both are now blocked** in metadata, Dart and importer, removed from local WebP assets and excluded from localized editorial captions. New current totals: **150 source acquisitions, 148 displayable paintings, 888 locale pairs, two rights HOLDs**. Historical figures in the earlier paragraphs above are superseded by this correction. The 150 per-image acquisition hashes remain in the evidence ledger.

## Additional NGA object-page availability HOLD — 2 December 2026

Five source-specific NGA object pages retrieved through indexed/cached webpages report media not available for download: `46616`, `76206`, `52350`, `195681`, `57652`. Combined with original HOLDs `46631` and `46615`, **7 source records are retained only as metadata + hashed acquisition evidence**, while **143 eligible WebPs and 858 six-locale editorial records** remain. The first 150 image-source records are immutable and no GalleryDrift/shared Core modification occurred. Source: `docs/evidence/ARTDRIFT_NGA_OFFICIAL_MEDIA_WEBSITE_20261202.json`. This is conservative packaging, not copyright adjudication or live HTTP certification. Previous historical counts in this document are superseded. Fresh source and package CI required.
