import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'package:artdrift/services/artwork_editorial_catalog.dart';
import 'support/fasttrack_counts.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  test('143 pinned NGA modern artworks have factual captions in six languages', () async {
    final raw = jsonDecode(await rootBundle.loadString(
        'assets/gallery/editorial_nga_modern_6lang.json')) as Map<String, dynamic>;
    expect((raw['records'] as List).length, fastTrackNgaModernDisplayCount);
    final entries = await ArtEditorialCatalog.load();
    final works = (await const MuseumCatalog().bundled())
        .where((art) => art.museumSource == 'ngamodern').toList();
    expect(works.length, fastTrackNgaModernDisplayCount);
    for (final art in works) {
      final item = entries[art.sourceIdentity];
      expect(item, isNotNull, reason:art.sourceIdentity);
      expect(item!.matchesArtwork(art), isTrue);
      expect(item.locales.keys.toSet(), ArtEditorialCatalog.locales);
      for (final language in ArtEditorialCatalog.locales) {
        expect(item.textFor(language)!['short']!.length, greaterThan(15));
        expect(item.textFor(language)!['detail']!, contains(art.date));
        expect(item.textFor(language)!['detail']!, contains(art.medium));
      }
    }
    expect(entries.containsKey('ngamodern:46631'), isFalse);
    expect(entries.containsKey('ngamodern:46615'), isFalse);
    expect(entries.containsKey('ngamodern:46616'), isFalse);
    expect(entries.containsKey('ngamodern:76206'), isFalse);
    expect(entries.containsKey('ngamodern:52350'), isFalse);
    expect(entries.containsKey('ngamodern:195681'), isFalse);
    expect(entries.containsKey('ngamodern:57652'), isFalse);
  });
}
