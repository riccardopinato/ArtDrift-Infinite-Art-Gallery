# Art Drift — Qwen 100 pilot: failed-draft repair / semantic preflight

Date: 2026-11-30. Scope: **ART_ONLY**. Source-of-truth factory baseline:
`16325e4eb1d4115e6c8e2f855d6e5d95ddc740d1`.

## Actual first-pass evidence (do not confuse with publication)

- First real inference: GitHub Actions [run 46330547498](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/46330547498), CPU Ollama `qwen3:4b`.
- Four completed 25-artwork shards, 100 original source-native IDs; 600 expected locale passages.
- Published artifact: `artdrift-qwen-100-merged-evidence`, artifact ID **15339226929**.
- Report: **100/100 inferred**, **51 REVIEW_PENDING**, **49 HOLD**, **0 NOT_RUN**, **0 STALE**, 52,225 total reported output tokens, mean 55,622 ms/inference.
- No edits to Flutter app, Drift Core, metadata catalog or original images. **0 approved for app publication**.

### Root causes of 49 automated HOLDs

Flags can overlap within one artwork. Counts below are flags, **not counts of artworks**:

- CLASSIFICATION_SOURCE_MISMATCH: **16**.
- INCOMPLETE_LOCALES: **7**, MALFORMED_LOCALE_en: **4**, INVALID_TOP_LEVEL_SCHEMA: **1**.
- IDENTICAL_TRANSLATION_pt_short: **11**, IDENTICAL_TRANSLATION_de_short: **7**, other duplicate locale field flags also occur.
- UNSUPPORTED_NUMBER_fr_short: **10**, UNSUPPORTED_NUMBER_en_detail: **8**, other unsupported-number flags also occur.
- BAD_LENGTH_en_short: **5**, plus other locale length violations.

Museum distribution of blocked artworks: Rijksmuseum **14/16**, AIC **9/17**, Cleveland **8/17**, Met **8/17**, Smithsonian **6/16**, NGA **4/17**.

**Important source limitation:** Rijksmuseum metadata in this 100-work sample often lists title, painter and a date range but no medium, technique, origin or subject. The prompt cannot fill these empty fields using presumed painting materials, unsupported visual details, biographical narratives or external knowledge. The title may contain a historical person's lifespan, which **is not the artwork creation date**.

The first-pass model also produced language errors within some structurally passing texts. A passing schema/lint **is not a historical or linguistic certification**, and none of the 51 currently passing drafts is automatically accepted for display.

## Second-pass pipeline

The next one-shot workflow, `artdrift-qwen-repair-49.yml`:

1. Downloads the **real** merged 100-record artifact from the exact first-pass run, with source fingerprint and Qwen prompt SHA validation.
2. Stops if the input does not match exactly **49 HOLD + 51 REVIEW_PENDING**.
3. Preserves the original 51 passing records; it attempts to regenerate **only** the 49 failed records, across four 25-record matrix partitions. Every attempt is attributed to the original source key and retains original Qwen provenance.
4. Forces classification and medium to the verbatim museum metadata after Qwen generation; no model may invent a known/unknown medium.
5. Applies the original strict schema/locale/number/length checks. A failed repair can be retried. If still structurally invalid, a very brief *deterministic metadata-only source template* (NOT Qwen output) is used and marked `SOURCE_METADATA_TEMPLATE_NOT_QWEN` in the evidence. Such templates preserve titles, names, date strings and museum metadata verbatim; they are not a license to publish.
6. Reassembles the 100 records; produces `repair_summary.json`, `report.json`, `semantic_qa_input.json` and per-artwork provenance. Pulls the **existing, centrally pinned** App Factory Core `reference_engines/semantic_qa/semantic_qa.py` at commit `16325e4eb1d4115e6c8e2f855d6e5d95ddc740d1`. Runs it in **OFFLINE** mode, 100 records x 5 comparison languages = 500 conservative checks, without calling paid AI APIs. Original English is an unverified Qwen pivot, not verified historical source.
7. Leaves publication blocked until independent semantic review, accurate source-to-draft fact checks, UI integration testing and explicit release approval.

### Reporting contract

- `QWEN_REGENERATED`: a second-pass Qwen model response survived structural checks; metadata classification force-copied from museum truth.
- `SOURCE_METADATA_TEMPLATE_NOT_QWEN`: deterministic localized connective text with verbatim source attributes; no model claim.
- `QWEN_ORIGINAL_PRESERVED`: an original model draft with no first-pass automatic lint flags; **not approved**.
- `automated_hold=0` means only that the automated gates now pass; it is **not** a source verification, legal clearance, or semantically validated translation.
- A defect in the recovery process must leave a durable GitHub Actions artifact and **must not** silently overwrite the original generated result.
