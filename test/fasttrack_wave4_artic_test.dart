import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'package:artdrift/services/art_joyful_palette.dart';
import 'package:artdrift/services/art_mobile_canvas_selection.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const file = 'assets/museums/catalog_fasttrack_aic_20261129_004.json';

  test('100 AIC paintings are genuinely public domain and have real IIIF IDs',
      () async {
    final values = jsonDecode(await rootBundle.loadString(file)) as List;
    expect(values, hasLength(100));
    final keys = <String>{};
    for (final raw in values) {
      final item = Artwork.fromJson((raw as Map).cast<String,dynamic>());
      expect(item.museumSource, 'aic');
      expect(item.displayable, isTrue);
      expect(item.publicDomain, isTrue);
      expect(item.artworkType, 'Painting');
      expect(item.rightsLicense, 'Public Domain');
      expect(item.sourceIdentity, 'aic:${item.id}');
      expect(item.rightsEvidenceUrl,
          'https://api.artic.edu/api/v1/artworks/${item.id}');
      expect(item.hasBundledPreview, isFalse);
      expect(item.imageUrl(width: 400).startsWith(
          'https://www.artic.edu/iiif/2/'), isTrue);
      expect(item.imageUrl(width: 1686), item.remoteFullUrl);
      expect(keys.add(item.catalogKey), isTrue);
    }
    expect(keys.length, 100);
  });

  test('AIC Wave4 is present in MuseumCatalog without changing old 4500 keys',
      () async {
    final full = await const MuseumCatalog().bundled();
    expect(full, hasLength(4900));
    final additions = full.where((item) => item.museumSource == 'aic' &&
        item.sourceIdentity.startsWith('aic:') &&
        item.rightsEvidenceUrl.startsWith(
            'https://api.artic.edu/api/v1/artworks/')).toList();
    expect(additions, hasLength(100));
    final original = ArtJoyfulPalette.originalScoredCatalog(full);
    expect(original, hasLength(4500));
    expect(original.any((item) => item.sourceIdentity.startsWith('aic:') &&
        item.rightsEvidenceUrl.startsWith(
            'https://api.artic.edu/api/v1/artworks/')), isFalse);
  });

  test('old stored camera playlist never acquires new AIC works', () async {
    SharedPreferences.setMockInitialValues({
      'artdrift.camera.x': 1012.0,
      'artdrift.camera.zoom': 0.81,
    });
    const old = Artwork(id: 34222, title: 'Old canvas', artist: 'Museum',
        date: '', imageId: '', publicDomain: true);
    const acquired = Artwork(id: 99301, title: 'Wave4',
        artist: 'Artist', date: '', imageId: '01234567-abcd-1234-abcd-0123456789ab',
        publicDomain: true, sourceIdentity: 'aic:99301',
        artworkType: 'Painting', rightsLicense: 'Public Domain',
        rightsEvidenceUrl: 'https://api.artic.edu/api/v1/artworks/99301');
    final selected = await ArtMobileCanvasSelection.select(
        const <Artwork>[old, acquired],
        initialColorPlaylist: const <Artwork>[old]);
    expect(selected.map((item) => item.catalogKey), ['aic:34222']);
    final prefs = await SharedPreferences.getInstance();
    expect(prefs.getDouble('artdrift.camera.x'), 1012.0);
    expect(prefs.getDouble('artdrift.camera.zoom'), 0.81);
  });
}
