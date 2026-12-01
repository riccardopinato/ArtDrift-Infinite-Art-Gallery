import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'support/fasttrack_counts.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  test('FNG source image pack only publishes real source-bound accession IDs', () async {
    final raw = jsonDecode(await rootBundle.loadString(
      'assets/museums/catalog_fasttrack_fng_20261130_001.json')) as List;
    expect(raw.length, fastTrackFngNetNewCount);
    expect(raw.length, inInclusiveRange(0, 17));
    final ids = <String>{};
    final names = <String>{};
    for (final item in raw) {
      final work = Artwork.fromJson(item as Map<String, dynamic>);
      expect(work.displayable, isTrue, reason: work.catalogKey);
      expect(work.fngRightsEvidenceComplete, isTrue);
      expect(work.rightsLicense == 'CC0' ||
             work.rightsLicense == 'Public Domain', isTrue);
      expect(work.museumSource, 'fng');
      expect(work.hasBundledPreview, isTrue);
      expect(ids.add(work.sourceIdentity), isTrue);
      names.add(work.museumName);
      final bytes = await rootBundle.load(work.bootstrapAsset);
      expect(bytes.lengthInBytes, inInclusiveRange(200, 32000));
      expect(bytes.buffer.asUint8List(0, 4), [82, 73, 70, 70]);
    }
    expect(names.difference({
      'Ateneum Art Museum, Helsinki',
      'Sinebrychoff Art Museum, Helsinki'}), isEmpty);
    final catalog = await const MuseumCatalog().bundled();
    expect(catalog.where((a) => a.museumSource == 'fng').length, raw.length);
  });
  test('No metadata-only new museum entry can bypass rights gate', () {
    final example = Artwork(
      id: 11066322414, title: 'Source painting', artist: 'Source painter',
      date: '1870', imageId: '66322414', publicDomain: true,
      artworkType: 'Painting', museumSource: 'fng',
      museumName: 'Ateneum Art Museum, Helsinki',
      museumNativeId: 'A I 291',
      sourceIdentity: 'fng:AI291',
      rightsLicense: 'CC0',
      rightsEvidenceUrl: 'https://commons.wikimedia.org/wiki/File:Work.jpg',
      remoteMuseumUrl: 'https://commons.wikimedia.org/wiki/File:Work.jpg',
      remotePreviewUrl: 'https://upload.wikimedia.org/wikipedia/commons/a/a0/work.jpg',
      remoteFullUrl: 'https://upload.wikimedia.org/wikipedia/commons/a/a0/work.jpg',
      imageLicenseUrl: 'https://creativecommons.org/publicdomain/zero/1.0/',
    );
    expect(example.displayable, isFalse);
  });
}
