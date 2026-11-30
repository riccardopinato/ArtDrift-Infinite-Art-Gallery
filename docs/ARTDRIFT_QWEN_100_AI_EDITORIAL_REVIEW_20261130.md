# Art Drift — 100 artworks / 600 locale entries, source-grounded AI editorial review

**Status:** 100/100 source-bound AI factual captions and 600/600 locale entries imported into the dedicated PR branch; ready for exact-head CI and merge, not a professional/historical/rights certification.  
**Date:** 2026-11-30. **App scope:** ART_ONLY. **Factory baseline:** `16325e4eb1d4115e6c8e2f855d6e5d95ddc740d1`.  
**Original generation:** [GitHub Actions 46330547498](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/46330547498).  
**Corrective generation:** [GitHub Actions 46336035534](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/46336035534).  
**Final provenance:** `docs/evidence/ARTDRIFT_QWEN_100_AI_EDITORIAL_EVIDENCE_20261130.json` (created from the actual source manifest plus the final repair artifact).

## Reason original Qwen descriptions were not approved as written

Preflight only checked schema, literal classification, source-numeric anchors, and six-locale completeness. It **did not detect** hallucinations, mistranslations or misinterpreted subject matter. Inspecting the actual final 100-record artifact showed material errors, including:

- `aic:110776`: Italian invented a place of creation ("in Italia") absent from source. Another language mangled Théodore Géricault.
- `aic:111632`: Italian misspelled the artist's name; donor/collection timing was distorted.
- `cleveland:108541`: language quality errors in Italian and a false change of El Greco's nationality in Portuguese.
- `smithsonian:302009916`: bizarre "muscolatura" description and unsupported interpretation of the title; low-quality multilingual wording.
- `smithsonian:72732465`: "Orafo" rather than painting and speculative mistranslation of the cultural subject.
- `smithsonian:392375103`: asserted the work had been *created for* the Smithsonian, not substantiated by the canonical source.
- Original "51 PASS" from structural lint **were not equivalent** to content approval. The previous repair made 49 further records schema-valid (17 regenerated Qwen and 32 transparent source templates), but did not solve the semantic/content risk.

Consequently, a blanket "approve the 100 Qwen-generated narratives" would be false. **None of the original Qwen prose is represented as independently fact checked or safe to ship verbatim.**

## Exact scope of the accepted replacement

All 100 captions are now **re-authored deterministically** from the original catalogue's source-record fields and verified against the canonical local museum snapshots. Each locale's output contains:

1. Exact unchanged original title and museum name; explicit painting classification. Full original artist credit remains in the source-facts field; the visible name may omit verbose English birth/death labels, and unidentified artist is localized without inventing an identity.
2. Exact unchanged catalogue artist/attribution and artwork date in a separate factual sentence. Dates inside a person's title or lifespan are never confused with the artwork's creation date.
3. Medium/support terminology from a manually reviewed multilingual glossary of the **24 distinct source media**, or an explicit statement that the source does not specify it. No guessed materials, stories, imagery, symbolism, art movements, provenance histories or artist biographies.

**Six publication locales:** `it`, `en`, `fr`, `es`, `de`, `pt`. Artwork titles and credited names remain in their exact museum-native orthography. Original rights/credit, image, canvas and source-record fields are NOT altered. These are concise factual catalogue captions, **not rich museum essays**; the available metadata cannot justify fabricated detailed narratives.

## Review and provenance boundary

- **Approval type:** AI editorial QA based on original source-bound data, 100/100 static text recomposition and validation, 600/600 locale field checks, source fingerprint and original Qwen result provenance checks, source title/artist/date/museum invariants, explicit glossary coverage. User directly authorized AI editorial verification and app integration.
- **Reviewer representation:** `App Factory AI — source-grounded editorial QA`. This is *not* falsely labeled a named human editor.
- **Source verification:** Original source metadata is reconciled to files pinned in `data/qwen_pilot/pilot_100.json` and inspected on Actions. These original catalogues have source and image-rights reference URLs. **No new exhaustive live verification of all 100 museum webpages** is asserted.
- **Translation verification:** Six language-specific sentence patterns and 24 specialist medium translations were reviewed; every entry is checked against the exact template, source fields and detected unsupported numbers. This is AI/editorial review proportional to factual micro-captions, **not an external certified translator**.
- **No automatic approval of Qwen output:** the 51 original, 17 regenerated and 32 metadata fallback drafts remain in the original artifact, but all 100 publication captions are fresh source-based rewrites.
- **App integration gate:** `assets/gallery/editorial_approved.json` declares `CURATED_AI`, `AI_SOURCE_BOUND`, source fingerprint, exact source facts and six locale fields. Flutter refuses a record on source metadata mismatch or invalid schema; falling back to the original caption. This protects future museum metadata refreshes.
- **Rights:** AI editorial review never approves/certifies reproduction rights. Existing Art Drift image-rights rules are unchanged.
- **App release:** CI green qualifies code for PR review/merge, not physical-device acceptance, Play Store certification or app-store release.

## Reproducible regeneration and check

Run `tools/artdrift_qwen_editorial_review_100.py` against the extracted **authentic** `artdrift-qwen-100-repaired-semantic-review-evidence` artifact from run 46336035534; never from mock data. Exact command:

```bash
python3 -m unittest discover -s tools -p 'test_artdrift_qwen_editorial_review_100.py' -v
python3 tools/artdrift_qwen_editorial_review_100.py \
  --repaired-dir build/qwen-review-source \
  --out assets/gallery/editorial_approved.json \
  --report docs/evidence/ARTDRIFT_QWEN_100_AI_EDITORIAL_EVIDENCE_20261130.json
```

The generated JSON is deterministic and ID-sorted. The review report is explicit about what AI checks cover and what still remains unverified. Only the approved factual pack ships in Flutter; the original draft archive does not.
