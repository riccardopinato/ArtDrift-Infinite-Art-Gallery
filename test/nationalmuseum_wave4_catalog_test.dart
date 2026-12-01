import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'support/fasttrack_counts.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('Nationalmuseum wave4 admits only real PDM images, not repeated native IDs', () async {
    const name = 'assets/museums/catalog_fasttrack_nationalmuseum_20261201_004.json';
    final rows = jsonDecode(await rootBundle.loadString(name)) as List;
    expect(rows.length, fastTrackNationalmuseumWave4NetNewCount);
    expect(rows.length, fastTrackNationalmuseumWave4PinnedCount);
    expect(rows.length, inInclusiveRange(0,100));
    final prior = <String>{};
    for (final id in [1, 2, 3]) {
      final index = id.toString().padLeft(3, '0');
      final old = jsonDecode(await rootBundle.loadString(
        'assets/museums/catalog_fasttrack_nationalmuseum_20261130_$index.json')) as List;
      for (final item in old) {
        expect(prior.add((item as Map)['museum_native_id'] as String), isTrue);
      }
    }
    expect(prior.length, 228);
    for (final item in rows) {
      final work = Artwork.fromJson((item as Map).cast<String,dynamic>());
      expect(work.displayable && work.nationalmuseumRightsEvidenceComplete, isTrue);
      expect(work.museumName, 'Nationalmuseum, Stockholm');
      expect(prior.add(work.museumNativeId), isTrue);
      expect(work.rightsLicense, 'Public Domain');
      expect(work.rightsEvidenceUrl, startsWith('https://commons.wikimedia.org/wiki/File:'));
      expect(work.imageWidth, inInclusiveRange(90,480));
      expect(work.imageHeight, inInclusiveRange(90,480));
      final payload = await rootBundle.load(work.bootstrapAsset);
      expect(payload.lengthInBytes, inInclusiveRange(250,32000));
      final bytes = payload.buffer.asUint8List();
      expect(bytes.take(4).toList(), [82,73,70,70]);
      expect(bytes.skip(8).take(4).toList(), [87,69,66,80]);
    }
    final integrated = await const MuseumCatalog().bundled();
    expect(integrated.where((work) => work.museumSource == 'nationalmuseum').length,
      228 + rows.length);
  });
}
