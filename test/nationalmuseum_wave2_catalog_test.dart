import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'support/fasttrack_counts.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  test('Nationalmuseum wave2 adds only genuine new source IDs and WebPs', () async {
    final prior = jsonDecode(await rootBundle.loadString(
      'assets/museums/catalog_fasttrack_nationalmuseum_20261130_001.json')) as List;
    final next = jsonDecode(await rootBundle.loadString(
      'assets/museums/catalog_fasttrack_nationalmuseum_20261130_002.json')) as List;
    // The third source-reviewed batch is additive; wave 2 must not assume
    // Nationalmuseum stops at 99+30 after a valid later import.
    final third = jsonDecode(await rootBundle.loadString(
      'assets/museums/catalog_fasttrack_nationalmuseum_20261130_003.json')) as List;
    expect(third.length, fastTrackNationalmuseumWave3NetNewCount);
    expect(prior.length,fastTrackNationalmuseumNetNewCount);
    expect(next.length,fastTrackNationalmuseumWave2NetNewCount);
    expect(next.length,inInclusiveRange(0,100));
    final priorIds = prior.map((a)=>(a as Map)['museum_native_id']).toSet();
    final newIds = <String>{};
    for(final item in next) {
      final work=Artwork.fromJson(item as Map<String,dynamic>);
      expect(work.displayable,isTrue);
      expect(work.nationalmuseumRightsEvidenceComplete,isTrue);
      expect(work.hasBundledPreview,isTrue);
      expect(work.museumName,'Nationalmuseum, Stockholm');
      expect(priorIds.contains(work.museumNativeId),isFalse);
      expect(newIds.add(work.museumNativeId),isTrue);
      final bitmap=await rootBundle.load(work.bootstrapAsset);
      expect(bitmap.lengthInBytes,inInclusiveRange(250,32000));
      expect(bitmap.buffer.asUint8List(0,4),[82,73,70,70]);
    }
    final catalog=await const MuseumCatalog().bundled();
    final fourth = jsonDecode(await rootBundle.loadString(
      'assets/museums/catalog_fasttrack_nationalmuseum_20261201_004.json')) as List;
    expect(fourth.length, fastTrackNationalmuseumWave4NetNewCount);
    expect(catalog.where((a)=>a.museumSource=='nationalmuseum').length,
        prior.length+next.length+third.length+fourth.length);
  });
}
