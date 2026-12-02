import 'support/fasttrack_counts.dart';
import 'dart:convert';
import 'package:artdrift/services/art_joyful_palette.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/services/art_offline_thumbnail_index.dart';
import 'package:artdrift/services/catalog_service.dart';
import 'package:flutter/services.dart' show rootBundle;
import 'package:flutter_test/flutter_test.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('pixel manifest binds exact 4500 source IDs; colorful 2400 remain image-backed', () async {
    await ArtOfflineThumbnailIndex.instance.initialize();
    final source = CatalogService(); addTearDown(source.close);
    final catalog = await source.load();
    expect(catalog.length, 4500+fastTrackClevelandCount+fastTrackWaltersCount+fastTrackWaltersWave2Count+fastTrackColorCount+fastTrackLenbachhausCount+fastTrackNgaModernDisplayCount+fastTrackYaleCount+fastTrackSmithsonianNetNewCount+fastTrackNationalmuseumNetNewCount+fastTrackNationalmuseumWave2NetNewCount+fastTrackNationalmuseumWave3NetNewCount+fastTrackNationalmuseumWave4NetNewCount+fastTrackFngNetNewCount+fastTrackDetroitNetNewCount+fastTrackBelvedereNetNewCount+fastTrackWellcomeNetNewCount+fastTrackEuMultiNetNewCount+fastTrackMuseum3NetNewCount+fastTrackParisMuseesNetNewCount);
    final scores = await ArtJoyfulPalette.load(catalog);
    expect(scores.length, 4500);
    expect(scores.containsKey(catalog.first.catalogKey), true);
    final selected = ArtJoyfulPalette.select(catalog, scores);
    expect(selected.length, 2400);
    expect(selected.map((a) => a.catalogKey).toSet().length, 2400);
    expect(selected.every((a)=>a.hasBundledPreview ||
        ArtOfflineThumbnailIndex.instance.has(a)),true);
    final mean = selected.map((a)=>scores[a.catalogKey]!).reduce((a,b)=>a+b)
        / selected.length;
    expect(mean, greaterThan(85)); // original source playlist mean: 63.8
    expect(selected.any((a)=>a.artist.toLowerCase().contains('van gogh')),true);
  });

  test('new licensed museum IDs never invalidate historical source scores', () async {
    final original = Artwork(
      id: 21, title: 'Pinned', artist: 'Historic', date: '1890',
      imageId: '01234567-aaaa-bbbb-cccc-0123456789ab',
      publicDomain: true, artworkType: 'Painting');
    final addition = Artwork(
      id: 6825133028, title: 'Verified additional painting',
      artist: 'Source Artist', date: '1890', imageId: '',
      publicDomain: true, artworkType: 'Painting',
      museumSource: 'smithsonian',
      pixelManifestAdditive: true);
    final list = ArtJoyfulPalette.originalScoredCatalog([original, addition]);
    expect(list.map((art) => art.catalogKey).toList(), ['aic:21']);
    expect(Artwork.fromJson(addition.toJson()).pixelManifestAdditive, isTrue);
    expect(Artwork.fromJson(original.toJson()).pixelManifestAdditive, isFalse);
  });

  test('changed/duplicate source-ID catalog fails closed rather than mislabels pixels', () async {
    final source = CatalogService(); addTearDown(source.close);
    final catalog = await source.load();
    final raw = await rootBundle.loadString(ArtJoyfulPalette.assetPath);
    expect(() => ArtJoyfulPalette.decode(catalog.skip(1).toList(),raw),
      throwsFormatException);
    final changed = [...catalog];
    changed[0] = changed.last;
    expect(() => ArtJoyfulPalette.decode(changed,raw),throwsFormatException);
    final decoded = jsonDecode(raw) as Map<String,dynamic>;
    decoded['score_bytes_base64'] = base64Encode([1,2,3]);
    expect(() => ArtJoyfulPalette.decode(catalog,jsonEncode(decoded)),
      throwsFormatException);
  });
}
