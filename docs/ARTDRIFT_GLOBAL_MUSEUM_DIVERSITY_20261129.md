# Art Drift — World Museum Tour (29 November 2026)

## Why

The source-verified original ArtDrift world contains 4,500 paintings from
approximately ten institutions, plus separately staged/merged batches.
One very large museum can dominate a long random canvas. Adding an unrelated
institutional metadata record without a usable image does not fix that.

## Actual implementation

- New Art-only **World Museum Tour** from Search / Explore.
- Restrict to source-valid paintings with an actually available local preview,
  using the same offline thumbnail index as the original gallery.
- Group by the *displayed source institution* (not continent inferred from art).
- Take at most 160 distinct source IDs per museum, interleave sources in
  deterministic alphabetical cycles; preserve order within each source.
- New immutable playlist, independent camera
  `artdrift.worldTour.v1.camera`; the original `artdrift.camera` and
  `artdrift.canvas.offline.v1.keys` are never written or remapped.
- No new rights assumption, no API access on opening, no D1/R2 writes and no
  GalleryDrift/core changes.
- Unlike the full museum catalog, this canvas intentionally excludes
  remote-only records without image-backed thumbnails. Search retains them.

The playlist has no duplicate IDs, but **the infinite coordinate hash can
repeat an artwork in separate tiles**. Full history-aware no-repeat traversal
would need a later explicit Art-only exploration contract and different
coordinate/identity semantics, not an unsafe implicit remap.

## Museum acquisition status / admission

Never count source candidates as integrated museums. The source of truth
for release counts is the actual admitted, image-backed catalog. Existing
research PRs #122–#127 cover Met, NGA, Smithsonian, Yale Center for British
Art, SMK, Rijksmuseum. Separate #74 is the metadata-first harvest core.
PR #119 keeps MoMA image rights on HOLD. Do not duplicate those waves.

Promising **additional candidates** to evaluate per image:
- Walters Art Museum: the official `WaltersArtMuseum/api-thewalters-org`
  repository supplies static `art.csv` and `media.csv`. The v1 API stopped
  in 2023; do not call the retired endpoint or assume all images are CC0.
- Nationalmuseum Stockholm and Yale University Art Gallery: some individual
  images have already been independently rights-reviewed for Art Drift.
- Mauritshuis, Harvard Art Museums, Minneapolis Institute of Art, Paris Musées,
  Te Papa, Belvedere, Whitney Museum and Auckland Museum: discovery only;
  verify record-level licenses, media access and rate limits before admission.
- MoMA: catalog metadata licensing does NOT clear the reproduction images.

**Roadmap targets**, not actual content: 50 distinct eligible institutions,
then 100+, with geographic breadth independently checked. Candidates can be
rejected or held without compromising the displayable catalog.

## QA / acceptance

1. Confirm non-overlapping source-ID selection, per-museum quota, fallback
   when a museum has no actual thumbnails, determinism and no duplicate IDs.
2. Existing `art_mobile_canvas_selection_test.dart` must continue to pass:
   prior users retain source mappings and saved camera.
3. Flutter analyze + tests + Android/Web build on exact head, then real
   Android viewport, slow network, offline thumbnail, memory and gesture QA.
4. Approval to merge requires visual review of World Tour and new source
   admission; this draft PR by itself is **not** release certification.

Primary references: https://api.thewalters.org/index.html and
https://github.com/WaltersArtMuseum/api-thewalters-org; the public static
files supersede the legacy Walters v1 API.
