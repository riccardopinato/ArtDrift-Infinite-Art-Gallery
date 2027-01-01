# Yale Center for British Art — actual 100 OAI IDs, 100 IIIF checks (2026-11-30)

**Scope:** research/rights gate only. No paintings added to the app and no images downloaded yet.

## Source and URL compatibility
- Official [Yale collection metadata sharing](https://britishart.yale.edu/collections-data-sharing) and [public-domain use policy](https://britishart.yale.edu/using-images).
- Yale original OAI-PMH endpoint `https://harvester-bl.britishart.yale.edu/oaicatmuseum/OAIHandler` responds to `Identify`, `ListMetadataFormats` and `ListIdentifiers?metadataPrefix=lido`.
- [OAI 100-object evidence](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/46398200046), artifact `artdrift-yale-100-original-oai-identifiers`: exact 100 distinct native IDs `oai:tms.ycba.yale.edu:ID`, records and live source hashes.
- Legacy `manifests.britishart.yale.edu` certificate is expired on GitHub Actions runners. Current [IIIF Consortium documented endpoint](https://training.iiif.io/advanced_iiif/basics/finding_yale.html): `https://manifests.collections.yale.edu/ycba/obj/ID`, valid TLS and real IIIF JSON with Open Content declarations.
- [100 IIIF manifest audit](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/46398526280), artifact `artdrift-yale-100-media-rights-evidence`. Requests ran with 4 workers on original native ID list.

## Verified counts (no inferred claims)
- 100 exact OAI native IDs, 100 IIIF HTTP requests.
- **91 actual IIIF manifests HTTP 200**, 9 HTTP 404.
- 91 declare top-level `rights=https://creativecommons.org/publicdomain/zero/1.0/` and original metadata `Copyright Statement = Public Domain`.
- 10 identify a `Collection = Paintings and Sculpture` and list an oil-painting medium, including source IDs 1000–1009. They are **painting source candidates**, not approved images.
- 81 identify `Collection = Prints and Drawings`, excluded from this painting wave.
- In the ten painting candidates, the IIIF manifest's per-image annotation `body.rights` is absent, even though the entire manifest declares CC0. The current fail-closed adapter requires two media-rights attestations; **0 accepted for reuse** pending a deliberate resolution of whether the museum's manifest-level rights unambiguously cover each original image. Do not silently force a YES or treat metadata CC0 as permission for photos.
- The live IIIF image host found in painting manifests is `images.collections.yale.edu`; no remote image was downloaded, cached, rehosted, bundled, or distributed in this source-only run.

## Next release gate
- Confirm directly from Yale's official public-domain image policy and per-manifest semantics that an explicit top-level IIIF CC0 statement is sufficient for all image canvases; resolve any contrary rights via per-canvas metadata before media reuse.
- Then collect paintings in non-overlapping 100-ID waves using the official OAI resumption token, verify all individual IIIF manifests and real image bytes, stable IDs, catalog de-duplication, 6-locale factual text, Flutter assets and tests. Do not assume OAI native ID implies a Painting.
- Never put speculative rights-qualified images into an APK; only source-evidenced real pixels.

**Current result:** 100 true native source IDs; 91 real manifests; 10 paintings screened; **0 newly admitted gallery paintings**. No external API costs or user data.
