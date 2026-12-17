import 'dart:convert';

import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'package:artdrift/search/gallery_search.dart';
import 'package:artdrift/services/artwork_editorial_catalog.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import 'support/fasttrack_counts.dart';

class _MetBundle extends CachingAssetBundle {
  _MetBundle(this.rows);

  final List<Map<String, dynamic>> rows;

  @override
  Future<ByteData> load(String key) async =>
      ByteData.sublistView(utf8.encode(jsonEncode(
        key == MuseumCatalog.metPack ? rows : const [],
      )));
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  Future<List<Map<String, dynamic>>> readPack() async {
    final raw = await rootBundle.loadString(MuseumCatalog.metPack);
    return (jsonDecode(raw) as List).cast<Map<String, dynamic>>();
  }

  test('Met online wave keeps 100 distinct searchable original identities',
      () async {
    final records = await readPack();
    expect(records.length, fastTrackMetNetNewCount);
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

  test('missing rights, drifted ID, impostor host and duplicates fail closed',
      () async {
    final row = (await readPack()).first;
    final next = (await readPack()).last;
    for (final mutation in <Map<String, dynamic>>[
      {'is_public_domain': false},
      {'source_identity': 'met:0'},
      {'id': 42},
      {'source_provenance_verified': false},
      {'rights_evidence_url': next['rights_evidence_url']},
      {'remote_museum_url': next['remote_museum_url']},
      {'image_license_url': ''},
      {'pixel_manifest_additive': false},
      {'remote_preview_url': 'https://images.metmuseum.org.invalid/1.jpg'},
    ]) {
      final works = await const MuseumCatalog().bundled(bundle: _MetBundle([
        {...row, ...mutation}, next, next,
      ]));
      expect(works.single.catalogKey, Artwork.fromJson(next).catalogKey);
    }
  });
}
