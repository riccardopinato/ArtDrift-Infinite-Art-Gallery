import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'support/fasttrack_counts.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('DIA real image pack requires exact accession and decoded WebP', () async {
    final raw = jsonDecode(await rootBundle.loadString(
      'assets/museums/catalog_fasttrack_detroit_20261130_001.json')) as List;
    expect(raw.length, fastTrackDetroitNetNewCount);
    expect(raw.length, inInclusiveRange(0, 4));
    final ids = <String>{};
    final accessions = <String>{};
    for (final item in raw) {
      final work = Artwork.fromJson(item as Map<String, dynamic>);
      expect(work.detroitRightsEvidenceComplete, isTrue);
      expect(work.displayable, isTrue);
      expect(work.hasBundledPreview, isTrue);
      expect(work.museumName, 'Detroit Institute of Arts');
      expect(work.museumSource, 'detroit');
      expect(work.rightsLicense, 'Public Domain');
      expect(ids.add(work.sourceIdentity), isTrue);
      expect(accessions.add(work.museumNativeId), isTrue);
      final bitmap = await rootBundle.load(work.bootstrapAsset);
      expect(bitmap.lengthInBytes, inInclusiveRange(250, 32000));
      expect(bitmap.buffer.asUint8List(0, 4), [82, 73, 70, 70]);
    }
    expect(accessions.difference({'10.21','07.8','55.227','16.16'}), isEmpty);
    final actual = await const MuseumCatalog().bundled();
    expect(actual.where((a) => a.museumSource == 'detroit').length, raw.length);
  });
}
