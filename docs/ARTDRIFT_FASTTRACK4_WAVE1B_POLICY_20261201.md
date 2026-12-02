# Art Drift — Wave 1-B rights-first policy triage (2026-12-01)

Branch: PR #137. Product scope: Art Drift museum images ONLY. Existing 52-object queue is immutable. No original image or app asset is promoted without museum/work/source rights, pixel QA, and app dedup.

## Deterministic 52-candidate source-policy routing

| Classification | Candidates | Source application |
| --- | ---: | --- |
| MUSEUM_MEDIA_NONCOMMERCIAL_ONLY | 20 | Mauritshuis (7), National Gallery London (5), Musée d'Orsay (2), Musée de l'Orangerie (2), NGV Melbourne (4) |
| MUSEUM_MEDIA_PERMISSION_REVIEW | 24 | Kunsthistorisches Museum Vienna (6), National Gallery of Australia (3), Kunstmuseum Basel (5), Royal Museums of Fine Arts Belgium (3), Museo del Prado (2), Art Gallery of South Australia (3), Uffizi (1), Louvre (1) |
| INDIVIDUAL_OPEN_CONTENT_CHECK | 4 | Belvedere Vienna (2), National Gallery of Ireland (2) |
| CONDITIONAL_PUBLIC_DOMAIN_REUSE_CHECK | 4 | Yale University Art Gallery (4) |
| TOTAL | 52 | One unique hypothesis per Wikidata work ID |

Museum-owned photography rules **do not automatically apply** to independently authored/independently licensed photographs of the same public-domain paintings. The reported state is a priority routing decision for the museum-origin image path, NOT a global copyright decision or automatic rejection of the underlying artwork.

## Authoritative museum policies to prioritize

- Belvedere: https://sammlung.belvedere.at/opencontent/images — a qualifying individual image offered under its Open Content programme is reusable, including commercially, subject to the actual work and image record.
- National Gallery of Ireland: https://www.nationalgallery.ie/explore-and-learn/creative-commons-download-artwork — images must be individually labelled CC BY 4.0, not just displayed in the museum catalogue.
- Mauritshuis: https://www.mauritshuis.nl/en/contact/requesting-visual-material — museum-provided image use is noncommercial only.
- National Gallery London: https://www.nationalgallery.org.uk/documentation/ngacuk/licences — official collection images licensed CC BY-NC-ND, not suitable for unrestricted commercial reuse.
- Musée d'Orsay and de l'Orangerie: https://group.musee-orsay.fr/legal-notice.html — museum website reproductions restricted to noncommercial uses.
- NGV: https://www.ngv.vic.gov.au/explore/collection/copyrightreproductions/ — public-domain Open Access downloads described for publication/noncommercial use.
- KHM Vienna: https://www.khm.at/en/artworks/freiermord-des-odysseus-sued-innen-west-a4-51468 — rights request process indicated on official sample object record; no blanket right inferred for the six candidates.
- National Gallery of Australia: https://nga.gov.au/art-artists/research-archives/copyright/ — permits and reproduction terms must be addressed.
- Yale: https://ogc.yale.edu/ogc-rcg/art-images — public-domain work status is not a blanket statement about photo or image restrictions.

## Work completed and next gate

- Added 52-ID deterministic, fail-closed classifier with ten researched institution-source policies and regression tests.
- Open Content acquisition priority: 2 Belvedere candidates (inv. 6051, 6642), 2 NGI (NGI.4223, NGI.4325). Yale image evidence is conditional and remains HOLD.
- Belvedere 6051 provisional official page clue `https://sammlung.belvedere.at/objects/4801` is probed read-only; verify the **actual accession, artist, artwork, and individual image CC0** rather than assume that URL identifies the work. Inv. 6642 needs official museum object URL resolution; an official-site query is research-only.
- No new Art Drift catalog entries, thumbnails, gallery identity changes, shared Drift Core modifications, or release in this policy triage.

## Additional museum-origin reproduction permissions checked

- Kunstmuseum Basel (5): https://kunstmuseumbasel.ch/en/site-notice — commercial publication requires written permission.
- Royal Museums of Fine Arts of Belgium (3): https://fine-arts-museum.be/fr/disclaimer-copyrights — site images are claimed by the museums unless otherwise noted; no blanket commercial licence.
- Museo del Prado (2): https://www.imagebankmuseodelprado.com/solicitudes.html — image use requires a request and approval process.
- Art Gallery of South Australia (3): https://www.agsa.sa.gov.au/collection-publications/copyright-reproductions/ — reproduction/licensing requests and conditions.
- Uffizi Florence (1): https://www.uffizi.it/servizi-professionali/uso-di-immagini-di-opere — commercial uses require a concession/authorization.
- Louvre Paris (1): https://collections.louvre.fr/en/page/cgu — commercial use beyond expressly allowed contexts requires image rights requests.

All **16 museum sources** now have researched source-image conditions. This does not constitute a lawyer's clearance of any specific underlying artwork, nor a restriction on a fully independent and lawfully licensed media file. No app catalog changes.

## Belvedere network blocker

GitHub Actions run #46692047409 returned HTTP 403 for BOTH official Belvedere URLs `https://sammlung.belvedere.at/objects/4801` (provisional inv. 6051) and `https://sammlung.belvedere.at/search?query=6642` (search-only, not an object ID). Neither candidate was admitted. Keep their HTTP error, access time, and source URLs for provenance; do not describe the open-content policy as a grant for either particular image.
