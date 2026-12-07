# TAI-036 — Art Drift visual similarity pilot (ART_ONLY)

Status: **SOURCE IMPLEMENTED (index builder + offline ranking only)**.
**Not E4, E5, Android integrated, UI exposed, image-rights approved or Play ready.**

## Scope and source identity

- Model registry: `riccardopinato/App-Factory-AI-Models/models/TAI-036.md`.
- Model: official MediaPipe MobileNetV3-Small float32 Image Embedder;
  4,117,670-byte original checkpoint, SHA-256
  `bbbb4c51a55a53905af1daec995ca1aae355046f8839bb8c9f5ce9271394bc40`.
- Output: 1,024-dimensional image embedding, cosine nearest-neighbor ranking.
- Never conflate this image embedding with Art Drift's existing hash-based *text* semantic search, INT8 classifier TAI-003 or artist attribution.
- All source identities remain `Artwork.catalogKey`; catalog order, artwork IDs,
  viewport/camera, the Drift Core package, and GalleryDrift remain unchanged.
- No network, images, user data or model weights are bundled by this pilot.

## Local preparation (manually, after model/image rights verification)

1. Use the existing TinyAI canonical `scripts.prepare_e3_app_pack`
   command for `TAI-036` in App-Factory-AI-Models, or obtain the *identical*
   official model and verify its pinned SHA-256. Do not copy model weights into Git.
2. Install a supported MediaPipe Tasks Python runtime in an isolated local
   environment and confirm its version against the E3 evidence.
3. Build a local JSON manifest, with *real*, independently reviewed per-image
   rights flags. Example (placeholder references are NOT approvals):

```json
{
  "schema_version": 1,
  "items": [
    {
      "catalog_key": "aic:1234",
      "local_image": "aic_1234.webp",
      "commercially_approved": true,
      "provenance_verified": true,
      "worldwide_distribution_reviewed": true,
      "rights_review_reference": "LINK-TO-ACTUAL-PER-IMAGE-REVIEW"
    }
  ]
}
```

4. Generate the **unshipped** index outside the application assets:

```bash
python3 tools/tai036_build_art_index.py \
  --model /local/private/model.tflite \
  --manifest /local/private/approved_artwork_manifest.json \
  --image-root /local/private/art-images \
  --output /local/private/art_tai036_embeddings_v1.json
```

5. Independently validate the vector count, nearest-neighbor relevance on
   paintings, false-positive/hard-negative behavior, duplicate source keys,
   model license and commercial redistribution of any derivative embeddings.
   Never assume E3 photo-fixture results predict art retrieval performance.

## Consumption contract

`ArtVisualSimilarityIndex.fromJson(rawJson)` validates:
schema, model ID, exact original model SHA-256, 1,024 finite numbers per
vector, no zero norms, stable source keys and a bounded index size.
`findSimilar(artwork, catalog, imageAvailable: ...)` excludes the source,
non-displayable works, unavailable images and unindexed items. It does not
mutate the catalog or grant image rights.

**There is currently no asset loader, runtime inference, UI button or
automatic catalog-wide precomputation.** Until a validated rights-cleared
index is explicitly admitted in a later PR, the existing application stays
unchanged for users. This is intentionally a fail-closed pilot.

## Gates before shipping a feature

- Model/checkpoint license, inference/runtime SDK and rights to distribute
  derived features: explicit legal review.
- Representative paintings from more than one museum, separated benchmark
  set, recall@K, false positives and hard negatives.
- Memory, index storage overhead (raw float32: 4,096 bytes per painting before
  JSON or compression), Android ARM64 performance and app release size.
- Android physical runtime proof and 16 KB compatibility where relevant.
- UX decision on similar artworks entry point and localized strings.
- Tests of existing canvas, favorites, rights HOLD, privacy and cross-app
  isolation; no synchronization of user photos.
- E4/E5 promotion only with corresponding evidence; do not merge on a green
  unit test alone.

App Factory baseline read at Core main
`814302aedbe1c2de8b7890b7a901ecb7211ef47e` (CURRENT master v27,
Golden Index v31). Art Drift main base
`1c5d178992db99df59715461cae994cdd30b15df`.

## Real paintings lab benchmark — 7 December 2026

A real E3-level, research-only Linux CPU workflow ran against 24 existing
AIC painting thumbnails sourced from the Art Drift repository (24 distinct
source IDs, 48 transformed-image queries):

- [Exact model/fixture CI PASS](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/47721826844).
- Official checkpoint SHA-256 verified; MediaPipe Tasks 0.10.21.
- Brightness +7%: Recall@1 = 1.0; Recall@5 = 1.0; 24/24 transformed
  queries ranked the matching source above the most similar *other* source.
- 84% center crop re-expanded: Recall@1 = 1.0; Recall@5 = 1.0;
  same-source ranked above hardest other source on 24/24 queries.
- CPU inference time on hosted Linux runner, **not Android**: median 1.2 ms,
  maximum 2.132 ms, excluding decoding/preprocessing and indexing overhead.
- Research result: **SOURCE-FIXTURE PASS / E3 scope only**. It does NOT prove
  different artworks are meaningfully similar, retrieval quality at catalog
  scale, availability of redistribution rights, actual UI usage or phone E4.

The workflow publishes only its JSON metrics; the model and derived images
are never uploaded. Later versions of the script also emit *unverified*
cross-painting nearest-neighbor candidates for separate manual visual review.
Those candidate pairs are not labeled ground truth or promotion evidence.
