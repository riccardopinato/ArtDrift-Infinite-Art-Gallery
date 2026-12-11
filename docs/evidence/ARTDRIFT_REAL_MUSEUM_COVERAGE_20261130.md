# Art Drift — real integrated museum coverage

Snapshot 2026-12-01, source head `741e83298155cb33931619350d6cece8c508d200`. PR #135 is **Draft and not merged**. This report is an evidence-backed snapshot, not an always-live counter.

## Real catalog works, by institution

Only records admitted in the actual `MuseumCatalog` packs and the original 72 `CatalogService` artworks appear below. Research-only files, unvalidated Commons museum categories and source-only candidates are excluded.

| Museum / collection represented in the app | Catalog works |
| --- | ---: |
| Cleveland Museum of Art | 2,034 |
| National Gallery of Art, Washington | 799 |
| SMK – National Gallery of Denmark | 500 |
| Smithsonian American Art Museum | 410 |
| Smithsonian National Museum of Asian Art | 350 |
| Rijksmuseum | 240 |
| Smithsonian National Portrait Gallery | 225 |
| Yale Center for British Art | 177 |
| Yale University Art Gallery, New Haven | 8 |
| The Metropolitan Museum of Art | 169 |
| Nationalmuseum, Stockholm | 327 |
| The Walters Art Museum | 100 |
| Art Institute of Chicago | 72 |
| Petit Palais, musée des Beaux-arts de la Ville de Paris | 66 |
| Hirshhorn Museum and Sculpture Garden | 24 |
| Wellcome Collection, London | 16 |
| Ateneum Art Museum, Helsinki | 11 |
| Musée de la Vie romantique | 11 |
| Sinebrychoff Art Museum, Helsinki | 5 |
| Detroit Institute of Arts | 4 |
| Smithsonian National Museum of African American History and Culture | 3 |
| Smithsonian National Museum of African Art | 3 |
| Belvedere, Vienna | 2 |
| J. Paul Getty Museum | 1 |
| Kunsthistorisches Museum, Vienna | 3 |
| **Total: 25 actual named institutions** | **5,560 works** |

## Source reconciliation

Earlier verified baseline: **5,222 works across 18 institutions**, retaining the original **4,500** gallery/museum works.

| New verified pack since the prior snapshot | Added works | New institutions |
| --- | ---: | ---: |
| Nationalmuseum wave 2 (`catalog_fasttrack_nationalmuseum_20261130_002.json`) | 30 | 0 |
| Nationalmuseum wave 3 (`catalog_fasttrack_nationalmuseum_20261130_003.json`) | 99 | 0 |
| Nationalmuseum wave 4 (`catalog_fasttrack_nationalmuseum_20261201_004.json`) | 99 | 0 |
| Paris Musées official-image CC0 batch (`catalog_fasttrack_parismusees_20261130_001.json`) | 77 (66 Petit Palais; 11 Vie romantique) | 2 |
| Detroit (`catalog_fasttrack_detroit_20261130_001.json`) | 4 | 1 |
| Belvedere (`catalog_fasttrack_belvedere_20261130_001.json`) | 2 | 1 |
| Wellcome (`catalog_fasttrack_wellcome_20261130_001.json`) | 16 | 1 |
| Kunsthistorisches Museum (`catalog_fasttrack_eu_four_museums_20261130_001.json`) | 1 | 1 |
| Fast Track IA 3.0 real Yale Art Gallery + KHM paintings (`catalog_fasttrack_museum3_20261201_001.json`) | 10 (8 Yale University Art Gallery; 2 KHM Vienna) | 1 |
| **New since prior evidence** | **338** | **7** |

Formula: `5,222 + 30 + 99 + 99 + 77 + 4 + 2 + 16 + 1 + 10 = 5,560`. The catalog tests assert the matching pack total and preserve the original 72 gallery works in order. Nationalmuseum increases from 99 to 327 works across four source-verified waves, while remaining one institution. The third-wave 99 exact source-image SHA256 records were published in `9f1437e`; the subsequent successful CI commit `cacbbfb` reconciled the catalogue thumbnail dimensions against the actual 32KB WebP bitmaps without modifying original images or license records.

Relevant provenance: **`docs/evidence/ARTDRIFT_NATIONALMUSEUM_WAVE4_SOURCE_IMAGE_RIGHTS_20261201.json`** (99 new pinned official LIDO IDs, per-file Commons PD proof and 99 physical WebP SHA256 values), `tools/test_artdrift_nationalmuseum_wave4_published.py`, **`docs/evidence/ARTDRIFT_FASTTRACK3_MUSEUM_IMAGE_RIGHTS_20261201.json`** (10 source-specific Public Domain Commons images, actual WebP SHA256, Yale Art Gallery and KHM independent source identities), `docs/evidence/ARTDRIFT_PARISMUSEES_SOURCE_IMAGE_RIGHTS_20261130.json`, Nationalmuseum wave-2 source rights and **`docs/evidence/ARTDRIFT_NATIONALMUSEUM_WAVE3_SOURCE_IMAGE_RIGHTS_20261130.json` (99 independent source IDs and 99 WebP SHA-256 digests)**, Detroit/Belvedere/Wellcome/European source-rights files, `test/museum_catalog_test.dart`, `test/nationalmuseum_wave3_catalog_test.dart`, `tools/test_artdrift_nationalmuseum_wave3_published.py`, and `test/support/fasttrack_counts.dart`.

## Certification limits

The **50-museum target** requires **25 genuinely identified additional collections** beyond these 25. A separate 50-lane research batch returned 1,610 unique Commons file candidates and 24 modern-era category hypotheses; these are **not** rights-cleared artwork and add **zero** institutions until object accession/ownership, underlying artwork and digital image licensing, decoded bitmap and SHA256 are verified.

The additional Fast Track IA 3.0 MASSIVO 20-museum source-only research returned **848 Commons file hypotheses (847 unique IDs)**: Yale University Art Gallery 100, 16 European institutions 557, three Australian museums 191; **none of these hypotheses is automatically licensed/app-visible**. Its original evidence is `ARTDRIFT_FASTTRACK3_MASSIVE_YALE_EU_AU_SOURCE_HOLD_20261201.json`.

This count verifies catalog inventory; it does not prove that every remote-only historic image loads or clears commercial distribution. The PR is not merged and no paid-store release is authorized. A new source-bot commit can make this point-in-time count stale.
