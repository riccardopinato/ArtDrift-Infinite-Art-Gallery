# Art Drift — Fast Track IA 4.3 real Walters image import, Wave 2

**Checkpoint 1 dicembre 2026**, nella stessa PR [#137](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/pull/137). Ambito ART_ONLY: nessun merge, nessuna modifica a Gallery Drift o a `packages/drift_core`.

## Import effettivo (non solo metadati)

- **20 nuove schede Walters** in `assets/museums/catalog_fasttrack_walters_20261201_002.json`, con **20 veri WebP locali** in `assets/museums/thumbs/walters_*.webp`.
- **442.862 byte** di nuovi WebP, ciascuno decodificato e inferiore o uguale a 32 KB; hash fisici post-download verificabili nel registro `docs/evidence/ARTDRIFT_FASTTRACK43_WALTERS_WAVE2_20261201.json`.
- Sorgenti ufficiali: Walters Art Museum static dataset `art.csv`, `media.csv`, `creators.csv`; l'importatore archivia per-file la SHA256 dei CSV e per-opera la SHA256 dell'immagine originale e del WebP decodificato.
- Immagini dal dominio `https://art.thewalters.org/images/raw/`, schede native `https://purl.thewalters.org/art/...`. Licenza delle immagini per le opere del Walters considerate public domain: `https://thewalters.org/about/policies/rights-reproductions/` (CC0, con eccezioni: obbligo di verificare le singole opere).
- Ammissione conservativa a **opere con data finale museale <= 1850**, classificazione fonte `Paintings`/painting, identificatore nativo non presente nell'app e immagine decodificata. Nessun dipinto post-1850 è incluso in questo secondo lotto.
- Il catalogo originale di **100 Walters** rimane immutato. Il nuovo lotto è un *secondo pack* additivo con conteggio verificato tramite `test/support/fasttrack_counts.dart`.
- `pubspec.yaml` carica asset realmente esistenti, e `lib/museums/museum_catalog.dart` include il secondo pack; quindi le **20 immagini sono materialmente disponibili nella galleria Flutter** senza cambiarne il canvas, la barra o il sistema di gesti.
- La CI di import [GitHub Actions #46727396658](https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery/actions/runs/46727396658) è PASS: sorgenti/bitmap, Flutter pack, catalogo completo, integrazione prima del commit GitHub Actions `8b5fb82`.
- Il runner usato per il processo non conserva dati privati, non usa Qwen/API IA a pagamento e non distribuisce versioni Play.

## Tracciamento qualità

Il campo museale di classificazione pittorica include **una miniatura dipinta inserita in una tabacchiera** (Walters 23602, *Snuffbox with Portrait of Madame de Grignan*). Non dichiararla automaticamente un dipinto autonomo su tela: conservarne la descrizione museale e segnalare la varietà del supporto per eventuale filtro editoriale senza cancellare un oggetto già integrato.

## Separazione obbligatoria dalle 52 opere in HOLD

Le **52 candidate Commons/museo** della Wave 1-B restano tutte HOLD per i diritti specifici delle immagini e/o le identità; le **20 Walters sono una fonte e una wave distinte**. Non aggiornare i contatori delle 52 come se fossero state risolte. Gli output Fast Track 4.3 source-only continuano a essere diversi dall'importazione effettiva.

## Validazione residua

Eseguire su ultimo commit esatto la CI Android e Web, la source-only Fast Track 4.3, la museum-only e il nuovo controllo post-commit di **identità, integrità WebP/SHA256, 100 originali preservati, 52 HOLD intatti**. Non affermare accettazione fisica o pubblicazione Store prima dei test su dispositivo e delle verifiche pertinenti.
