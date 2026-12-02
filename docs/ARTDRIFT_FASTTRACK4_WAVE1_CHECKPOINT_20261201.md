# Art Drift — Fast Track IA 4.0, wave 1: object and licensing checkpoint

Date: 2026-12-01. Current cumulative [PR #137](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/pull/137), based on the merged PR #135. All counts below relate ONLY to discovery/review and are not additions to the shipped artwork catalog.

## Source and research evidence

- Initial immutable source batch: 100 Commons file IDs divided into four 25-file audit lanes.
- Live Commons per-file imageinfo + MediaInfo P180: 100 live fileinfo observations; **89 raster files** bearing a Commons public-domain label and **11 non-raster files (PDFs)**. Source: `docs/evidence/ARTDRIFT_FASTTRACK4_WAVE1_LIVE_SOURCE_HOLD_20261201.json`.
- Commons P180 has 59 referenced item occurrences from 57 Commons files. Wikidata has nonofficial object metadata for 59 item occurrences; 54 occurrences claim painting type, 56 indicate collections and inventories. Source: `docs/evidence/ARTDRIFT_FASTTRACK4_WAVE1_WIKIDATA_HOLD_20261201.json`.
- After work-level deduplication: **54 painting-file occurrences correspond to 52 distinct Wikidata painting hypotheses**, assigned to **four independent 13-object review lanes**. The remaining 46 Commons source files are NOT discarded; they remain individually blocked from this painting admission path. Source: `docs/evidence/ARTDRIFT_FASTTRACK4_WAVE1_OFFICIAL_REVIEW_QUEUE_20261201.json`.
- Three different Commons file records `commons:8786499`, `commons:2471902`, `commons:47312106` share Wikidata depicts hypothesis `Q124973441`; review as one *potential artwork* (three source files), not as three new unique paintings.
- Every source and object remains `HOLD`. **Newly imported artwork count 0, newly integrated museum count 0, image pixels downloaded 0** from wave1. Existing app catalogs and Drift Core are untouched.

## First official museum review lanes

### Priority A — Potential new museum: National Gallery of Ireland

Two candidates carry nonofficial Wikidata inventory hints:

- `NGI.4223`: *A Horse with Child Holding Reins*, Commons file `commons:100607678`, Wikidata hypothesis `Q77954853`.
- `NGI.4325`: *A Mare and Foal*, Commons file `commons:101684569`, Wikidata hypothesis `Q77957981`.

The **official** National Gallery of Ireland states that images **individually marked CC BY 4.0** may be reused and adapted for commercial purposes with the required attribution. This does **not** prove these two particular images are within the open-licensed collection.

- Official licensing information: https://www.nationalgallery.ie/ga/node/3376
- Official open-data programme: https://www.nationalgallery.ie/ga/node/4019
- Official online object catalogue: https://onlinecollection.nationalgallery.ie/
- Official advanced search (object number): https://onlinecollection.nationalgallery.ie/advancedsearch

**Required before admission:** exact native accession lookup and title/artist/object type match on the Gallery's own record; original painting copyright; per-object CC BY 4.0 image mark, correct credit and permitted reuse; real image download + decoded WebP SHA-256; no duplicate prior native accession.

### Priority B — Yale University Art Gallery (existing gallery institution, more works)

Nonofficial accession hypotheses with Commons file IDs:

- `1932.281`, *Winter Landscape*, `commons:66591746`, Wikidata `Q49182319`
- `1988.39.1`, *A Zouave*, `commons:66591530`, Wikidata `Q49174616`
- `1970.56.1`, *Cranberry Picker*, `commons:66592215`, Wikidata `Q49202837`

Yale's open-access policy is conditional on the object's copyright and any independent restrictions. Do not equate any Wikimedia Commons file with a Yale-authorized image. Verify each object and its rights separately, and do not confuse the Yale University Art Gallery with the Yale Center for British Art.

- Yale legal guidance: https://ogc.yale.edu/ogc-rcg/art-images
- Yale collections reuse guidance: https://communications.yale.edu/media/request-yale-photos-videos

### Other rights-first lanes

- National Gallery London / Mauritshuis: separate museum image licensing/permissions checks; do not assume public-domain painting means commercial use of an institutional image.
- Italian museum collections, including Uffizi: check both source-image rights and any applicable cultural-heritage reproduction requirements before commercial reuse.
- Institutions lacking a verifiable official object/rights endpoint: remain per-record HOLD; never fill official accessions from filename alone.

## Import and CI gate

The work queue is a source-review artifact, not a Flutter import manifest. Only after museum-native ID, ownership, artwork rights, image-specific redistribution, downloaded decoded bitmap/WebP hash, and app-level dedup are independently confirmed may the corresponding original work enter a catalog pack. Store individual evidence; skip unrelated blocked sources. Preserve all prior canvas IDs, world coordinates, favorites, and Gallery Drift separation.

Do not merge PR #137 merely because the source-only discovery/wave/work-queue jobs are green. An official museum crosswalk, asset QA, Flutter Android/Web source CI on the exact merge head, and user acceptance remain separate gates. No production APK, app release or Store upload is authorized by this document.
