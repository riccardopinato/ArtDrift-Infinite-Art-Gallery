# Art Drift — firma stabile Android

Questo repository possiede la propria signing identity, separata dall'altra app Drift.
Identità Android attesa: `com.riccardopinato.artdrift`.

## Il punto critico
Gli APK precedenti sono stati compilati sulla lane interna di GitHub (default debug signing). Non presumere che possano essere aggiornati in-place con una nuova release key. Prima di distribuire nuovi APK confronta la SHA-256 del certificato del file già installato e quella del file nuovo. Non ricreare a ogni build la keystore.

## Generazione UNA VOLTA sul PC fidato (Windows / PowerShell)
Con il JDK e `keytool` installati:

```powershell
keytool -genkeypair -v -keystore "artdrift-release.jks" -alias "artdrift-release" -keyalg RSA -keysize 4096 -validity 10000 -storetype PKCS12
keytool -list -v -keystore ".\\artdrift-release.jks" -alias "artdrift-release"
```

Salva il file JKS/P12 ed entrambe le password in due backup sicuri; i secret NON vanno in chat, in PR o in repository. Per il Base64 da inserire in GitHub senza stamparlo:

```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes((Resolve-Path ".\\artdrift-release.jks"))) | Set-Clipboard
```

In **Settings → Secrets and variables → Actions → Repository secrets** crea:

- `ANDROID_KEYSTORE_BASE64`: contenuto Base64 della keystore (copiato negli appunti).
- `ANDROID_KEYSTORE_PASSWORD`: password keystore.
- `ANDROID_KEY_ALIAS`: `artdrift-release` (o il tuo alias reale).
- `ANDROID_KEY_PASSWORD`: password della chiave.

In **Repository variables** crea `ANDROID_CERT_SHA256` con il fingerprint SHA-256 mostrato da `keytool -list -v` (dato pubblico). Imposta ciascuna voce nel repository di questa specifica app; se le chiavi sono diverse, i valori saranno diversi.

## Compilazione manuale
Solo dopo autorizzazione esplicita e qualifica del percorso di firma, apri Actions → **Art Drift — stable signed APK** → Run workflow sulla versione `main`. Il workflow fallisce se secret o fingerprint mancano o se il certificato dell'APK non coincide. Nel repository pubblico conserva esclusivamente i metadati della verifica, non il binario APK. Un'eventuale consegna richiede un percorso privato separato e qualificato; non è una pubblicazione su Google Play. La verifica usa direttamente il certificato X.509 restituito da Android apksig dopo la verifica crittografica, senza analizzare il testo della CLI. Richiede esattamente un firmatario e confronta SHA-256 con la variabile già verificata rispetto alla keystore.

Il workflow si avvia esclusivamente tramite `workflow_dispatch` su `main`; le modifiche della pipeline, del verificatore o dell'app non attivano la firma permanente. Nessun job di firma permanente gira automaticamente su push, su PR o su branch diversi da `main`.

## Numerazione automatica delle versioni firmate

La pipeline manuale assegna `versionCode = 100000 + (GITHUB_RUN_NUMBER * 1000) + GITHUB_RUN_ATTEMPT`.
Le successive **nuove esecuzioni** del workflow producono un numero maggiore, anche se `pubspec.yaml` contiene ancora `+9`; la firma resta quella del medesimo keystore. Il workflow rifiuta numeri invalidi, controlla il package `com.riccardopinato.artdrift`, il `versionCode` e la firma dell'APK prima di registrare i metadati della verifica.

Per ogni nuova verifica di firma autorizzata usa **Run workflow** su `main`, non il riavvio di un vecchio run dopo che ne è stato pubblicato uno più recente. Una chiave diversa o un numero di build inferiore impediscono l'aggiornamento in-place.

La lane CI `ArtDrift Android — analyze, test, ARM64 APK` continua a compilare APK temporanei per la verifica, senza conservarli come artifact pubblico. I report non attestano un'identità stabile né un aggiornamento installabile. La lane di firma manuale conserva solo `artdrift-stable-signing-evidence-...-vc...` (hash, dimensione e identità verificata), non un APK scaricabile. Per il collaudo di aggiornamento serve un binario consegnato tramite il percorso privato qualificato e autorizzato; non presumere che sia già disponibile.

## Verifica aggiornamento

Un aggiornamento richiede **lo stesso `applicationId`, un certificato compatibile e un `versionCode` non inferiore a quello installato**. La pipeline aumenta il numero a ogni nuova esecuzione per rendere l'upgrade verificabile. Dopo due build firmate consecutive con **la stessa** keystore, verifica l'installazione sopra la prima usando `adb install -r nome.apk` o il normale installer di Android senza disinstallare, e controlla che i dati locali siano rimasti.

Gli APK debug già distribuiti con certificati temporanei **non sono aggiornabili** con la nuova release key: prima di rimuovere l'app, conserva eventuali dati importanti con un metodo di backup effettivamente supportato. Non è stato verificato un percorso di migrazione/backup in-app. Per versioni Play App Signing il certificato del download da Play può differire dalla chiave upload.

La keystore deve essere generata una sola volta su un PC fidato, recuperata se ne esiste già una e conservata fuori dal repository e da questa chat. La pipeline è pronta ma **non può essere considerata operativa finché i GitHub Secrets non sono stati configurati e una build stabile non ha superato la verifica sul dispositivo**.
