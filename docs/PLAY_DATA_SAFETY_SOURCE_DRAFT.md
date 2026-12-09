# Art Drift — Data Safety source inventory (draft, NOT VERIFIED)

Snapshot: `main@7d8260a50c5639348b3bb7d7cce2313fbc4fb1e0` (9 December 2026).
**Not a privacy policy, legal certification, or completed Play Console Data Safety answer.**

## Local data and app behavior observed in source documents

- Favorites, canvas state/position and preferences are local app state. Confirm exact storage, deletion and backup behavior before release.
- Art thumbnails and a pinned catalog are bundled for initial offline browsing. The app optionally fetches larger museum images when selected.
- An explicit museum search sends the query to provider museum APIs. External museum links open outside the app; do not infer server-side data retention.
- No login, advertising or in-app purchases are mounted in the current inspected Flutter `pubspec.yaml`. Proposed Pro/ads from the roadmap are **not shipped behavior**.
- SDKs listed in the Flutter source include `http`, `shared_preferences`, `path_provider`, `url_launcher`; review generated Android package, transitive SDKs and merged manifest before answering Data Safety.

## Network and data disclosure work still required

1. Inspect HTTP endpoints, caching, network logs, provider/analytics behavior and possible IP processing by third-party museum servers. Do not equate absence of proprietary cloud with absence of third-party network data processing.
2. Record actual storage (favorites, app preferences and any image cache), retention, export/delete/backup behavior and secure transmission.
3. Produce the exact Android AAB, inspect embedded SDKs, merged permissions and intent handlers; confirm the target API level against current Google Play policy.
4. Distinguish data collected by the app/developer from requests necessarily visible to external museum services. Answer Play Data Safety only after reviewing Google's definitions, source behavior and provider terms.
5. Produce a complete publicly hosted HTTPS privacy policy and an in-app link; specify actual developer/support identity. These are currently NOT VERIFIED.
6. Audit **per-artwork usage rights, media licenses and attribution** for the *actual final bundled and remotely displayed catalog*. Generic museum Open Access labels and planned corpus sizes are not commercial clearance.
7. For Play screenshots or the Store description, use only features visible and stable on the exact accepted artifact. Test wallpaper and zoom/pan on physical devices.

## Known negative/conditional claims (revalidate on final artifact)

- No required app account in the source snapshot.
- No advertising or Play Billing SDK in currently inspected direct dependencies.
- Artwork image and metadata downloads are not automatically equivalent to user cloud sync.

The Release Kit gate `data_safety` remains **NOT_VERIFIED**; this file is merely the evidence preparation input.

Sources: `README.md`, `docs/PRODUCT_RELEASE_GATES_v03.md`, `pubspec.yaml`, `release-kit/manifest.json`.
Official policy: https://support.google.com/googleplay/android-developer/answer/9859455
