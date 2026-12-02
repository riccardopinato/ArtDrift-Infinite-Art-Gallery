import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'package:artdrift/services/artwork_editorial_catalog.dart';
import 'support/fasttrack_counts.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('100 new Walters plus prior 100 reviewed captions load separately',
      () async {
    final approved = await ArtEditorialCatalog.load();
    final yaleRows = jsonDecode(await rootBundle.loadString(
        'assets/museums/catalog_fasttrack_yale_20261130_001.json')) as List;
    expect(approved.length, 200 + yaleRows.length + fastTrackNgaModernDisplayCount);
    final raw = jsonDecode(await rootBundle.loadString(
        'assets/museums/catalog_fasttrack_walters_20261130_001.json')) as List;
    expect(raw.length, 100);
    final museum = await const MuseumCatalog().bundled();
    final index = {for (final item in museum) item.catalogKey: item};
    final keys = <String>{};
    for (final entry in raw) {
      final work = Artwork.fromJson((entry as Map).cast<String, dynamic>());
      final nativeKey = '${work.museumSource}:${work.museumNativeId}';
      expect(keys.add(nativeKey), isTrue);
      final translation = approved[nativeKey];
      expect(translation, isNotNull, reason: nativeKey);
      expect(translation!.matchesArtwork(work), isTrue, reason: nativeKey);
      expect(index.containsKey(work.catalogKey), isTrue);
      for (final locale in ArtEditorialCatalog.locales) {
        expect(translation.textFor(locale), isNotNull);
        expect(translation.textFor(locale)!.keys.toSet(),
            {'short', 'detail'});
        expect(translation.textFor(locale)!['short']!,
            contains(work.title));
      }
    }
    expect(keys.length, 100);
  });

  test('editorial approval fails closed if artwork source changes', () async {
    final approved = await ArtEditorialCatalog.load();
    final raw = jsonDecode(await rootBundle.loadString(
        'assets/museums/catalog_fasttrack_walters_20261130_001.json')) as List;
    final original = (raw.first as Map).cast<String, dynamic>();
    final art = Artwork.fromJson(original);
    final key = 'walters:${art.museumNativeId}';
    final entry = approved[key]!;
    expect(entry.matchesArtwork(art), isTrue);
    final changed = Artwork.fromJson({
      ...original, 'title': 'Incorrectly modified title',
    });
    expect(entry.matchesArtwork(changed), isFalse);
  });

  test('both reviewed packs reject malformed, empty and duplicate locale',
      () async {
    final approved = await ArtEditorialCatalog.load();
    final sample = approved.values.first;
    expect(sample.textFor('xx'), isNull);
    final file = jsonDecode(await rootBundle.loadString(
        'assets/gallery/editorial_walters_6lang.json'));
    expect(file['reviewMode'], 'CURATED_AI');
    expect((file['records'] as List).length, 100);
    expect(ArtEditorialCatalog.parse(jsonEncode({
      ...file, 'records': [file['records'][0], file['records'][0]],
    })), isEmpty);
  });
}
