import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'support/fasttrack_counts.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const pack = 'assets/museums/catalog_fasttrack_walters_20261201_002.json';

  test('second Walters pack contains only real admitted museum source IDs',
      () async {
    final catalog = jsonDecode(await rootBundle.loadString(pack)) as List;
    expect(catalog.length, fastTrackWaltersWave2Count);
    final nativeIds = <String>{};
    final paths = <String>{};
    for (final item in catalog) {
      final work = Artwork.fromJson((item as Map).cast<String, dynamic>());
      expect(work.displayable, isTrue, reason:work.title);
      expect(work.hasBundledPreview, isTrue);
      expect(work.museumSource, 'walters');
      expect(work.museumName, 'The Walters Art Museum');
      expect(work.artworkType, 'Painting');
      expect(work.rightsLicense, 'CC0');
      expect(work.imageLicenseUrl,
          'https://creativecommons.org/publicdomain/zero/1.0/');
      expect(work.rightsEvidenceUrl,
          'https://thewalters.org/about/policies/rights-reproductions/');
      expect(work.remotePreviewUrl,
          startsWith('https://art.thewalters.org/images/raw/'));
      expect(work.sourceIdentity,'walters:${work.museumNativeId}');
      expect(work.id, 7000000000 + int.parse(work.museumNativeId));
      expect(work.bootstrapAsset,
          'assets/museums/thumbs/walters_${work.id}.webp');
      expect(nativeIds.add(work.museumNativeId), isTrue);
      expect(paths.add(work.bootstrapAsset), isTrue);
      final original = await rootBundle.load(work.bootstrapAsset);
      expect(original.lengthInBytes, inInclusiveRange(201,32000));
      final bytes = original.buffer.asUint8List();
      expect(String.fromCharCodes(bytes.take(4)), 'RIFF');
      expect(String.fromCharCodes(bytes.skip(8).take(4)), 'WEBP');
    }
    final original = jsonDecode(await rootBundle.loadString(
      'assets/museums/catalog_fasttrack_walters_20261130_001.json',
    )) as List;
    final originalNative = original.map((item) =>
       (item as Map)['museum_native_id'].toString()).toSet();
    expect(nativeIds.intersection(originalNative), isEmpty);
  });

  test('wave 2 is actually visible in MuseumCatalog without duplication',
      () async {
    final works = await const MuseumCatalog().bundled();
    final own = works.where((x) => x.museumSource=='walters').toList();
    expect(own.length, 100 + fastTrackWaltersWave2Count + fastTrackColorWaltersCount);
    expect(own.map((x) => x.catalogKey).toSet().length, own.length);
  });
}
