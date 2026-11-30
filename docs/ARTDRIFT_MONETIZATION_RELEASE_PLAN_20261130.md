# Art Drift — commercial release plan, rights-gated Free + Pro
Product direction confirmed: monetized Android application; no subscription in the initial release.
Status: IMPLEMENTATION PREPARATION only. No live ads, purchases, billing SDK, production ad identifiers or store listing are active in PR #135.
Baseline App Factory: c7b08fa917565d5737f8273256557fc32d30ec7d (2026-11-30). One cumulative content PR; independent high-risk store/billing changes may use an isolated future provider implementation PR when credentials and Play review are ready.

## Product/business choices
- Free: original smooth image-backed canvas, museum World Tour, search, artwork information, favorites, basic collections. Do not remove essential discoveries or interrupt pan/zoom with ads.
- Pro Lifetime (suggested): target nominal price EUR 3.99 where supported, **actual localized price must come from Play Billing**. Benefits must exist and be tested before making a purchase offer: remove ads; more capable optional offline packs and advanced discovery or customization. The free app and permanent favorites remain useful.
- No recurring payments, forced ads, paywall on artwork copyright information, misleading "sponsor painting" tiles or monetization of third-party intellectual property by falsely claiming ownership.
- Prefer accessibility and long-term retention over aggressive ads. Ad impression volume alone is not the product KPI.

## AdMob policy (commercial acquisition)
- No banner or interstitial in the continuous interactive infinite gallery or on a painting detail view; avoid accidental ad taps and misleading artwork attribution. A normal BannerAd is NOT a painting tile. No ad over zoom/pan/keyboard.
- Future test surface only: STATIC museum-guide/article area with a separately reserved and visually distinct anchored banner, not adjacent to links/actions or content gestures.
- Do not claim that AdMob supports the app before an actual account, production app ID/units, app-ads.txt, test-unit QA, invalid-traffic analysis and reviewer-friendly placement evidence.
- Gate every ad request on: configured Android SDK/app ID/real ad unit; UMP-consent request and actual `canRequestAds` status; safe, non-interactive surface; foreground; entitlement not Pro/pending restoration.
- Pro -> zero ad requests, not merely hide a previously loaded banner. Disallow tracking/ads in unsupported Web by default. Allow withdrawal/review of privacy choices.
- The pure Dart boundary `lib/monetization/ad_eligibility.dart` rejects ads on canvas/details/search and always fails closed in this app because the provider is not configured. This is intentionally NOT an ad SDK integration.

## Google Play monetization and consumer trust
- Configure ONE true non-consumable one-time purchase product after Play Console app identity is confirmed. Internal test track with real Play accounts and licensed testers.
- Product query must return localized price, offer token if relevant, purchase acknowledgement and validation. Handle pending, duplicate, cancelled, declined, offline, reinstall/restore, revocation/refund, account changes and interrupted network; no fake local `isPro` toggle.
- Retain stable app package name and release signing, test installation upgrades and data/favorites persistence. Never publish paid builds signed with disposable internal development signing.
- EEA/UK advertising requires an appropriate consent flow, clear privacy policy, disclosures, data safety metadata, access to privacy choices and applicable app-ads.txt setup.
- Release only after Android physical runtime testing, AdMob policy check, Play Billing sandbox evidence, source/image rights QA and signed AAB.

## Copyright and image admission for monetized distribution
- Both artwork copyright and photograph/digital reproduction rights must be separately compatible with commercial use and distribution, not just metadata CC0.
- Contemporary artist works may be admitted under item-specific and legitimate CC0, CC BY or CC BY-SA permissions when image rights permit; current publicDomain-only Artwork.displayable logic intentionally blocks them pending a real rights/data/UI adapter.
- CC BY/CC BY-SA require creator/title/source/license where provided, transformation notices and ShareAlike compliance on adapted licensed content, not automatic open-sourcing of unrelated app code.
- Hold unknown/ambiguous, noncommercial and edited NoDerivatives assets; museum metadata available via API does not clear a photograph.
- Source-native IDs, evidence URL, hash of the actual bitmap, offline preview, rights verdict and correction/removal process need a stable machine-readable record per painting.
- AI/Qwen may draft factual language variants only after verified facts and rights. Model review is not copyright licensing or a professional legal clearance.
- Keep Getty/Belvedere pending individual rights checks. Yale IIIF CC0-specific image gate remains separate from an arbitrary Getty metadata CC0 status.

## Release gates and ownership
| Gate | Current evidence | Ready? |
| --- | --- | --- |
| Canonical data | Walters 100 merged; Yale 60 present only in PR #135 | Partial |
| Bulk second Yale source wave | 177 genuine CC0 image-backed rows built in a workflow artifact, not merged | Pending reconciliation |
| Getty / Belvedere provider object/media clearance | Candidatures in HOLD | No |
| Verified Pro product & purchasing | `ProAccess.storeCatalogConfigured=false` | No |
| AdMob/UMP setup & consent tested | `ProAccess.adProviderConfigured=false` | No |
| Store privacy policy, app-ads.txt, Play account identity | Not independently verified by this workflow | No |
| Real-device performance & safe ad placements | Not tested | No |
| Production-signed Android AAB | Not established; internal APK isn't Play release | No |

Next concrete owner action after code/source QA: configure the AdMob publisher/app account and Play Console product, and authorize release identity; credentials/keystores are NEVER shared or added to GitHub. All purchasing and ad SDK work remains blocked until provider setup and privacy review.

Sources: https://support.google.com/admob/answer/6128877 ; https://support.google.com/admob/answer/6275335 ; https://developers.google.com/admob/flutter/privacy/gdpr ; https://developer.android.com/google/play/billing/integrate ; https://creativecommons.org/faq/
