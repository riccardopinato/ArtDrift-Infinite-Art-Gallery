import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'support/fasttrack_counts.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  test('Belvedere exact accession PD paintings have genuine bundled WebPs', () async {
    final raw = jsonDecode(await rootBundle.loadString(
      'assets/museums/catalog_fasttrack_belvedere_20261130_001.json')) as List;
    expect(raw.length, fastTrackBelvedereNetNewCount);
    expect(raw.length, inInclusiveRange(0, 4));
    final ids = <String>{};
    final accessions = <String>{};
    for (final item in raw) {
      final work = Artwork.fromJson(item as Map<String, dynamic>);
      expect(work.belvedereRightsEvidenceComplete, isTrue);
      expect(work.displayable, isTrue);
      expect(work.hasBundledPreview, isTrue);
      expect(work.museumName, 'Belvedere, Vienna');
      expect(work.museumSource, 'belvedere');
      expect(ids.add(work.sourceIdentity), isTrue);
      expect(accessions.add(work.museumNativeId), isTrue);
      final bitmap = await rootBundle.load(work.bootstrapAsset);
      expect(bitmap.lengthInBytes, inInclusiveRange(250,32000));
      expect(bitmap.buffer.asUint8List(0,4), [82,73,70,70]);
    }
    expect(accessions.difference({'912','5434','4402','10500'}), isEmpty);
    final catalog = await const MuseumCatalog().bundled();
    expect(catalog.where((a) => a.museumSource == 'belvedere').length, raw.length);
  });
}
