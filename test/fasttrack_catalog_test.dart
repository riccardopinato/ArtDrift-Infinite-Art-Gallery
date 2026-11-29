import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  const files = <String>[
    'assets/museums/catalog_fasttrack_cleveland_20261129_001.json',
    'assets/museums/catalog_fasttrack_cleveland_20261129_002.json',
    'assets/museums/catalog_fasttrack_cleveland_20261129_003.json',
  ];

  test('each batch has precisely 100 licensed sourced HD paintings', () async {
    final ids = <String>{};
    for (final file in files) {
      final json = jsonDecode(await rootBundle.loadString(file));
      expect(json, isA<List<dynamic>>());
      final items = json as List<dynamic>;
      expect(items.length, 100, reason: file);
      for (final value in items) {
        final row = value as Map<String, dynamic>;
        final artwork = Artwork.fromJson(row);
        expect(artwork.displayable, isTrue);
        expect(artwork.rightsLicense, 'CC0');
        expect(artwork.artworkType, 'Painting');
        expect(artwork.museumSource, 'cleveland');
        expect(artwork.museumNativeId.isNotEmpty, isTrue);
        expect(artwork.hasBundledPreview, isFalse);
        expect(artwork.remoteFullUrl.startsWith(
            'https://openaccess-cdn.clevelandart.org/'), isTrue);
        expect(artwork.rightsEvidenceUrl,
            'https://openaccess-api.clevelandart.org/api/artworks/'
            '${artwork.museumNativeId}');
        expect(artwork.imageUrl(width: 400), artwork.remotePreviewUrl);
        expect(artwork.imageUrl(width: 843), artwork.remoteFullUrl);
        expect(ids.add(artwork.catalogKey), isTrue);
      }
    }
    expect(ids.length, 300);
  });

  test('real bundled museum loader contains all 300 without duplicates',
      () async {
    final museum = await const MuseumCatalog().bundled();
    final index = <String, Artwork>{
      for (final art in museum) art.catalogKey: art,
    };
    expect(index.length, museum.length);
    for (final file in files) {
      final raw = jsonDecode(await rootBundle.loadString(file)) as List;
      for (final row in raw) {
        final art = Artwork.fromJson((row as Map).cast<String, dynamic>());
        expect(index.containsKey(art.catalogKey), isTrue,
            reason: art.catalogKey);
      }
    }
  });
}
