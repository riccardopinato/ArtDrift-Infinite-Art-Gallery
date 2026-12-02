# Art Drift — Wave 1-B: Official Rights & First Real Imports

Checkpoint del 1 dicembre 2026. Continuazione della PR #137: nessuna seconda PR, nessuna pubblicazione, nessun intervento su Gallery Drift o sul motore condiviso.

## Fonti e risultati della verifica ufficiale

- Restano 100 file Commons sorgente e 52 potenziali opere distinte, distribuite nelle quattro corsie già presenti.
- Esaminati i cinque candidati prioritari: due National Gallery of Ireland e tre Yale University Art Gallery.
- Identità museali ora verificabili per tre opere (NGI.4223, NGI.4325, Yale 1932.281). La prima verifica Yale documenta: Winter Landscape di George Henry Durrie (1859), inventario 1932.281, Yale University Art Gallery. Scheda ufficiale: https://artgallery.yale.edu/collections/objects/5484 . Il museo contrassegna il copyright dell'opera come No Copyright - United States, ma ciò non verifica i diritti della specifica fotografia.
- Gli altri due candidati Yale, A Zouave (1988.39.1) e Cranberry Picker (1970.56.1), restano privi di scheda museale individuale verificata in questa verifica. Il loro inventario resta un indizio da Commons/Wikidata.
- I candidati irlandesi NGI.4223 e NGI.4325 presentano diciture CC BY 4.0 sulle pagine Commons, e pagine ufficiali collection/objects/8366 e /8477 raggiunte in CI. Titoli e numeri inventario coincidono, ma nessuna licenza individuale CC BY 4.0 è stata osservata nelle rispettive risposte ufficiali.

## Licenze

- Policy Yale University Art Gallery: https://artgallery.yale.edu/using-collection . La licenza effettiva deve essere verificata sull'immagine individuale, non solo sulla policy.
- National Gallery of Ireland, programma Creative Commons: https://www.nationalgallery.ie/explore-and-learn/creative-commons-download-artwork . Il riuso commerciale riguarda le immagini individualmente marcate CC BY, non ogni fotografia proveniente dal museo.
- Yale University Art Gallery e Yale Center for British Art sono istituzioni distinte con record e sistemi media differenti.
- Etichette Commons e indizi Wikidata non equivalgono a verifiche del detentore dei diritti o dell'istituzione.

## Contatori verificati

| Stato | Numero |
|---|---:|
| Potenziali opere nel registro | 52 |
| Prima corsia controllata | 5 |
| Identità museali confermate direttamente | 3 |
| Licenze individuali delle fotografie confermate | 0 |
| Immagini WebP acquisite e decodificate in staging di ricerca | 1 |
| Immagini autorizzate per import in catalogo | 0 |
| Opere ammesse all'import | 0 |
| Nuovi musei integrati in questa wave | 0 |
| Opere ancora da esaminare | 47 |

## Implementazione tecnica effettiva

- Il registro canonico di 52 opere è rimasto immutato per conservare la riproducibilità dei workflow originali.
- Il file docs/evidence/ARTDRIFT_FASTTRACK4_WAVE1B_OFFICIAL_RESEARCH_20261201.json collega i cinque casi agli ID stabili, agli URL ufficiali e ai motivi specifici di HOLD.
- tools/artdrift_fasttrack4_wave1b.py controlla l'identità delle opere, i domini ufficiali, gli inventari, il numero di candidati e il divieto di promuovere licenze o hash inesistenti.
- Il workflow artdrift-fasttrack4-wave1b.yml esegue test e genera un artifact di ricerca, ma non scrive nel catalogo Flutter né esegue merge o deploy.

## Condizioni del primo import

Per ciascuna opera occorrono verifica inventario e identità, copyright dell'originale nelle giurisdizioni pertinenti, licenza individuale della fotografia per uso commerciale, acquisizione di pixel reali, WebP decodificato e hash SHA-256, confronto con tutte le opere esistenti, e successivo import versionato sullo stesso branch. Gli elementi HOLD non bloccano il resto della wave, ma non si possono rendere pubblicabili per analogia.

PR #137: mantenere Draft finché non sarà completato un import realmente autorizzato e verificato con i controlli finali Android/Web sullo stesso HEAD.

## Evidenza fisica dell'immagine Yale (HOLD)

- GitHub Actions #46680868255 ha scaricato la vera miniatura IIIF Yale *Winter Landscape*, 480×358 pixel, e l'ha convertita in WebP (21.288 byte).
- SHA-256 WebP verificato anche fuori GitHub Actions: `9c3e857acdb83892bd9dad2f311c414807542d2cb04e38bd90c11f54fa77b0ec`.
- SHA-256 JPEG originale richiesto al servizio IIIF: `6dc68d5415785efed960f6f9e10d6998ebeebede61cb89dbcf9363ad79b46873`.
- Il file si trova **soltanto** nell'artifact Actions `artdrift-fasttrack4-wave1b-official-rights-evidence` della run indicata, sotto `yale_yuag_stage/`. Non è stato aggiunto negli asset dell'app.
- La stringa `rights: CC0` nel manifest Yale riguarda il livello manifest/dati, ma il `requiredStatement` avverte espressamente che restrizioni possono riguardare opere o immagini. Non interpretarlo come autorizzazione alla redistribuzione commerciale della fotografia.
