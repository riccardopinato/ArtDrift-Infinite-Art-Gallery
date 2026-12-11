# Art Drift — Android P0 performance / memory field protocol

Status: **QA PROCEDURE / NO MEASURED RESULTS / NOT PLAY CERTIFIED**  
Source pin: `dac4e9267dcecb5ebc0d7c22605f42030536c709` (Art Drift `main` on 2026-12-11).  
Existing internal APK: GitHub Actions artifact `ArtDrift-Android-ARM64-internal-dac4e9267dcecb5ebc0d7c22605f42030536c709` (run `48313495499`, artifact `16290162759`). This is **internally signed**, not a Play production AAB. No rebuild is needed to begin this field QA. 

## Scope / boundaries

- **ART_ONLY** evaluation; no canonical Drift Core changes and no Gallery Drift photo collection.
- The existing *Impostazioni → Prestazioni Android* diagnostic is opt-in and on-device only. **Avvia** clears frame samples and starts recording; close the diagnostics dialog, exercise the app, reopen it, press **Ferma** and **Copia report**. Keep the dialog closed during workload recording.
- Recorded Flutter `FrameTiming.totalSpan` P50/P95/P99 is not FPS, device RAM, or OS-reported dropped frames. The report's *Decoded Flutter image cache* is the **current** image cache occupancy at snapshot time, not its peak, not RSS, and not total process memory.
- Only up to **3,600** recent frames are retained. Run each scenario independently and record its duration and sample count. Do not mix runs or report synthetic FPS.
- Network/museum image errors are counts since the session began (not per-run rates), so clear/segregate by app restart or record deltas. Remote 403/404 or source restrictions must not be reclassified as bitmap OOM without evidence.
- **PER-03: NOT_VERIFIED** until suitable Android vitals *7-day* P90 anonymous process **RSS + swap** evidence by app state and RAM tier plus bitmap evidence is obtained. Raw `adb dumpsys meminfo` is a diagnostic cross-check, not an Android vitals substitute.
- **PER-08: NOT_VERIFIED** until Google Play App bundle explorer supplies verified DEX / shrinking / obfuscation evidence for the exact release bundle.
- No user-content screenshots, personal device identifiers, or sensitive media in committed QA evidence.

## Execution

Record device model, Android version, RAM tier, refresh rate, APK SHA/build identifier, battery/thermal status and network (Wi-Fi/offline/mobile) **outside the repository**. Test on at least one lower-RAM physical device and one representative higher-RAM device when available. Run each case at least three times; note cold versus warm cache and keep the zoom/path comparable. Screenshots/video are optional local-only visual evidence.

| ID | Workload | Reproducible actions | Evidence |
| --- | --- | --- | --- |
| A0 | Idle / cold launch | Force-stop app, relaunch, allow canvas to settle; do not record splash as steady-state. | visual load, `dumpsys meminfo` baseline, start timing recording |
| A1 | Continuous navigation | Start diagnostics, close dialog, pan through mosaics for **5 min** at a consistent rate; reopen, stop, copy report. | frame sample count, P95/P99, >16.67/>33.33ms counts, current decoded cache MiB, visible blank/late tiles |
| A2 | Zoom & pan | New recording; alternate pinch-in/out at different canvas locations for **5 min**, revisiting some tiles. | same frame metrics; bitmap clarity; OOM/crash/no-hole notes |
| A3 | Artwork detail | New recording; open/close at least **30** artworks, including museum/network images, revisiting 10; capture after end. | same frame metrics; source error count/deltas, wrong/blank artwork, memory behavior |
| A4 | Long mixed session | New recording; alternate pan, zoom and detail for **15 min**; gather memory at beginning, midpoint and end. | frame metrics, cache snapshot and `dumpsys meminfo` readings; heat / ANR / crash |
| A5 | Lifecycle recovery | Background/foreground app **10** times, screen lock/unlock, change connectivity, and optionally simulate process death then reopen. | retained camera, image recovery, crashes, memory stabilization; do not claim warm state after process kill |

For each case use the same path and capture a diagnostic report **after the workload**, because the report's image-cache value is an end-of-case snapshot. Note if sampled frames hit 3,600: resulting statistics then represent only the newest 3,600 frames, not the complete workload.

### Optional host diagnostics (non-certifying)

On a host with Android SDK and a physically connected, consented test device:

```bash
adb devices
adb shell dumpsys meminfo com.riccardopinato.artdrift
adb shell dumpsys gfxinfo com.riccardopinato.artdrift
```

Package ID comes from the source Release Kit, not verified here against the generated Android merged manifest. Confirm installed package via `adb shell pm list packages` before using the commands. Raw `dumpsys` readings and Flutter reports are different measurement systems; **never** substitute either for Play Console's 7-day P90 RSS+swap.

### Field evidence table (fill only with measured values)

| Device tier | Case / run | Build SHA | Network | Frames | TotalSpan P95 ms | P99 ms | >16.67 ms | >33.33 ms | Flutter image cache MiB | OS meminfo snapshot | Visual / error notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| UNMEASURED | A1 / 1 | dac4e926 | NOT_RECORDED | — | — | — | — | — | — | — | pending physical device |

No blank cells should be interpreted as a zero, PASS, or tested result.

## Android vitals comparison — release evidence only

When Play Console contains sufficient **production/eligible** app data for the exact package/version, export/document the displayed time window (at least **7 days** for the Factory gate), app version, device RAM tier, foreground/background/app-state segmentation as available, population/sample limitations, and the reported **P90 anonymous process RSS+swap** with units. Align the time window/version with the artifact under review. Compare **qualitatively**, not by subtracting Flutter cache MiB from RSS+swap: the metrics represent different scopes and percentiles. Keep an independent bitmap decoding/cache inventory and check background recovery.

| Evidence | Status | Owner / source |
| --- | --- | --- |
| ARM64 internal artifact for exact source | AVAILABLE (source-pinned, internal signing only) | GitHub Actions run 48313495499 |
| Flutter field P95/P99 across A1–A5 | NOT_MEASURED | physical QA owner |
| Cache occupancy and bitmap observations | NOT_MEASURED | physical QA owner |
| Android OS memory snapshots | NOT_MEASURED | physical QA owner |
| Android vitals 7-day P90 RSS+swap by state / RAM tier | NOT_AVAILABLE_IN_THIS_AUDIT | Play Console authorized owner |
| Product release / physical acceptance | NOT_VERIFIED | Release Kit gates |

**Release decision:** NO PLAY READY assertion; do not promote the Store Readiness gate, regardless of passing CI or a downloaded APK.
