import 'dart:convert';

import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'package:artdrift/search/gallery_search.dart';
import 'package:artdrift/services/art_museum_diversity.dart';
import 'package:artdrift/services/art_offline_thumbnail_index.dart';
import 'package:artdrift/services/artwork_editorial_catalog.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import 'support/fasttrack_counts.dart';

class _MetBundle extends CachingAssetBundle {
  _MetBundle(this.path, this.rows);

  final String path;

  final List<Map<String, dynamic>> rows;

  @override
  Future<ByteData> load(String key) async =>
      ByteData.sublistView(utf8.encode(jsonEncode(
        key == path ? rows : const [],
      )));
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  Future<List<Map<String, dynamic>>> readPack(String path) async {
    final raw = await rootBundle.loadString(path);
    return (jsonDecode(raw) as List).cast<Map<String, dynamic>>();
  }

  for (final (path, count) in const [
    (MuseumCatalog.metPack, fastTrackMetWave1Count),
    (MuseumCatalog.metWave2Pack, fastTrackMetWave2Count),
  ]) {
    test('Met pack $path keeps distinct searchable original identities',
        () async {
      final records = await readPack(path);
      expect(records.length, count);
      final works = await const MuseumCatalog().bundled();
      final index = {for (final item in works) item.catalogKey: item};
      expect(index.length, works.length);
      final texts = await ArtEditorialCatalog.load();
      final keys = <String>{};
      for (final row in records) {
        final work = Artwork.fromJson(row);
        expect(keys.add(work.sourceIdentity), isTrue);
        final loaded = index[work.catalogKey]!;
        expect(loaded.sourceIdentity, work.sourceIdentity);
        expect(loaded.hasBundledPreview, isFalse);
        expect(loaded.bootstrapAsset, isEmpty);
        expect(loaded.pixelManifestAdditive, isTrue);
        expect(loaded.commerciallyApproved, isFalse);
        expect(loaded.imageUrl(width: 400), work.remotePreviewUrl);
        expect(loaded.imageUrl(width: 843), work.remotePreviewUrl);
        final entry = texts[loaded.sourceIdentity]!;
        expect(entry.matchesArtwork(loaded), isTrue);
        for (final locale in ArtEditorialCatalog.locales) {
          final copy = entry.textFor(locale)!;
          expect(copy['short'], contains(loaded.title));
          expect(copy['short'], contains(loaded.artist));
          expect(copy['detail'], contains(loaded.date));
        }
      }
      final first = Artwork.fromJson(records.first);
      final matches = GallerySearch(works).find(first.title,
          scope: ArtworkSearchScope.title);
      expect(matches.map((item) => item.catalogKey), contains(first.catalogKey));
    });

    test('Met pack $path stays outside the offline World Tour', () async {
      final rows = await readPack(path);
      final keys = {for (final row in rows) Artwork.fromJson(row).catalogKey};
      final works = await const MuseumCatalog().bundled();
      final offline = ArtOfflineThumbnailIndex.instance;
      offline.loadFromManifest(await rootBundle.loadString(
          'web/museum_thumbs/manifest.json'));
      final tour = ArtMuseumDiversity.select(works,
          maxPerMuseum: 160,
          hasPreview: (art) => art.hasBundledPreview || offline.has(art));
      expect(tour.length, greaterThan(2));
      expect(tour.any((art) => keys.contains(art.catalogKey)), isFalse);
    });

    test('Met pack $path rejects missing rights, drifted IDs and bad URLs',
        () async {
      final row = (await readPack(path)).first;
      final next = (await readPack(path)).last;
      for (final mutation in <Map<String, dynamic>>[
        {'is_public_domain': false},
        {'source_identity': 'met:0'},
        {'id': 42},
        {'source_provenance_verified': false},
        {'rights_review_reference': 'docs/incorrect.json'},
        {'rights_evidence_url': next['rights_evidence_url']},
        {'remote_museum_url': next['remote_museum_url']},
        {'image_license_url': ''},
        {'pixel_manifest_additive': false},
        {'remote_preview_url': 'https://images.metmuseum.org.invalid/1.jpg'},
        {'remote_full_url': 'https://images.metmuseum.org.invalid/1.jpg'},
      ]) {
        final works = await const MuseumCatalog().bundled(bundle: _MetBundle(path, [
          {...row, ...mutation}, next, next,
        ]));
        expect(works.single.catalogKey, Artwork.fromJson(next).catalogKey);
      }
    });
  }
}
