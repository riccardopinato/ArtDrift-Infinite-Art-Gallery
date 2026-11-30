# Art Drift — Qwen editorial pilot, 100 artworks / 6 museums

Status: **SOURCE SAMPLE IMPLEMENTED — LOCAL MODEL NOT EXECUTED — NO APP INTEGRATION**  
Scope: **ART_ONLY** (not Drift Core, not Gallery Drift).  
Factory baseline: `16325e4eb1d4115e6c8e2f855d6e5d95ddc740d1` (Master v27, Golden Index v31).  
Art Drift `main` inventory pin: `39104da720c3a692d39d59e5be285cb3f3ac429f`.

## Dataset and provenance

The immutable pilot snapshot is [`data/qwen_pilot/pilot_100.json`](../data/qwen_pilot/pilot_100.json). All 100 source-native keys are disjoint, carry canonical original metadata, source catalog path, official provenance/rights links where present, and point to a real existing local WebP (verified at execution, not assumed from the URL).

| Museum (existing source) | Selected |
| --- | ---: |
| Art Institute of Chicago (`aic`) | 17 |
| Cleveland Museum of Art (`cleveland`) | 17 |
| The Metropolitan Museum of Art (`met`) | 17 |
| National Gallery of Art (`nga`) | 17 |
| Rijksmuseum (`rijks`) | 16 |
| Smithsonian American Art Museum (`smithsonian`) | 16 |
| **Total** | **100** |

The frozen source fields come solely from `assets/gallery/catalog.json` and `assets/museums/catalog.json`. The selection uses deterministic FNV-1a v1 ranking of existing catalog IDs; no source files, art content, museum counts, or licenses are mutated. This pilot **does not independently certify** artwork copyright, reproduction rights, image attribution, public-domain status or current network accessibility. A catalogue flag is evidence, not a legal clearance.

Some records lack medium, technique, origin or subject taxonomy. Qwen must not fill these gaps by guessing. Classification is limited to the exact source `artwork_type_title` and `medium_display` fields. Missing fields are left empty rather than invented. Six supported editorial locales are `it`, `en`, `fr`, `es`, `de`, `pt`.

## Local-only architecture

```text
100 pinned source records + existing offline WebPs
      | compare current catalog identity and metadata, fail closed
      v
Source-grounded prompt with explicit six-locale JSON schema
      | Ollama on 127.0.0.1 only; local Qwen weights already installed
      v
One isolated JSON draft per source key + time/token metrics
      | schema, classification, source-number, language completeness checks
      v
REVIEW_PENDING / HOLD (never auto-published)
      | factual/editorial sampling + 6-language semantic review
      v
Independent human/AI editorial decision log + final report
      | later, separately reviewed consumer PR
      v
Giro del mondo / artwork detail (not part of this pilot PR)
```

No external inference providers, paid APIs, account sign-in, secrets, auto-model downloads, cloud storage, Flutter changes or remote writes. The dedicated GitHub Action only validates the source and produces a **no-inference** report. It does NOT run Ollama. Generated record files remain local build artefacts and must not be committed to `main` or displayed in the app until a separate reviewed integration.

## Run locally (Windows / WSL / Linux)

Use Python 3.12+ and a checkout of this branch. Before invoking a model:

```powershell
python tools/artdrift_qwen_pilot.py inspect
python -m unittest discover -s tools -p "test_artdrift_qwen_pilot.py" -v
python tools/artdrift_qwen_pilot.py report
```

Optional, **only on a machine that has local Ollama and a deliberately installed Qwen model**: install the desired exact model using Ollama's official instructions (for example `qwen3:4b`) and start the local server. Pulling model weights is an explicit user/operator setup operation; this code never installs or pulls a model.

```powershell
python tools/artdrift_qwen_pilot.py generate --model qwen3:4b --limit 3
python tools/artdrift_qwen_pilot.py generate --model qwen3:4b --limit 100
python tools/artdrift_qwen_pilot.py report
```

The first invocation can be used as a 3-record smoke test; the full one resumes completed records by source fingerprint + model + prompt version, avoiding repeated inference. Default per-record timeout is 240 seconds; no hidden cloud fallback. The generated files are in `build/artdrift-qwen-pilot/records/`. Check model licensing, precise local tag/digest, disk/RAM/VRAM requirements, host safety, and source image reuse before commercial adoption.

For reviewer decisions, provide an **explicit** JSON array in a local path, e.g.:

```json
[
  {"source_key": "aic:100191", "decision": "HOLD", "reason": "review pending"}
]
```

Use a source key **actually present in the pinned manifest**; the example merely illustrates the format. Then run:

```powershell
python tools/artdrift_qwen_pilot.py report --decisions path/to/reviewer_decisions.json
```

## Shared Semantic QA Engine — no duplicated implementation

After local generation, export the thin Art Drift adapter dataset:

```powershell
python tools/artdrift_qwen_pilot.py export-semantic
```

This produces `build/artdrift-qwen-pilot/semantic_qa_input.json` with 1 record per complete generated source ID and five independent target locales per English draft: `it`, `fr`, `es`, `de`, `pt`. The English text is explicitly marked as an **unverified model-generated pivot**, never as authoritative primary museum metadata. The 100-record output would contain 500 comparison tasks if all 100 drafts pass structural lint.

Use the existing **single shared** implementation from `riccardopinato/App-Factory-Core` at pinned SHA `16325e4eb1d4115e6c8e2f855d6e5d95ddc740d1` (file `reference_engines/semantic_qa/semantic_qa.py`, v1.0.2). Do **not** copy its source into Art Drift. From a separate checkout of that exact Core commit, call:

```powershell
python path/to/App-Factory-Core/reference_engines/semantic_qa/semantic_qa.py --input build/artdrift-qwen-pilot/semantic_qa_input.json --report build/artdrift-qwen-pilot/semantic_qa_report.json --provider offline --workers 4 --batch-size 100
```

This performs only deterministic `OFFLINE_ONLY` preflight; it does not certify translation meaning. The Core engine's optional paid remote mode is **not part of this pilot** and must not be enabled without a separate explicit authorization. The Qwen producer remains an Art-only adapter; future model and prompt benchmarking may reuse this schema and the same central semantic QA component without duplicating implementation.

## GitHub Actions — full 100-record CPU inference run (explicit user request, 2026-11-30)

The manual source-only workflow `artdrift-qwen-pilot.yml` remains a no-inference evidence gate. A **separate, one-time** `artdrift-qwen-inference-100.yml` invokes local Ollama on four GitHub-hosted Ubuntu runners with the official `qwen3:4b` model tag. **This uses GitHub Actions runner resources and downloads open model weights from Ollama; it does not call any billable LLM API.** GitHub may impose runner-time / concurrent-job / public-repository usage policy limits; a started run does not guarantee completion.

- Four independent, non-overlapping shards of 25 original source-native IDs.
- The model generates the six locale drafts as one strict JSON response per artwork.
- Source fingerprint and prompt hashes are preserved in each record.
- Each item is retried once on inference errors, then reported as an error (never replaced by fake text).
- Per-shard artifacts survive a job-level error; final aggregate rejects missing/duplicate source keys and reports actual success/HOLD/missing counts.
- `semantic_qa_input.json` is emitted from strictly valid drafts only; the engine's *offline* semantic preflight can be run later without any model/API charges. `REVIEW_PENDING` does not mean accepted.
- No changes to app `main`, image rights status, artwork geometry or gallery camera.
- The one-time workflow is branch-pinned and path-gated on its own creation to avoid accidental recurrent inference for unrelated pushes.

Look under the GitHub Actions run called **Art Drift Qwen 100 — ACTUAL CPU inference** for shard and aggregate artifacts. These results are an experiment, not publication-approved copy.

## Acceptance and evidence separation

| Metric | Measurement |
| --- | --- |
| Source coverage | Exactly 100 records, 6 distinct museum sources, 100 verified local previews; snapshot checked against current catalog |
| Classification correctness | Literal equality with museum catalog type and medium; semantic/style classification beyond source is not certified |
| Six-locale completeness | Full JSON schema, six locale entries per artwork; source numbers and duplicate language texts linted |
| Factual quality | Explicit inspection against original museum source; unsupported historical claims → HOLD |
| Translation coherence | Editorial semantic review of subjects, negations, artist identity, dates, and medium in all six languages; deterministic lint alone is **OFFLINE_ONLY**, not semantic QA |
| Throughput | Per-record wall time, mean, tokens reported by the model provider; report records missing metrics as unavailable |
| RAM/VRAM | Report Ollama model residency (when available), with limitations; no peak whole-system usage inferred from that figure |
| Rejection rate | Only from actual recorded review decisions; never equate automatic HOLD with reviewer rejection |
| Cost | No fee-bearing inference; equipment/electricity/disk are not assumed free |
| Content delivery | No automatic copy to runtime catalogs, Play publishing or Cloudflare writes |

**Promotion conditions:** 100/100 drafts structurally complete in all six locales, factual and translation review performed, HOLDs resolved or individually excluded, repeatable model/timing evidence, source/rights references preserved, and separately reviewed app integration with its normal exact-head CI and device QA. The initial benchmark does not guarantee any of these results.

**PR #129 relationship:** Giro del mondo remains a draft feature on its own branch with independent camera, image-backed balancing and its own UI/physical gate. This Qwen work is a separate art-only editorial producer; it does not touch the World Tour branch, Drift Core or Gallery Drift. A future consumer PR may attach **reviewed** descriptions to source keys only after reconciliation against whichever World Tour implementation is merged. Adding museum candidates for the 50-museum target remains a separate image-and-license workflow.

## CI baseline meaning

The `artdrift-qwen-pilot.yml` workflow runs offline preflight and outputs `inventory.json`, `report.json`, and `metrics.csv`. A GREEN preflight proves only the source snapshot, local file references and harness tests—not Qwen inference, translation quality, museum rights, Android runtime or final content admission.
