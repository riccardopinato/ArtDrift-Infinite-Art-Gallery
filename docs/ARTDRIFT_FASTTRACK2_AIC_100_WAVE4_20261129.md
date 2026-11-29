# Art Drift — Fast Track IA 2.0, wave 4 (Art Institute of Chicago)

Snapshot: 29 novembre 2026. **100 nuovi record** diversi dalla collezione originale
e dai 300 già recuperati dal Cleveland Museum of Art.

## Sorgente e diritti

- API ufficiale: https://api.artic.edu/docs/
- Scheda di ogni opera: `https://api.artic.edu/api/v1/artworks/<id>`.
- Risoluzione immagini: `https://www.artic.edu/iiif/2/<image_id>/full/400,/0/default.jpg`
  per la miniatura e `.../full/1686,/0/default.jpg` per il dettaglio.
- Per essere ammesso, ogni record della fonte ha **`is_public_domain: true`**,
  tipo opera `Painting`, `image_id` valido, foto sorgente con proporzioni
  dichiarate e nessun `copyright_notice` che segnali protezione.
  La semplice licenza CC0 dei metadati NON viene usata come autorizzazione
  per le fotografie non dichiarate di pubblico dominio.
- Non sono stati scaricati e incorporati i file JPG nel pacchetto Flutter.
  Le immagini sono richieste direttamente al servizio IIIF ufficiale, dove
  l'istituzione incoraggia gli hotlink.
- Questo gate museale non costituisce una garanzia legale per ogni ordinamento
  internazionale della proprietà intellettuale; la licenza e la fonte sono
  preservate nel catalogo.
- Nessuna immagine MoMA sbloccata e nessuna modifica Cloudflare D1.

## Batch reale e contabilizzazione

| Controllo | Valore |
|---|---:|
| Nuovi dipinti AIC | **100** |
| Artisti distinti in questo batch | **69** |
| Record di fonte esaminati per trovare i 100 | **200** |
| Record AIC già presenti esclusi | **22** |
| Massimo per artista | **6** |
| Precedente lotto Cleveland mantenuto | **300** |
| Opere nuove complessive nelle due PR | **400** |

File: `assets/museums/catalog_fasttrack_aic_20261129_004.json`.

Ledger: `data/fasttrack2/aic_20261129_wave4_manifest.json`.

SHA256 sugli ID AIC in ordine:
`0fa20368978261f76604bb5904fd6dcdd3acdf4657aeca76c5a22357204bc0a2`.

## Integrazione e conservazione

`MuseumCatalog.bundled()` carica i 100 nuovi record insieme ai 300
Cleveland. Le quattro wave NON vengono inserite automaticamente nella playlist
originale di 2400 quadri, protetta dagli identificativi delle 4500 immagini
sorgenti. La ricerca mostrerà due ingressi:

- **Novità · 300 dipinti** — Cleveland, propria camera salvata.
- **Novità · 100 dipinti** — Art Institute of Chicago, camera distinta.

Il nuovo gruppo AIC non altera gli ID né la camera ereditata dalle versioni
precedenti. Flutter usa `Artwork.imageUrl(width: 400)` e
`Artwork.imageUrl(width: 1686)` con l'image_id IIIF ufficiale.

## Gate prima del merge

```bash
python3 tools/artdrift_fasttrack2_artic_wave4.py --verify
flutter test test/fasttrack_wave4_artic_test.dart
```

La pipeline di questa PR include smoke di JPEG IIIF effettivi (a ritmo
conservativo). Serve CI Flutter Web e Android sulla base definitiva di main,
oltre a review delle immagini e visual QA dell'interfaccia. Non asserire
collaudo fisico senza un vero dispositivo.

## Motivo cambio museo

Una nuova scansione Cleveland su 7446 record (dopo lotti 1–3) ha prodotto solo
**25 opere ulteriori eleggibili**: insufficienti a completare un lotto da 100.
La pipeline non deve falsificare 100 risultati né abbassare i filtri. La
wave 4 è stata quindi affidata a una seconda fonte open-access con più dipinti.
