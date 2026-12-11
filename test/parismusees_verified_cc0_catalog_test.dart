import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'support/fasttrack_counts.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('Paris Musées: only authenticated official inventory and CC0 real WebPs', () async {
    final raw=jsonDecode(await rootBundle.loadString(
      'assets/museums/catalog_fasttrack_parismusees_20261130_001.json')) as List;
    expect(raw.length,fastTrackParisMuseesNetNewCount);
    expect(raw.length,inInclusiveRange(0,200));
    final officialIds=<String>{};
    final inventories=<String>{};
    for(final item in raw) {
      final work=Artwork.fromJson(item as Map<String,dynamic>);
      expect(work.parisMuseesRightsEvidenceComplete,isTrue);
      expect(work.displayable,isTrue);
      expect(work.rightsLicense,'CC0');
      expect(work.hasBundledPreview,isTrue);
      expect(work.museumName.trim(),isNotEmpty);
      expect(work.museumNativeId.trim(),isNotEmpty);
      expect(officialIds.add(work.sourceIdentity),isTrue);
      expect(inventories.add(work.museumName+':'+work.museumNativeId),isTrue);
      final bitmap=await rootBundle.load(work.bootstrapAsset);
      expect(bitmap.lengthInBytes,inInclusiveRange(250,32000));
      final bytes=bitmap.buffer.asUint8List();
      expect(bytes.sublist(0,4),[82,73,70,70]); // RIFF
      expect(bytes.sublist(8,12),[87,69,66,80]); // WEBP
    }
    final catalog=await const MuseumCatalog().bundled();
    expect(catalog.where((a)=>a.museumSource=='parismusees').length,raw.length);
  });
}
