import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'support/fasttrack_counts.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  test('Four new European institutions only enter after file PD and real WebP', () async {
    final raw=jsonDecode(await rootBundle.loadString(
      'assets/museums/catalog_fasttrack_eu_four_museums_20261130_001.json')) as List;
    expect(raw.length,fastTrackEuMultiNetNewCount);
    expect(raw.length,inInclusiveRange(0,8));
    final ids=<String>{};
    final museums=<String>{};
    final inventories=<String>{};
    for(final item in raw) {
      final work=Artwork.fromJson(item as Map<String,dynamic>);
      expect(work.europeanMuseumRightsEvidenceComplete,isTrue);
      expect(work.displayable,isTrue);
      expect(work.hasBundledPreview,isTrue);
      expect(ids.add(work.sourceIdentity),isTrue);
      expect(inventories.add(work.museumName+':'+work.museumNativeId),isTrue);
      museums.add(work.museumName);
      final blob=await rootBundle.load(work.bootstrapAsset);
      expect(blob.lengthInBytes,inInclusiveRange(250,32000));
      expect(blob.buffer.asUint8List(0,4),[82,73,70,70]);
    }
    expect(museums.difference({
      'Mauritshuis, The Hague','Pinacoteca di Brera, Milan',
      'The National Gallery, London','Kunsthistorisches Museum, Vienna',
      'Uffizi Gallery, Florence',
    }),isEmpty);
    final catalog=await const MuseumCatalog().bundled();
    expect(catalog.where((a)=>a.museumSource=='europd').length,raw.length);
  });
}
