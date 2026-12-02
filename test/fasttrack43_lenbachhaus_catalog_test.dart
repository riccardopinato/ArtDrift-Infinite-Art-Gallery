import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'support/fasttrack_counts.dart';
void main(){
  TestWidgetsFlutterBinding.ensureInitialized();
  test('Lenbachhaus actual CC0 local images and runtime admission',() async{
    final rows=jsonDecode(await rootBundle.loadString('assets/museums/catalog_fasttrack_modern_lenbachhaus_20261201.json')) as List;
    expect(rows.length,fastTrackLenbachhausCount);
    final keys=<String>{};
    for(final r in rows){
      final a=Artwork.fromJson((r as Map).cast<String,dynamic>());
      expect(a.displayable,isTrue);
      expect(a.hasBundledPreview,isTrue);
      expect(a.rightsLicense,'CC0');
      expect(keys.add(a.catalogKey),isTrue);
      expect(a.museumUrl,startsWith('https://www.lenbachhaus.de/'));
      final data=await rootBundle.load(a.bootstrapAsset);
      expect(data.lengthInBytes,inInclusiveRange(201,32000));
      expect(Artwork.fromJson({...a.toJson(),'rights_license':'CC BY-NC'}).displayable,isFalse);
    }
    final all=await const MuseumCatalog().bundled();
    expect(all.where((a)=>a.museumSource=='lenbachhaus').length,rows.length);
  });
}
