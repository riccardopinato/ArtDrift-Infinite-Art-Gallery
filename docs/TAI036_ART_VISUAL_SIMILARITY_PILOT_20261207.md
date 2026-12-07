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

## Broader painting cohort — real Linux E3 evidence

- The pinned original model was exercised on **all 72** bundled AIC
  public-domain-flagged paintings (not all galleries or museums).
- [72-artwork Linux CPU execution PASS](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/47723565240).
- 72/72 on brightness +7% and 72/72 on center-crop 84% were correct at
  Recall@1. These are transformations of the *same* original paintings.
- 25 eligible paintings across five repeatedly represented artists: first
  different-painting neighbor had matching artist in **40%** of queries,
  same artist present within top five in **68%**; uniform random first-place
  artist baseline for this exact cohort was **9.46%**. The baseline uses
  real artist frequencies; this metric is only a weak metadata proxy.
- Median model-only inference on hosted Linux was **1.567 ms**, excluding
  model initialization, JPEG/WebP decode, network, indexing and UI costs.
- The CI now requires transformed-painting Recall@1/@5 >= 0.95 and
  ≥69/72 positives above the hardest same-cohort negative. These are
  **fixture regression thresholds**, not promotion/release criteria.
- For human visual evaluation, CI generates a **metadata-only**
  `review_candidates.csv` with 216 rows (72 paintings × nearest three
  other paintings), retaining an explicit `UNREVIEWED` status and empty
  visual rating/reviewer/evidence fields. Human ratings are not inferred.
- No derived index is shipped and the app still has no «Opere simili» UI.

## Android architecture and licensing reconnaissance

Google AI Edge documents its Android MediaPipe Image Embedder API
(`com.google.mediapipe:tasks-vision`), Java `ImageEmbedder`, normalized
embeddings and on-device inference:
https://developers.google.com/edge/mediapipe/solutions/vision/image_embedder

For this app there are TWO distinct architectural choices, neither yet
released:

A. **Precomputed on-device lookup**: run the verified model in an
   offline research environment against individually approved museum
   images; ship only a reviewed, rights-cleared compact neighbor index.
   This avoids model/runtime installation in the APK and is suitable
   for a static/art-historical library, but cannot embed new images
   dynamically. Estimate: 1,024 float32 coordinates ≈ 4,096 bytes per
   artwork, or ≈18.4 MB raw at 4,500 artworks, before metadata and
   compression. Prefer human-reviewed Top-K identity pairs if rankings
   alone are needed, rather than bundling all vectors.

B. **On-device inference**: bundle/load the exact pinned 4,117,670-byte
   model and MediaPipe Tasks native runtime via Android integration.
   This supports arbitrary images only when the app has a legitimate
   feature requiring it. Requires ARM64 physical evidence, model/runtime
   sizing, threading and memory profiling, Android security, 16 KB
   compatibility and consent/privacy review before enablement.

**License investigation, not clearance:** an independent LiteRT
Community Hugging Face model card identifies the byte-identical model
and reports an Apache-2.0 SPDX license from embedded TFLite metadata:
https://huggingface.co/litert-community/MediaPipe-ImageEmbedder-MobileNet-V3-Small
This is useful evidence but does NOT independently approve original
Google artifact redistribution, NOTICE requirements, derivative-index
rights or distinct museum image rights. The registry status remains
`commercial redistribution HOLD` until exact model metadata and
all distribution obligations are reviewed and recorded. No legal
certification is implied.

### Explicit next gates

1. Human review of candidate pairs on image content, composition,
   color/style and misleading matches; use `review_candidates.csv`.
2. Multimuseum, multi-style benchmark with source/derivative rights and
   representative positive/negative labels, not just 72 AIC originals.
3. Pick one consumer architecture and measure its true packaged cost.
4. Only after legal/product/device gates, enable localized UI and
   seek E4/E5 promotion. Keep PR Draft until then.
