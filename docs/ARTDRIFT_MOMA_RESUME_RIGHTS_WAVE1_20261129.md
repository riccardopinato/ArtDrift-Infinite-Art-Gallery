# Art Drift — MoMA, nuova acquisizione opere (wave 1, 2026-11-29)

## Stato recuperato, senza duplicare gli import

Il MoMA aveva già un dataset ufficiale di **161.038 opere/16.018 artisti**
allo snapshot del 17 novembre 2026. La PR storica #28 ha definito una
preselezione P1 di **15.294 record** (non tutti dipinti), con blocco
all'import automatico delle 161.038 schede. L'acquisizione parallela
nelle PR #44/#45 ha già importato su Cloudflare D1 **253 schede MoMA
solamente metadata**, **233 Tate** e **49 Cleveland** (535 HOLD); le
49 Cleveland sono già nella collezione e non vanno duplicate.

Il pacchetto museale/Worker/diritti è confluito in `main` tramite PR #46.
Le vecchie PR #44 e #45 sono chiuse, **storico e non da riunire nuovamente**.
La #28 rimane un candidato separato, non un'autorizzazione a popolare il
canvas. Non riapplicare migrazioni/import cloud; per i numeri vivi D1
occorre un nuovo controllo read-only con credenziali autorizzate.

## Regola MoMA: catalogo CC0 non significa fotografie CC0

- Fonte primaria metadata: https://github.com/MuseumofModernArt/collection
- API terms: https://api.moma.org/Home/Terms (immagini **NON** incluse).
- Licensing del museo: https://www.moma.org/collection/about/licensing
  (Art Resource/Scala per l'uso delle immagini MoMA).
- Wikimedia Commons può avere riproduzioni della stessa opera dichiarate
  PD-Art/PDM, ma la marcatura Commons non certifica automaticamente diritti
  dell'immagine originale, riuso commerciale **mondiale**, provenienza
  del file, restrizioni territoriali o le condizioni della fonte museo.

## Wave 1 effettivamente creata

`data/moma/rights_wave1_20261129.json` registra quattro corrispondenze
dirette `moma:<work id>` ↔ pagine Wikimedia Commons:

| MoMA ID | Pittore, opera | Risoluzione Commons | Stato |
|---|---|---|---|
| 78302 | Robert Delaunay, Simultaneous Contrasts: Sun and Moon | 848 × 836 | HOLD — source HD debole |
| 80024 | Robert Delaunay, Windows | 1751 × 2000 | HOLD |
| 35648 | Robert Delaunay, Disks | 1976 × 2000 | HOLD — pagina Commons segnala tag US PD da completare |
| 78930 | Juan Gris, Still Life with Flowers | 1237 × 1983 | HOLD |

Questa è una selezione di *candidature* con identità verificabili, NON quattro
nuove immagini già pubblicate o licenze commerciali certificate. Il lavoro
serve a riprendere la selezione in modo riproducibile, facendo uso di
fonti file-specifiche e non delle miniature MoMA prese dal sito.

Il lotto considera opere antecedenti il 1950 per via del rischio copyright
di molti autori moderni. L'obiettivo editoriale desiderato rimane ampliare
il catalogo con **opere colorate e dal 1950 in avanti**, dove i diritti
lo consentono; non inventare disponibilità libera di Warhol, Picasso,
Matisse o altri maestri moderni.

## Gate prima di qualsiasi approvazione o pubblicazione

1. Confermare che la scheda MoMA e quella Commons siano la **stessa opera**,
   comprese varianti/serie/ritagli, e che non esista già un record equivalente
   nel catalogo Flutter o nel D1 per ID opera/accession.
2. Verificare su **ogni file** provenienza/fotografo/riproduttore, base PD in
   paese origine e USA e riuso commerciale previsto a livello mondiale.
3. Controllare risoluzione e leggibilità HD, bordi e proporzioni; non usare
   immagini da 848px come HD se inadeguate.
4. Registrare crediti, condizioni e URL di licenza con revisione documentata;
   non dedurre CC0 della riproduzione dal CSV MoMA.
5. Solo dopo i gate, trasformare i record nell'oggetto `Artwork` con
   `sourceIdentity`, review reference e approvazioni esplicite; tenere
   isolata la feature flag Commons e richiedere CI/Web/Android e visual QA.
6. Nessun download/scraping, D1 write, Worker deploy, APK o merge nell'attuale PR.

## Test

```bash
python3 -m unittest tools/test_moma_wave1_rights.py -v
```

I test bloccano source-id duplicati, host non attendibili, immagini
pubblicate per errore e sostituzione delle licenze MoMA con presunte licenze
Commons. Questo controllo è **un gate negativo**, non un parere legale.

Prossima wave: ampliare il registro con 20–50 opere diversificate,
raggruppate per pittore/colore/epoca; priorità a immagini realmente
open-access con prova del provider e maggiore definizione, senza
collidere con i 253 metadati MoMA già in staging.
