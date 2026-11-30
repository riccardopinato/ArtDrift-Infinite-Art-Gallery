# Art Drift — Walters Art Museum Fast Track 4, 100 original paintings (2026-11-30)

**Scope:** ART_ONLY. The public, official static Walters CSV repository is the source. It explicitly licenses its collection data **and digital images** CC0; the retired v1 API is **not** called. This is not a blanket claim about third-party rights in every underlying historic object.

- Source: https://github.com/WaltersArtMuseum/api-thewalters-org
- Getty/Yale/Belvedere are **separate concurrent lanes**; no records imported from them in this Walters wave.
- Per-artwork museum links retained: `https://purl.thewalters.org/art/{accession}`.
- Institutional rights policy: https://thewalters.org/about/policies/rights-reproductions/
- Images: `https://art.thewalters.org/images/raw/...` only.
- Import proof: `docs/evidence/ARTDRIFT_FASTTRACK4_WALTERS_20261130.json` with 100 exact native ObjectIDs, each actual source-image SHA256, mobile-WebP SHA256, image dimensions and original collection link.
- Real static source counts: **3,188 eligible image-linked candidate objects**, 340 image URL probes; **100 accepted paintings and 100 actual small WebP files**, each <=32 KB and decodable. All remaining candidates stay outside the catalog.
- Three official CSV SHA256 hashes are in the audit; no external unaudited scrape or image model.
- User-facing image dimensions and presence checked against actual downloaded pixels. Original frames, color, and proportions are not artificially replaced with drawings.
- Stable identity: `museum_native_id=ObjectID`, app ID `7_000_000_000 + nativeId`, source key `walters:originalNativeID` retained separately, and Flutter catalog key `walters:appId`.
- Image source licensing is kept distinct from attribution, medium, source metadata, artist identification and third-party rights.
- Artist names are joined from the official `creators.csv`, unidentified attribution remains explicitly unidentified.

## Editorial copy across six locales

`tools/artdrift_fasttrack4_walters_editorial.py` generates 100 reviewed, factual microcaptions in **it, en, fr, es, de, pt**. Exact title, artist attribution, museum name and museum date remain source-anchored. A glossary translates recognized technical material strings; unfamiliar specialist source terms are **kept as quoted original labels**, not passed off as translated or embellished by Qwen. No speculative story, depiction, artist biography or painting date.

Output `assets/gallery/editorial_walters_6lang.json` carries a source-facts fingerprint, per-record evidence link, locale fields and truthful `reviewedBy: App Factory AI`. The app refuses stale/mismatched source facts and falls back to original captions. `docs/evidence/ARTDRIFT_FASTTRACK4_WALTERS_6_LANGUAGES_20261130.json` records aggregate source literal vs checked glossary coverage.

These short source-bound captions were audited by AI, not by a named human historian/translator. They do not establish artwork copyright/term-of-protection around the world, physical-device UX quality, Play Store distribution or museum endorsement.

## Release gate

- `MusemCatalog.bundled()` imports the exact Walters pack and **only** if all images are real bundled source-backed previews.
- `test/fasttrack4_walters_catalog_test.dart` validates 100 native identities, rights references, 100 actual WebP bytes and inclusion in **Giro del mondo**.
- Python producer/translation tests plus exact-head Flutter analyze/test, Android/Web and catalog integrity must PASS on the merged source. Do not equate metadata-only research with a museum actually visible.
- Prefer PR and explicit review/merge; no Cloudflare writes, paid APIs, account data or Gallery Drift changes.
