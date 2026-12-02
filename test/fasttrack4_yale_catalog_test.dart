import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'package:artdrift/services/art_museum_diversity.dart';
import 'package:artdrift/services/artwork_editorial_catalog.dart';
import 'support/fasttrack_counts.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const catalog = 'assets/museums/catalog_fasttrack_yale_20261130_001.json';

  test('genuine Yale IIIF CC0 images with original source IDs', () async {
    final raw = jsonDecode(await rootBundle.loadString(catalog)) as List;
    expect(raw.length, inInclusiveRange(40, 500));
    final keys = <String>{};
    var bytes = 0;
    for (final item in raw) {
      final work = Artwork.fromJson((item as Map).cast<String, dynamic>());
      expect(work.museumSource, 'yale');
      expect(work.artworkType, 'Painting');
      expect(work.displayable, isTrue, reason: work.title);
      expect(work.hasBundledPreview, isTrue);
      expect(work.rightsLicense, 'CC0');
      expect(work.museumNativeId.isNotEmpty, isTrue);
      expect(work.id, 8000000000 + int.parse(work.museumNativeId));
      expect(work.sourceIdentity, 'yale:${work.museumNativeId}');
      expect(keys.add(work.sourceIdentity), isTrue);
      expect(work.bootstrapAsset,
          'assets/museums/thumbs/yale_${work.id}.webp');
      expect(work.remotePreviewUrl,
          startsWith('https://images.collections.yale.edu/iiif/2/ycba:'));
      expect(work.rightsEvidenceUrl, startsWith(
          'https://manifests.collections.yale.edu/v2/ycba/obj/'));
      final file = await rootBundle.load(work.bootstrapAsset);
      bytes += file.lengthInBytes;
      expect(file.lengthInBytes, greaterThan(100));
      expect(file.lengthInBytes, lessThanOrEqualTo(32000));
      final x = file.buffer.asUint8List();
      expect(String.fromCharCodes(x.take(4)), 'RIFF');
      expect(String.fromCharCodes(x.skip(8).take(4)), 'WEBP');
    }
    expect(keys.length, raw.length);
    expect(bytes, lessThanOrEqualTo(raw.length * 32000));
  });

  test('cumulative Yale cohort included in catalog with World Tour quota',
      () async {
    final museum = await const MuseumCatalog().bundled();
    final selected = museum.where((x) => x.museumSource == 'yale').toList();
    final raw = jsonDecode(await rootBundle.loadString(catalog)) as List;
    expect(selected.length, raw.length);
    final world = ArtMuseumDiversity.select(museum, maxPerMuseum: 160);
    // World Tour deliberately limits each museum to 160: a larger museum
    // catalog remains browseable without monopolizing the world canvas.
    expect(world.where((x) => x.museumSource == 'yale').length,
        raw.length > 160 ? 160 : raw.length);
    expect(world.map((x) => x.catalogKey).toSet().length, world.length);
  });

  test('source-reviewed Yale captions loaded with exact source facts',
      () async {
    final pack = await ArtEditorialCatalog.load();
    final raw = jsonDecode(await rootBundle.loadString(catalog)) as List;
    expect(pack.length, 200 + raw.length + fastTrackNgaModernDisplayCount);
    for (final item in raw) {
      final artwork = Artwork.fromJson((item as Map).cast<String, dynamic>());
      final entry = pack[artwork.sourceIdentity];
      expect(entry, isNotNull, reason: artwork.sourceIdentity);
      expect(entry!.matchesArtwork(artwork), isTrue);
      for (final loc in ArtEditorialCatalog.locales) {
        expect(entry.textFor(loc), isNotNull);
        expect(entry.textFor(loc)!['short'], contains(artwork.title));
        expect(entry.textFor(loc)!['detail'], contains(artwork.date));
      }
    }
  });
}
