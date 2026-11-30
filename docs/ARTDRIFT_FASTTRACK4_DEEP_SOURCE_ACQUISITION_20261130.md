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
- Split actual source admission into separate per-provider branches/PRs; avoid mixing source reconnaissance with runtime release.

## Product scope

Art-only catalog expansion. No changes to GalleryDrift, Drift Core, persisted cameras, favorites, preview paths for existing museum records, approved UI, MoMA or Tate rights policies. Preserve the World Tour source-balance quota.
