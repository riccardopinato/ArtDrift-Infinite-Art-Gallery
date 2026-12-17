import 'dart:convert';
import 'package:flutter/services.dart';
import '../models/artwork.dart';

/// An immutable, source-traceable museum catalog; no changes to Drift Core.
/// First tier contains WebP previews (available offline), second tier is an
/// extensive metadata index with low-resolution previews fetched when visible.
/// A broken optional catalog never removes the original paintings.
class MuseumCatalog {
  const MuseumCatalog();

  static const metPack = 'assets/museums/catalog_fasttrack_met_20261217_001.json';
  static const metWave2Pack =
      'assets/museums/catalog_fasttrack_met_20261217_002.json';
  static const _sourceBoundMetPacks = {
    metPack: 'docs/evidence/ARTDRIFT_MET_20261217_001.json',
    metWave2Pack: 'docs/evidence/ARTDRIFT_MET_20261217_002.json',
  };

  // Additional Met works participate in search and detail, not in the
  // offline image index. Validate the specific record, not only the provider.
  static bool _validMetRecord(Artwork art, String evidence) {
    final native = int.tryParse(art.museumNativeId);
    return native != null &&
        native > 0 &&
        art.museumSource == 'met' &&
        art.id == 10000000 + native &&
        art.sourceIdentity == 'met:$native' &&
        art.pixelManifestAdditive &&
        art.provenanceVerified &&
        art.rightsReviewReference == evidence &&
        art.imageAttribution.isNotEmpty &&
        art.rightsLicense == 'CC0' &&
        art.imageLicenseUrl == 'https://creativecommons.org/publicdomain/zero/1.0/' &&
        art.rightsEvidenceUrl ==
            'https://collectionapi.metmuseum.org/public/collection/v1/objects/$native' &&
        art.remoteMuseumUrl ==
            'https://www.metmuseum.org/art/collection/search/$native' &&
        art.remotePreviewUrl.startsWith('https://images.metmuseum.org/CRDImages/') &&
        art.remoteFullUrl.startsWith('https://images.metmuseum.org/CRDImages/');
  }

  Future<List<Artwork>> bundled({AssetBundle? bundle}) async {
    final source = bundle ?? rootBundle;
    final unique = <String, Artwork>{};
    for (final file in <String>[
      'assets/museums/catalog.json',
      // Smithsonian 3-institution painting pack: staged empty until each
      // official IDS bitmap and copyright gate passes. Earlier pinned art wins.
      'assets/museums/catalog_fasttrack_smithsonian_paintings_20261130_001.json',
      // Independent official Nationalmuseum LIDO + Commons image rights pack.
      // Empty until exact museum ID and decoded image source gates pass.
      'assets/museums/catalog_fasttrack_nationalmuseum_20261130_001.json',
      'assets/museums/catalog_fasttrack_nationalmuseum_20261130_002.json',
      'assets/museums/catalog_fasttrack_nationalmuseum_20261130_003.json',
      'assets/museums/catalog_fasttrack_nationalmuseum_20261201_004.json',
      'assets/museums/catalog_fasttrack_wellcome_20261130_001.json',
      'assets/museums/catalog_fasttrack_eu_four_museums_20261130_001.json',
      'assets/museums/catalog_fasttrack_museum3_20261201_001.json',
      'assets/museums/catalog_fasttrack_parismusees_20261130_001.json',
      // Actual accession- and image-rights-verified Finnish institution pack.
      'assets/museums/catalog_fasttrack_fng_20261130_001.json',
      'assets/museums/catalog_fasttrack_detroit_20261130_001.json',
      'assets/museums/catalog_fasttrack_belvedere_20261130_001.json',
      'assets/museums/catalog_global.json',
      // Fast Track 2.0: 3 x 100 new CC0 official Cleveland paintings,
      // source-ID deduplicated and never bundled as phantom local WebPs.
      'assets/museums/catalog_fasttrack_cleveland_20261129_001.json',
      'assets/museums/catalog_fasttrack_cleveland_20261129_002.json',
      'assets/museums/catalog_fasttrack_cleveland_20261129_003.json',
      // 100 actual museum-licensed Walters images imported and decoded as WebP.
      'assets/museums/catalog_fasttrack_walters_20261130_001.json',
      // Real Yale paintings with per-canvas CC0 image rights and decoded WebPs.
      'assets/museums/catalog_fasttrack_yale_20261130_001.json',
      // Intentionally empty until per-image provenance and rights approval.
      'assets/museums/catalog_curated_commons.json',
      // Official NGA image records: only visible with explicit release flag.
      'assets/museums/catalog_nga_openaccess_20261127.json',
      ..._sourceBoundMetPacks.keys,
    ]) {
      final isPreviewPack = file.endsWith('/catalog.json') ||
          file.contains('/catalog_fasttrack_walters_') ||
          file.contains('/catalog_fasttrack_yale_') ||
          file.contains('/catalog_fasttrack_smithsonian_paintings_') ||
          file.contains('/catalog_fasttrack_nationalmuseum_') ||
          file.contains('/catalog_fasttrack_fng_') ||
          file.contains('/catalog_fasttrack_detroit_') ||
          file.contains('/catalog_fasttrack_belvedere_') ||
          file.contains('/catalog_fasttrack_wellcome_') ||
          file.contains('/catalog_fasttrack_eu_four_museums_') ||
          file.contains('/catalog_fasttrack_museum3_') ||
          file.contains('/catalog_fasttrack_parismusees_');
      try {
        final decoded = jsonDecode(await source.loadString(file));
        if (decoded is! List) continue;
        for (final item in decoded) {
          if (item is! Map<String, dynamic>) continue;
          final artwork = Artwork.fromJson(item);
          final metEvidence = _sourceBoundMetPacks[file];
          if (metEvidence != null &&
              !_validMetRecord(artwork, metEvidence)) continue;
          if (!artwork.displayable ||
              artwork.museumName.trim().isEmpty ||
              artwork.museumNativeId.trim().isEmpty ||
              artwork.rightsEvidenceUrl.trim().isEmpty) continue;
          final license = artwork.rightsLicense.toLowerCase();
          if (artwork.isCuratedOfficialNga &&
              !artwork.curatedNgaReleaseReady) continue;
          if (artwork.isCuratedCommons) {
            // CC BY / BY-SA are distinct from public domain. They require
            // independently reviewed image credits and worldwide rights.
            if (!artwork.curatedCommonsReleaseReady) continue;
          } else if (!license.contains('cc0') &&
              !license.contains('public domain')) {
            continue;
          }
          final rights = Uri.tryParse(artwork.rightsEvidenceUrl);
          if (rights == null || rights.scheme != 'https' ||
              rights.userInfo.isNotEmpty ||
              (rights.hasPort && rights.port != 443)) continue;
          // A metadata-only entry MUST NOT claim a packaged WebP exists.
          if (isPreviewPack && !artwork.hasBundledPreview) continue;
          if (!isPreviewPack && artwork.bootstrapAsset.isNotEmpty) continue;
          unique.putIfAbsent(artwork.catalogKey, () => artwork);
        }
      } catch (_) {
        // Fail this pack closed, not the entire already-readable collection.
      }
    }
    return List.unmodifiable(unique.values);
  }

  /// Preserve 72 original local AIC records and stable museum identity.
  static List<Artwork> combine(
      Iterable<Artwork> original, Iterable<Artwork> additional) {
    final unique = <String, Artwork>{};
    for (final work in original.followedBy(additional)) {
      if (work.displayable) unique.putIfAbsent(work.catalogKey, () => work);
    }
    return List.unmodifiable(unique.values);
  }
}
