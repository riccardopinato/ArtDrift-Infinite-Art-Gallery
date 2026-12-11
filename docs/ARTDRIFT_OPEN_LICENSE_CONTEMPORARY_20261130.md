# Art Drift — open-licensed paintings, including living artists
Date: 2026-11-30 | policy proposal for source-admission, not a bulk copyright clearance.

## Decision for a commercially distributable Art Drift
**Yes, a living artist can license an individual painting for reuse**, but a collection/API record, a social-media post or a third-party uploader claiming "free" is not sufficient. Check BOTH the underlying artwork copyright AND the digital reproduction rights; they may belong to different people. Record an explicit legitimate rights-holder authorization for each required layer.

Image admission categories:
- Artwork CC0 + digital image CC0: admit when official object and image records identify the release (and the records match); retain provenance and museum credit voluntarily.
- Artwork CC BY + image under a commercially compatible license: admit only with complete attribution to every applicable creator, title when supplied, license URLs, source URLs and an indication of transformations. Ensure rights-holder authorization and that display/download/export surfaces preserve credits.
- Artwork CC BY-SA + image under a commercially compatible license: adaptations of the *licensed material* shared under a compatible ShareAlike license, with complete attribution and transformation notices; **the presence of a BY-SA image does not automatically require relicensing unrelated application source code**. Review composite works and app-specific transformations before use.
- No explicit verifiable artwork permission or image permission: HOLD, even when a museum offers an API or a page preview.
- CC BY-NC / CC BY-NC-SA: HOLD for Art Drift's monetized product; an ostensibly free app is not conclusive evidence of noncommercial purpose.
- CC BY-ND / CC BY-NC-ND: HOLD for Art Drift's thumbnail, cropping, effects and edited-image flows unless a separate suitable license/permission is available. ND may allow distributing the unmodified image, but this is not the product's current import contract.
- Royalty-free, Flickr or Commons uploads: check which rights the uploader actually controls; metadata alone does not clear underlying third-party artwork rights.
- Moral rights, trademark, privacy/personality, provenance and relevant jurisdiction may impose additional restrictions even if copyright permission is present.

## Current implementation is deliberately MORE RESTRICTIVE
As checked in `lib/models/artwork.dart` on PR #135, the present `displayable` gate requires `publicDomain == true`. The curated Commons path also requires public domain and a separately enabled release flag. Therefore, a genuine CC BY / CC BY-SA painting by a living artist is **not yet publishable with the current runtime model**, even if its rights can be cleared. Do not mark living artists integrated or change `publicDomain` to true as a workaround.

Before admitting contemporary artwork:
1. Introduce explicit separate `artwork_license`, `artwork_rights_evidence_url`, license owner and per-image rights fields; avoid reusing `publicDomain` as a generic "permitted" flag.
2. Require proof for each rights layer, a per-record APPROVED review, commercial/worldwide distribution decision and attribution and transformations visible in UI and exports.
3. Add positive and negative Dart tests, source-data validation and AppLab Android/Web smoke coverage. Exclude NC, ND-transformed and unknown-rights inputs.
4. Only then enable a scoped contemporary catalog import, optionally starting with individual contemporary creators who voluntarily publish art under CC0/CC BY/CC BY-SA.

## Museum-specific source guidance
- Yale Center for British Art's open access applies to individually eligible images; not every object/image qualifies. https://britishart.yale.edu/using-images
- Getty's open-content licensing requires **individual image CC0 evidence**, not merely the metadata dataset license. https://data.getty.edu/museum/collection/docs/ and https://www.getty.edu/projects/open-content-program/faqs/
- Belvedere provides open content for works no longer copyrighted, with exceptions requiring separate rights clearance; object-level site access is not equivalent to rights verification. https://sammlung.belvedere.at/opencontent/images
- Creative Commons license definitions and BY-SA scope: https://creativecommons.org/cc-licenses/ and https://creativecommons.org/faq/

## AI and throughput rules
Qwen can generate source-bound editorial candidates and check language agreement in bounded ID cohorts, but **never decide copyright, invent provenance or upgrade an unverified image to licensed**. Keep candidate counts, actual verified image counts, staged PR assets and merged-main assets separate. Reuse cumulative PR #135 for the present Yale/Getty/Belvedere wave, not micro-PRs.
