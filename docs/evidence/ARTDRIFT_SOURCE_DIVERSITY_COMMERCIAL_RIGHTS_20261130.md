# Art Drift — source diversity, genuine museum rights and commercial distribution
Status 2026-12-01; current PR #135 draft; NOT in main, AdMob or Play Store.

## Audited, genuinely integrated
- **5,461 catalog works across 25 genuinely named museum collections** at PR #135 snapshot `6a9e1cc`. See `ARTDRIFT_REAL_MUSEUM_COVERAGE_20261130.md` for the itemized source reconciliation; this is a snapshot, not auto-updating.
- Since the 18-museum snapshot, real new institution packs include **Petit Palais 66; Musée de la Vie romantique 11; Detroit 4; Belvedere 2; Wellcome 16; Kunsthistorisches Museum 3; Yale University Art Gallery 8**. Stockholm Nationalmuseum gained 129 further image-backed works across two additional waves (total 228), but is not a new institution.
- 16 actual WebP previews admitted only after separate archived accession, artist death, live file licence, decoded bitmap and SHA256 provenance QA. The extra 17th gallery inventory candidate remains on HOLD because its source image could not be decoded/retrieved. See `ARTDRIFT_FNG_SOURCE_IMAGE_RIGHTS_20261130.json`.
- Core historic 4,500-key canvas color fingerprint is immutable and the 16 artworks are explicitly additive.
- 50 research *category* queries, 1,190 Commons files and 27 museum categories with source leads DO NOT constitute 27 fully connected and rights-verified museums.
- Project target: 50 genuinely integrated institutions; **25 still missing** at the cited source snapshot.

## Current licensing decisions and order of future source integration

| Institution / provider | Official rights evidence | Commercial source verdict | Work next |
| --- | --- | --- | --- |
| Paris Musées — 12 municipal museum collections, 2 other sites | https://apicollections.parismusees.paris.fr/en/documentation/20 ; https://www.parismuseescollections.paris.fr/en/recherche | Some individual digital images carry **CC0** and can be copied, modified and distributed commercially with recommended title/author/museum credit. However commercial reuse of a non-CC0 asset is NOT cleared. Official API requires a user account and accepting its terms; automated website scraping is explicitly prohibited by §1.6. | **High priority, up to 12 genuinely distinct collections**. Connect officially authorized API access through GitHub encrypted secrets, then filter individual object/preview licences and physical image hash. Never scrape website to circumvent account. |
| Yale University Art Gallery (not Yale Center for British Art; 8 source-verified artworks admitted) | https://artgallery.yale.edu/ ; https://artgallery.yale.edu/pages/rights-reproductions-and-terms-use | Open access is per object/image; CC0 designation or explicit PD item required. A Commons filename/category alone is not clearance. | High priority: use item source IDs, per-file licence, decoded image and separate institution. No mixing with YCBA source IDs. |
| Mauritshuis, The Hague | https://www.mauritshuis.nl/en/contact/requesting-visual-material ; https://www.mauritshuis.nl/en/our-collection/artworks/605-the-goldfinch | General image-download text says royalty-free, but the **individual artwork download** says *non-commercial* and requests that commercial users contact its marketing department. This is ambiguous for direct commercial app republishing. | **HOLD direct museum downloads** pending explicit written clearance or a demonstrably independently licensed source with all rights. Do not equate no royalty to commercial permission. |
| The National Gallery, London | https://www.nationalgallery.org.uk/documentation/ngacuk/licences | Official structured collection metadata CC0, editorial prose CC BY, but **museum-produced images CC BY-NC-ND 4.0**, incompatible with monetized, reencoded WebP gallery use. | **HOLD official images**. No commercial app download or WebP resizing from official IIIF. Independent legitimately licensed file-only sources need separate artwork and reproduction provenance. |
| Getty Museum | https://data.getty.edu/museum/collection/docs/ | Source API data being open does NOT guarantee image licence. Only individual image classified as explicit CC0 can be added. | Reaudit 6 older Getty candidates separately; require true hosted preview bitmap, image rights evidence and correct museum object ID. |
| National Gallery of Art Washington, Cleveland, Rijksmuseum, SMK, Smithsonian, Yale Center for British Art, Walters, Nationalmuseum Stockholm | Existing real museum provenance and source/right audit packs in PR | Existing source-backed catalogue contracts, not assumed universal rights for all images | Increment after NEW museums unless major factual/QA defects need repairs. |

## Fast Track IA 3.0 source result — 2026-12-01

Ten Fast Track 3.0 source-verified paintings (Yale University Art Gallery **8**, Kunsthistorisches Museum Vienna **2**) are committed as actual WebP bitmaps, including **The Night Café**, **Parau Parau (Whispered Words)**, **Adam and Eve or Paradise Lost**, **three Claude Monet paintings**, **two Paul Cézanne paintings**, **The Peasant Wedding** and **The Hunters in the Snow** with independently checked per-file Public Domain information and SHA256 in `ARTDRIFT_FASTTRACK3_MUSEUM_IMAGE_RIGHTS_20261201.json`. Yale University Art Gallery is a new institution, **not** an alias for the existing Yale Center for British Art. Australian NGA, NGV and Art Gallery of South Australia remain **HOLD** pending legally separate media permissions. Irish Gallery's selected image licence is CC BY 4.0, but no particular selected image is falsely admitted; further item and credit QA is required. PR remains Draft, pending exact-head CI and release review.

## Non-negotiable Fast Track selection algorithm
1. Prefer distinct, verified new institution and actual paintings rather than multiplying items at an already-heavy museum.
2. Use official source-native ID/accession and prove which actual museum the work belongs to; historical archives are identified as historical, not guaranteed currently on display.
3. Separately establish underlying artwork copyright (including creator and date) and reproduction/photograph licence; commercial use required; reject NC or ND where app would modify/reencode.
4. Fetch real authorized binary, decode pixels, encode <=32KB WebP, hash SHA256 and record exact original URL/rights terms.
5. Deduplicate IDs across source packs, preserve old artworks, old pixel-score manifests and caption review gates; unknown images stay HOLD.
6. Implement in the **one cumulative PR #135** using batch lanes; require Flutter tests, Web+Android build, source-rights reports; no merge or Play claim before exact-HEAD CI and licence review.
7. Never insert an unknown publisher ID/Play product or call Qwen copyright "certification"; provider SDK revenue is not operational yet.

The Paris Musées licensing strategy prioritizes official API rather than unauthorized extraction. No credentials/API keys are included in this repository or conversation.
