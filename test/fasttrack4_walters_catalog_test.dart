import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'package:artdrift/services/art_museum_diversity.dart';
import 'support/fasttrack_counts.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  const catalog = 'assets/museums/catalog_fasttrack_walters_20261130_001.json';

  test('100 new Walters paintings come from validated native source IDs',
      () async {
    final raw = jsonDecode(await rootBundle.loadString(catalog)) as List;
    expect(raw.length, 100);
    final ids = <String>{};
    final urls = <String>{};
    for (final item in raw) {
      final work = Artwork.fromJson((item as Map).cast<String, dynamic>());
      expect(work.displayable, isTrue, reason: work.title);
      expect(work.hasBundledPreview, isTrue);
      expect(work.museumSource, 'walters');
      expect(work.museumName, 'The Walters Art Museum');
      expect(work.artworkType, 'Painting');
      expect(work.rightsLicense, 'CC0');
      expect(work.imageLicenseUrl,
          'https://creativecommons.org/publicdomain/zero/1.0/');
      expect(work.rightsEvidenceUrl,
          'https://thewalters.org/about/policies/rights-reproductions/');
      expect(work.remotePreviewUrl.startsWith(
          'https://art.thewalters.org/images/raw/'), isTrue);
      expect(work.sourceIdentity, 'walters:${work.museumNativeId}');
      expect(work.id, 7000000000 + int.parse(work.museumNativeId));
      expect(work.bootstrapAsset,
          'assets/museums/thumbs/walters_${work.id}.webp');
      expect(ids.add(work.sourceIdentity), isTrue);
      expect(urls.add(work.bootstrapAsset), isTrue);
      expect(work.museumUrl, startsWith('https://purl.thewalters.org/art/'));
    }
    expect(ids.length, 100);
    expect(urls.length, 100);
  });

  test('all 100 real source photographs are packaged as small WebP images',
      () async {
    final raw = jsonDecode(await rootBundle.loadString(catalog)) as List;
    var totalBytes = 0;
    for (final item in raw) {
      final work = Artwork.fromJson((item as Map).cast<String, dynamic>());
      final file = await rootBundle.load(work.bootstrapAsset);
      expect(file.lengthInBytes, greaterThan(100), reason: work.catalogKey);
      expect(file.lengthInBytes, lessThanOrEqualTo(32000),
          reason: work.catalogKey);
      final bytes = file.buffer.asUint8List();
      expect(String.fromCharCodes(bytes.take(4)), 'RIFF');
      expect(String.fromCharCodes(bytes.skip(8).take(4)), 'WEBP');
      totalBytes += file.lengthInBytes;
    }
    expect(totalBytes, lessThanOrEqualTo(3200000));
  });

  test('actual museum catalog and World Tour include Walters without repeats',
      () async {
    final works = await const MuseumCatalog().bundled();
    final own = works.where((x) => x.museumSource == 'walters').toList();
    expect(own.length, 100 + fastTrackWaltersWave2Count + fastTrackColorWaltersCount);
    expect(own.map((e) => e.catalogKey).toSet().length,
        100 + fastTrackWaltersWave2Count + fastTrackColorWaltersCount);
    final all = ArtMuseumDiversity.select(works, maxPerMuseum: 160);
    final walters = all.where((e) => e.museumSource == 'walters').toList();
    expect(walters.length, (100 + fastTrackWaltersWave2Count + fastTrackColorWaltersCount).clamp(0, 160));
    expect(all.map((e) => e.catalogKey).toSet().length, all.length);
  });
}
