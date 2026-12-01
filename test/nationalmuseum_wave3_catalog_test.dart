import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'support/fasttrack_counts.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  test('Nationalmuseum wave3 preserves prior 129 source IDs and validates WebP', () async {
    final prior1=jsonDecode(await rootBundle.loadString(
      'assets/museums/catalog_fasttrack_nationalmuseum_20261130_001.json')) as List;
    final prior2=jsonDecode(await rootBundle.loadString(
      'assets/museums/catalog_fasttrack_nationalmuseum_20261130_002.json')) as List;
    final third=jsonDecode(await rootBundle.loadString(
      'assets/museums/catalog_fasttrack_nationalmuseum_20261130_003.json')) as List;
    expect(third.length, fastTrackNationalmuseumWave3NetNewCount);
    expect(third.length, inInclusiveRange(0,100));
    final priorIds = [...prior1,...prior2].map((e)=>(e as Map)['museum_native_id']).toSet();
    final newIds = <String>{};
    for(final item in third) {
      final work=Artwork.fromJson(item as Map<String,dynamic>);
      expect(work.displayable,isTrue);
      expect(work.nationalmuseumRightsEvidenceComplete,isTrue);
      expect(work.hasBundledPreview,isTrue);
      // A downloaded source image may be larger than its actual 32KB
      // bundled WebP. Width/height must describe the embedded pixels,
      // not the upstream Commons bitmap.
      final dimensions = item['thumbnail'] as Map<String, dynamic>;
      expect(dimensions['width'], inInclusiveRange(90, 480));
      expect(dimensions['height'], inInclusiveRange(90, 480));
      expect(priorIds.contains(work.museumNativeId),isFalse);
      expect(newIds.add(work.museumNativeId),isTrue);
      final bitmap=await rootBundle.load(work.bootstrapAsset);
      expect(bitmap.lengthInBytes,inInclusiveRange(250,32000));
      expect(bitmap.buffer.asUint8List(0,4),[82,73,70,70]);
    }
    final catalog=await const MuseumCatalog().bundled();
    final fourth=jsonDecode(await rootBundle.loadString(
      'assets/museums/catalog_fasttrack_nationalmuseum_20261201_004.json')) as List;
    expect(catalog.where((a)=>a.museumSource=='nationalmuseum').length,
      prior1.length+prior2.length+third.length+fourth.length);
  });
}
