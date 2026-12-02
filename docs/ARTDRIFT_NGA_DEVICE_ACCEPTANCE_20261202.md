# Art Drift — exact-artifact physical acceptance (NGA Modern)

Status: **NOT VERIFIED**. This document is a test protocol, not a certificate. No physical device or Play Console has been accessed by the development CI.

## Artifact identity (fill from the actual tested file)
Repository/branch: `riccardopinato/ArtDrift-Infinite-Art-Gallery` / PR #137
Source SHA: `[exact commit tested]`
APK SHA-256: `[calculate before installation]`
Package/versionCode/signing SHA-256: `[verify with apksigner]`
Device/model: `[real phone]`
Android/refresh rate: `[exact OS and display]`
Device storage/free RAM: `[record before test]`

## Physical gate scenarios

| ID | Scenario | Evidence | Expected | Result |
| --- | --- | --- | --- | --- |
| A1 | Fresh install from exact internal APK | Screen recording + device logs | Launch and first artwork displayed | NOT VERIFIED |
| A2 | NGA Modern collection | Screenshot with result count | 143 real eligible paintings, none of `ngamodern:46631`, `ngamodern:46615`, `ngamodern:46616`, `ngamodern:76206`, `ngamodern:52350`, `ngamodern:195681`, `ngamodern:57652` | NOT VERIFIED |
| A3 | Offline reopen (Airplane mode) | Cold restart video | Bundled NGA miniatures render without network; no wrong substitutes | NOT VERIFIED |
| A4 | Pan rapidly in four directions | Recording + diagnostics | No freeze or crashes; frame distributions recorded | NOT VERIFIED |
| A5 | Zoom from 1.0 to >1.65 | Video + network/image diagnostics | Local previews first, clearer real full image when available | NOT VERIFIED |
| A6 | Open artwork + canonical NGA link | Screen/URL record | Correct title, artist, source, image and rights statement | NOT VERIFIED |
| A7 | Six-language editorial captions | Six screenshots | IT/EN/FR/ES/DE/PT factual text, no mismatch | NOT VERIFIED |
| A8 | Favorites and saved camera, then app restart | Video before/after | State preserved; no rearrangement of original 2400 canvas | NOT VERIFIED |
| A9 | 10-minute repeated pan/zoom | Diagnostics snapshot + logcat | No fatal errors; actual p50/p95/p99 and image-cache bytes captured | NOT VERIFIED |
| A10 | In-place APK update using stable release signing | Old/new APK SHA and app data check | Same package/signing, new versionCode, favorites and camera intact | NOT VERIFIED |

## Interpretation

- Flutter `test` and an ARM64 build are **not** substitute evidence for A1–A10.
- An internally signed APK is **not** a production/Play artifact. Do not mix signing certificates or uninstall personal app data to make a test appear green.
- The on-device frame diagnostics report total frame timing, not certified real FPS or total RAM. Compare readings against display refresh rate and collect representative repeated trials.
- Reject any APK whose SHA differs from the artifact verified here; rebuilding invalidates same-artifact evidence.
- Commercial release additionally requires complete museum link/rights reconciliation, Play policy declarations, Play tests and explicit publication approval.
