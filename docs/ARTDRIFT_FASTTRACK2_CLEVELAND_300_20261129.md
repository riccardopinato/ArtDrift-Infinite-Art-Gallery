# Art Drift — Fast Track 2.0, Cleveland Museum of Art — 29 novembre 2026

## Risultato acquisito, dati reali

- **6.036 righe API effettivamente lette** in 48 corsie a concorrenza massima di 3.
- **300 nuovi dipinti / 257 artisti distinti**, suddivisi in **3 lotti da 100** con identificativi originali Cleveland e ID Flutter stabili `20_000_000 + nativeId`.
- **331 identificativi unici eleggibili** dopo preflight; i 31 ulteriori non entrano in questa wave e non sono pubblicati.
- Tra le esclusioni registrate: 1.782 record già presenti nel catalogo; 190 duplicati tra corsie; 2.587 parti/sotto-componenti; 994 metadati insufficienti; 148 immagini sotto la soglia HD; 4 formati troppo estremi.
- Fonte: API ufficiale https://openaccess-api.clevelandart.org/api/artworks/ ; policy https://www.clevelandart.org/open-access .
- **Solo immagini con `share_license_status=CC0`** letto su ciascun record e `type=Painting`. La licenza CC0 del solo database NON dà automaticamente diritti alle immagini: questa source policy li distingue espressamente.
- Ogni record contiene metadata del dipinto, API evidence URL, URL JPEG `web` e URL JPEG `print` sul CDN ufficiale, proporzioni e crediti. Nessun byte fotografico viene copiato nell'APK.
- Le 3 wave sono caricate da `MuseumCatalog.bundled()` soltanto nel ramo di questa PR. Esistenti cataloghi, preferiti, Core, Gallery Drift e schema Cloudflare D1 invariati.

## Dati e sorgente di verità

| File | Numero |
|---|---:|
| `assets/museums/catalog_fasttrack_cleveland_20261129_001.json` | 100 |
| `assets/museums/catalog_fasttrack_cleveland_20261129_002.json` | 100 |
| `assets/museums/catalog_fasttrack_cleveland_20261129_003.json` | 100 |
| `data/fasttrack2/cleveland_20261129_manifest.json` | Log delle 48 corsie, esclusioni, fingerprint e stato fonti |

SHA256 dell'elenco ordinato degli ID selezionati: `1b9f54bcc8997afecc48638733e18d11d0b675d925d427d6e09e71b5a71d43c2`.

## Ripetibilità e controlli

```bash
python3 -m unittest tools/test_artdrift_fasttrack2_cleveland.py -v
python3 tools/artdrift_fasttrack2_cleveland.py --verify
flutter test test/fasttrack_catalog_test.dart
```

Per acquisire nuovamente senza modificare i file ufficiali, usare `--collect --emit` con il job CI. Le risposte nuove possono variare, perché l'API di origine aggiorna lo stato dei diritti quotidianamente. Una nuova versione richiede **nuovo manifest e revisione**, non sostituzione silenziosa della wave esistente.

## Limiti dichiarati, senza certificazioni automatiche

- **Licenza sorgente**: i 300 record riportano CC0 per la specifica riproduzione digitale. Resta opportuno riesaminare provider e condizioni prima di pubblicare un aggiornamento commerciale.
- **Qualità immagine**: URL `web` (di norma 900px) e `print` (di norma 3400px) verificati per schema e metadati; ciò non prova che tutti i 300 URL rispondano in ogni rete, né che tutti i soggetti siano artisticamente meritevoli.
- **Stile**: la selezione è varia per provenienza e artista ma comprende epoche anteriori al 1950, nature morte e ritratti. Un filtro editoriale visuale successivo può promuovere i più colorati mantenendo i record verificati nel batch.
- **Rilascio**: `SOURCE_IMPORTED_TO_PR` distinto da `CI_GREEN`, `VISUAL_APPROVED`, `PHYSICAL_ACCEPTED`, `MERGED_MAIN`. Nessun merge di questa PR né release APK automatica.
- **MoMA**: le 253 schede metadata-only già in D1 non sono state reimportate; le 4 candidature della PR #119 restano HOLD finché i diritti delle specifiche riproduzioni non sono accertati.

## Next batch

Il manifest segnala 31 ulteriori ID fonte eleggibili ma non selezionati per questa wave, non ancora un'altra wave completa. Per ampliare a 400–600 record, ripetere una scansione differenziale su corsie non coperte mantenendo nuovi ID e vincoli di qualità; per il MoMA il ritmo di importazione immagini è comunque limitato da clearance file-specific e non dalle licenze dei dati.
