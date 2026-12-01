import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'support/fasttrack_counts.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  test('Wellcome old painting source and licensed media are real WebP assets', () async {
    final raw=jsonDecode(await rootBundle.loadString(
      'assets/museums/catalog_fasttrack_wellcome_20261130_001.json')) as List;
    expect(raw.length,fastTrackWellcomeNetNewCount);
    expect(raw.length,inInclusiveRange(0,80));
    final museumIDs=<String>{};
    for(final item in raw) {
      final work=Artwork.fromJson(item as Map<String,dynamic>);
      expect(work.wellcomeRightsEvidenceComplete,isTrue);
      expect(work.displayable,isTrue);
      expect(work.hasBundledPreview,isTrue);
      expect(work.museumSource,'wellcome');
      expect(work.museumName,'Wellcome Collection, London');
      expect(museumIDs.add(work.museumNativeId),isTrue);
      expect(work.rightsLicense == 'CC0' ||
          work.rightsLicense == 'Public Domain',isTrue);
      final bitmap=await rootBundle.load(work.bootstrapAsset);
      expect(bitmap.lengthInBytes,inInclusiveRange(250,32000));
      expect(bitmap.buffer.asUint8List(0,4),[82,73,70,70]);
    }
    final catalog=await const MuseumCatalog().bundled();
    expect(catalog.where((a)=>a.museumSource=='wellcome').length,raw.length);
  });
}
