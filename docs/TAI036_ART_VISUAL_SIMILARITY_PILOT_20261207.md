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

## All 216 candidate pairs: independent evidence and authorization gates

**Status: 216 METADATA-SCREENED, 0 HUMAN-VISUALLY-APPROVED,
0 LICENSE/RIGHTS-APPROVED, 0 RELEASED.**

Source-bound research ledger:
`research/tai036/TAI036_216_PAIR_METADATA_SCREEN_20261207.csv`.

- 216 distinct directed nearest-neighbor pairs from the exact real TAI-036
  72-painting E3 workflow, three candidates per painting.
- 20 pairs share the same named artist, 19 have overlapping
  nontrivial title tokens; 7 satisfy both conditions. Union: **32**
  have at least one of these documentary signals, **184** have neither.
- These metadata conditions are *not* pixel inspection, and artistic
  similarity may legitimately cross both creator and depicted subject.
  Conversely, the same artist may paint unrelated subjects. Therefore
  **no pair is automatically marked visually approved**.
- The independent pixel QA script `scripts/tai036_pixel_pair_audit.py`
  reads the real, already-bundled 72 WebPs and annotates **all 216**
  relationships using 64-bin RGB color histogram cosine and grayscale
  gradient dHash similarity. These descriptive measures are not
  substitutes for human inspection.
- Research outputs from the dedicated CI are
  `report.json`, `review_candidates.csv`,
  `pixel_pair_audit.json`. All 216 rows remain `HOLD`.
  No model binary or image bytes are re-uploaded in the artifacts.

**Review protocol** for human/curator adjudication: compare the original
source and each suggestion visually; record subject/iconography,
composition, palette, brushwork, misleading-portrait/landscape matches,
and whether a curator would defend that recommendation. Use
`STRONG`, `ACCEPTABLE` or `REJECT` per pair, plus the independent
reviewer name and evidence URL. Every one of the 216 pairs must have
an explicit review result before an authorized compact index is built.
Never infer such a decision from cosine, metadata agreement or dHash.

### Compact index builder — present but fail closed

`tools/tai036_build_approved_neighbors.py` accepts four independent
inputs: immutable 216-pair research screening CSV, human-adjudicated
216-pair review CSV, separately documented model/derived-index license
clearance JSON and per-artwork provenance/commercial/derived-rights
JSON. It rejects missing entries, undocumented approval, changed model
hash, unreviewed pairs, spoofed scores, missing per-image evidence and
license HOLD. It emits only approved `sourceKey → [[targetKey,
quantizedCosine]]` links and SHA-256 fingerprints of all four ledgers.

**No authorized index file has been produced** because no corresponding
complete human-review and legal-rights ledgers exist. Testing this
generator with synthetic approvals is NOT source approval.

`ArtApprovedVisualNeighborIndex` is a compact Dart consumer that
validates this output contract. It is **off by default** behind
`ARTDRIFT_ENABLE_TAI036_SIMILAR`; no shipped JSON asset or UI trigger
has been added.

The model checkpoint is pinned. The MediaPipe SDK's Apache-2.0
repository license is not automatically equivalent to a provenance/
distribution license for the original externally hosted model weights.
Do not declare a positive clearance without an explicit pinned
source-level review. Likewise, AIC's public-domain artwork metadata
does not by itself clear every bitmap-derived feature for publication.

**Product decision:** keep PR #138 as Draft. Only ART_ONLY files change;
canvas/GalleryDrift/shared Drift Core are untouched.

## Image-aware first-pass triage of all 216 pairs (7 December 2026)

A ChatGPT assistant inspected the **actual source-bundled WebP thumbnail
images for the 72 AIC artworks** using the connected GitHub repository
files as the image inputs, compared the 216 directional candidates in the
research CSV, and recorded a provisional **assistant-only, thumbnail-scale**
qualitative screening:

| Provisional tier | Pairs | Meaning |
|---|---:|---|
| `PROMISING` | 29 | Obvious related subject, composition, motif or painterly treatment at small size; prioritize independent curator verification |
| `POSSIBLE` | 92 | Some link in topic, palette or composition, but uncertain or not persuasive at small size |
| `EXCLUDE_CANDIDATE` | 95 | Weak/misleading similarity; do not suggest pending independent re-evaluation |
| TOTAL | 216 | Three ranked candidates for each of 72 source works |

Evidence file:
`research/tai036/TAI036_216_ASSISTANT_THUMBNAIL_TRIAGE_20261207.csv`.
It preserves the exact original generated scores/identities and all 216
rows. Each row has a brief **assistant preliminary** image-based basis,
while `independent_visual_review=NOT_DONE`,
`model_license=HOLD`, `artwork_rights=HOLD` and
`release_decision=HOLD`.

Specific observable examples:
- Strong: Monet `aic:103139` *Waterloo Bridge, Gray Weather* ↔
  `aic:20701` *Waterloo Bridge, Sunlight Effect*: same painted bridge
  motif, atmospheric handling, related series.
- Strong: Monet `aic:100191` *Stack of Wheat (Thaw, Sunset)* ↔
  `aic:81545` *Stacks of Wheat (Sunset, Snow Effect)*: same haystack
  motifs and late-day treatment.
- Strong: `aic:111623` *A Clump of Trees* ↔ `aic:94127`
  *Crossing the Ford*: comparable prominent trees and pastoral
  composition. They are by different artists; validate with larger images.
- Weak: `aic:111649` *Abraham's Sacrifice of Isaac* →
  `aic:27992` *A Sunday on La Grande Jatte*: Biblical action and
  pointillist park composition have no defensible close visual affinity.
- Weak: `aic:110776` *Théodore Géricault on His Deathbed* →
  `aic:4749` *Mrs. George Swinton*: deathbed close-up versus a full-
  length formal portrait.

**Caution:** this screening is made from the small bundled
thumbnails, not multi-resolution art-historical judgment. It is not
an independent curator review or legal review, does not certify paint
attribution/semantic relevance, and **cannot be used as approval input**
to `tai036_build_approved_neighbors.py`. The latter requires a
separate reviewed CSV and separately documented rights. None of the
29 promising suggestions is automatically cleared for distribution.

Next implementation boundary: have a person inspect these 29 first,
then the 92 ambiguous cases, at larger resolution where lawful.
Do not promote `PROMISING` to `APPROVE` automatically. The 95
`EXCLUDE_CANDIDATE` rows remain independently reversible but are
excluded from the provisional shortlist.

The app consumer remains release-disabled. No generated model weights,
index assets, user image access or production UI have been added.

## Original higher-resolution source and licensing research — 7 Dec 2026

The 29 directional promising links cover **29 distinct AIC catalog items**.
For each item the research code resolves an original museum `image_id` and
the official IIIF `/full/843,/0/default.jpg` rendering.

**Primary sources:**
- AIC API [official documentation](https://api.artic.edu/docs/):
  recommends `843,` IIIF downloads, use `is_public_domain` to distinguish
  open-access works, and asks automated consumers to throttle requests to
  one per second. It expressly defers copyright interpretation to
  [Image Licensing](https://www.artic.edu/image-licensing) and
  [Terms](https://www.artic.edu/terms).
- [Google MediaPipe Image Embedder](https://developers.google.com/edge/mediapipe/solutions/vision/image_embedder)
  describes use of the MobileNetV3-small checkpoint, not a bespoke
  redistributable Art Drift weight license.
- The [LiteRT community-hosted model card](https://huggingface.co/litert-community/MediaPipe-ImageEmbedder-MobileNet-V3-Small)
  reports an Apache-2.0 string in the TFLite metadata. This is
  supportive but insufficient alone to certify original binary
  provenance, attached notices and commercial-derived-index rights.

**Real observed external gate:** GitHub runner
[run 47728741055](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/47728741055)
retrieved the official model and the first official AIC artwork metadata
record, then hit **HTTP 403 on the first direct high-resolution IIIF
image request**. This is `BLOCKED_EXTERNAL_SOURCE`, not a passed
image comparison and not evidence that the AIC image is prohibited
for all users. Do not mask headers, route through unofficial mirrors
or claim 29 high-res pairs were inspected.

**Separated verification paths**:
1. `scripts/tai036_aic_rights_ledger.py` independently checks
   exact id/title/image UUID/`is_public_domain=true` against AIC's
   live official API for all **29 distinct images**; exports only
   documentary JSON of official sources, not a redistribution license.
2. `scripts/tai036_aic_highres_verify.py` attempts to download
   each official 843px image in a throttled, rights-scoped research run
   and, if successful, verifies dimensions, source hash and TAI-036
   cross-image embedding. **No PASS until 29/29 actually retrieved.**
   The external-fetch CI step records blocked outcome separately so
   ordinary Flutter source/build validation can remain separately green.
3. `scripts/tai036_highres_review_board.py` creates a browsable 29-pair
   side-by-side 843px comparison sheet linking directly to AIC. Actual
   image rendering depends on the viewer's legitimate direct access.
   Nothing in the sheet auto-approves rights or visually reviews pairs.

**Evidence needed to activate feature:** successful and lawful
image access or legally approved local source images, human review of
the 29 rendered comparisons, exact model license and notice ledger,
per-artwork open-access/derived-index rights evidence, an authorized
compact index and physical Android acceptance. All remain separate
from E3 source and CI truth. Until these gates, the 29-link research
shortlist stays non-releasable and the Dart consumer disabled.

## Outcome after current official-source verification

The evidence shows a split result:
- **Official source/rights metadata**: 29/29 AIC records matched by ID,
  title, original image UUID, `is_public_domain=true`, and painting type,
  in exact source [GitHub Actions run 47728995355](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/47728995355).
- **843px source bytes**: HTTP 403 from the official image host when
  GitHub Actions requested the first image. No successful full-resolution
  review or model re-embedding can be claimed. The separate CI stage marks
  this as a `BLOCKED` gate even when code/metadata tests pass.
- **Model license**: the independent LiteRT Community card reports embedded
  Apache-2.0 metadata. A verified publisher-issued license and notice ledger
  for the byte-pinned original model, and the legal treatment of derived
  indexes in the target commercial distribution, remain unresolved.
- **Image rights**: the museum marks all 29 source artworks public domain,
  recommends the `is_public_domain` filter, and permits hotlinking in API
  documentation, but defers legal responsibility to the museum's Image
  Licensing and Terms pages. A per-image source ledger is not itself a
  signed commercial license review.

A new **29-only** admission path avoids incorrectly demanding
independent human adjudication of all 216 original suggestions:
`tools/tai036_build_approved_shortlist29.py`. It requires all 29
source-grounded high-resolution human review rows, the verified official
843px source audit, the AIC 29-record provenance ledger, original model
license/notice approval and individual image/derived-index commercial
rights ledgers. **All 187 non-shortlisted candidates remain excluded
by construction.** The Dart consumer accepts the 29-row type only
with seven SHA-256 evidence fingerprints and stays disabled by default.

No authorized index exists while any gate remains HOLD/BLOCKED.
Do not infer that a successful synthetic test indicates real-world
publication authorization.

## Experimental ART_ONLY UI integration (7 December 2026)

**SOURCE_IMPLEMENTED / RELEASE_DISABLED.** The app's existing artwork
detail now has an optional, explicitly labeled `Opere simili ·
sperimentale` action. It opens a scrollable, source-bound suggestion
sheet with existing bundled AIC artwork thumbnails, artwork title and
artist. Selecting a suggestion uses the established `ArtworkDetail`
navigation; no canvas math, camera coordinates, museum search, favorites,
or common Drift Core behavior is changed.

The research mapping lives in
`lib/services/art_similar_research.dart` and is a source-exact,
static Dart representation of
`research/tai036/TAI036_SHORTLIST_29_RESEARCH_ONLY.json`.
It has 29 directed relationships across 21 origins, 20 distinct
unordered pairs, and no vectors, weights, images or new permissions.
Preview and public-domain checks reject unavailable/other-museum items.

The action and sheet are disabled in ordinary Android/Web builds by
the compile-time flag, **default false**:

```dart
const bool.fromEnvironment(
  'ARTDRIFT_ENABLE_TAI036_RESEARCH', defaultValue: false)
```

Optional private proof command (development only):
```sh
flutter test --dart-define=ARTDRIFT_ENABLE_TAI036_RESEARCH=true test/art_similar_research_opt_in_test.dart
# To manually preview in a non-public development build ONLY:
flutter run --dart-define=ARTDRIFT_ENABLE_TAI036_RESEARCH=true
```

The standard Android CI `flutter test`, analyze, and ARM64
`flutter build apk --release` NEVER set the opt-in flag; a second
isolated test step uses it only for opt-in logic. UI strings explicitly
identify experimental/uncertified recommendations in all six app
languages. No public APK enables the feature through this PR.

**Not authorized for Play or public distribution.** The private
development flag is not an art rights/model-license authorization and
must not be enabled on distributed packages. Official 29/29 AIC API
public-domain records passed; IIIF 843px source download got HTTP 403
on the runner. Therefore high-resolution visual reviews, model
license/NOTICE proof, derived-image rights, authorized compact index
and exact-artifact physical mobile acceptance remain separate HOLD
gates. Approved-index parser remains distinct from this experimental
research sheet. Keep PR Draft until those gates are independently met.
