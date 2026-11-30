# Art Drift — real integrated museum coverage
Date: 2026-11-30. Repository: `riccardopinato/ArtDrift-Infinite-Art-Gallery`, **PR #135 (Draft, not merged)**.

This is a museum-by-museum inventory of **actual catalogue records in the branch**, not the 50 institution *research categories*. The 4,500 original records are preserved; 300 Cleveland, 100 Walters, 177 Yale, 30 Smithsonian, 99 Nationalmuseum and 16 Finnish National Gallery (Ateneum/Sinebrychoff) image-backed records are additional. Verified source identity is not the same as offline image availability.

| Institution currently represented | Actual catalogue works |
| --- | ---: |
| Cleveland Museum of Art | 2,034 |
| National Gallery of Art, Washington | 799 |
| SMK – National Gallery of Denmark | 500 |
| Smithsonian American Art Museum | 410 |
| Smithsonian National Museum of Asian Art | 350 |
| Rijksmuseum | 240 |
| Smithsonian National Portrait Gallery | 225 |
| Yale Center for British Art | 177 |
| The Metropolitan Museum of Art | 169 |
| The Walters Art Museum | 100 |
| Art Institute of Chicago | 72 |
| Hirshhorn Museum and Sculpture Garden | 24 |
| Smithsonian National Museum of African American History and Culture | 3 |
| Smithsonian National Museum of African Art | 3 |
| Nationalmuseum, Stockholm | 99 |
| Ateneum Art Museum, Helsinki | 11 |
| Sinebrychoff Art Museum, Helsinki | 5 |
| J. Paul Getty Museum | 1 |
| **Total: 18 distinct institutions** | **5,222 works** |

## Reconciliation sources

- `assets/gallery/catalog.json` — 72 AIC works (Art Institute identity supplied by its Artwork default source).
- `assets/museums/catalog.json` — 385 initially pinned, six real institution labels (Cleveland 150; NGA 60; Rijks 80; Met 34; Smithsonian American Art 60; Getty 1).
- `assets/museums/catalog_global.json` — 4,043 source records in eight institutions: Cleveland 1,584; NGA 739; SMK 500; Smithsonian American 350; Smithsonian Asian 350; Smithsonian Portrait 225; Rijksmuseum 160; Met 135.
- `assets/museums/catalog_fasttrack_cleveland_20261129_001.json`, `002.json`, `003.json` — 300 additive Cleveland works in three independently gated packs.
- `assets/museums/catalog_fasttrack_walters_20261130_001.json` — 100 Walters images.
- `assets/museums/catalog_fasttrack_yale_20261130_001.json` — 177 Yale Center for British Art image-backed paintings.
- `assets/museums/catalog_fasttrack_smithsonian_paintings_20261130_001.json` — 30 net-new image-backed paintings (Hirshhorn 24; Smithsonian National Museum of African American History and Culture 3; Smithsonian National Museum of African Art 3).

- `assets/museums/catalog_fasttrack_nationalmuseum_20261130_001.json` — 99 genuine image-backed public-domain paintings from Nationalmuseum, Stockholm; source-linked SHA256 evidence in `docs/evidence/ARTDRIFT_NATIONALMUSEUM_SOURCE_IMAGE_RIGHTS_20261130.json`.

- `assets/museums/catalog_fasttrack_fng_20261130_001.json` — 16 separately decoded and SHA256-checked Commons CC0/PD painting images, all matched by archival object accession to an FNG official-origin metadata export: 11 Ateneum and 5 Sinebrychoff. An additional Commons image candidate failed image delivery and was held. See `docs/evidence/ARTDRIFT_FNG_SOURCE_IMAGE_RIGHTS_20261130.json`. Historical museum association does not establish a current on-view claim.

All source-file counts above were inspected directly from the actual PR catalogue JSON and reconcile to 5,222. This does **not** certify that every remote-only image currently loads over the network or grants commercial rights; additional rights/media gates still apply.

## Museum diversification objective

**50 distinct integrated museum collections** is the museum-breadth target. Today **18 are named in the real PR catalogue**; another **32 must be added** to reach it. The parallel 50-museum research produced **1,191 source records / 1,190 distinct Commons file IDs**, from **27 museum-category queries with candidates**; that research adds **zero institutions** until museum-object identity, copyright and real image binaries are independently verified. Source HOLD report: `docs/evidence/ARTDRIFT_50_MUSEUMS_SOURCE_HOLD_20261130.json`.

Highest *source-candidate* lanes for new institutional coverage (not admitted artwork) are Auckland Art Gallery, Art Gallery of South Australia, Detroit Institute of Arts, Kunsthistorisches Museum, Mauritshuis, National Gallery London, Art Gallery of Ontario, Yale University Art Gallery. Restrictive official image terms must be considered separately from Commons file records. **Yale University Art Gallery is NOT Yale Center for British Art.**

Next intake prioritizes verified **new institution > more objects in existing institution** (while retaining data-source fidelity), rights-cleared WebPs and material source IDs. Do not equate 50 source queries to 50 connected museums; do not merge the Draft PR as if it were a commercial release.
