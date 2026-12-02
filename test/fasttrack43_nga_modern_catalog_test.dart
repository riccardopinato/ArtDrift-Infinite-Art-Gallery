import 'dart:convert';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'support/fasttrack_counts.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  test('NGA modern: only fully sourced official CC0 open access WebP', () async {
    final raw=jsonDecode(await rootBundle.loadString(
        'assets/museums/catalog_fasttrack_modern_nga_20261202.json')) as List;
    expect(raw.length,fastTrackNgaModernCount);
    final keys=<String>{};
    for(final item in raw) {
      final work=Artwork.fromJson((item as Map).cast<String,dynamic>());
      if (const <String>{'46631', '46615'}.contains(work.museumNativeId)) {
        expect(work.hasBundledPreview, isFalse);
        expect(work.bootstrapAsset, isEmpty);
        expect(item['commercially_approved'], isFalse);
        expect(work.ngaModernRightsEvidenceComplete, isFalse);
        expect(work.displayable, isFalse);
        expect(Artwork.fromJson({...work.toJson(),
          'commercially_approved': true,
          'worldwide_distribution_reviewed': true}).displayable, isFalse);
        continue;
      }
      expect(work.hasBundledPreview,isTrue);
      expect(work.ngaModernRightsEvidenceComplete,isTrue,reason:work.catalogKey);
      expect(work.displayable,isTrue);
      expect(keys.add(work.sourceIdentity),isTrue);
      expect(work.museumUrl,startsWith('https://www.nga.gov/artworks/'));
      const canonical = <String,String>{
        '157928':'village-sea-brittany',
        '164923':'still-life-oranges-and-lemons-blue-gloves',
        '46573':'woman-sunflower',
        '130841':'still-life-bottles-and-fruit',
        '54131':'murnau',
        '71239':'visit-couple-and-newcomer',
        '3238':'sketch-woman',
        '46542':'corner-moulin-de-la-galette',
        '46622':'basket-flowers',
        '46627':'olive-orchard',
        '52397':'political-drama',
        '56662':'baby-cradle',
        '61370':'landscape-le-pouldu',
        '71556':'large-vase-flowers',
        '72165':'chaperone',
        '92988':'nude',
        '108617':'bathers',
        '195704':'safe-money',
      };
      if (canonical.containsKey(work.museumNativeId)) {
        expect(work.museumUrl,
            'https://www.nga.gov/artworks/${work.museumNativeId}-${canonical[work.museumNativeId]}');
      } else {
        final url = Uri.parse(work.museumUrl);
        expect(url.host, 'www.nga.gov');
        expect(url.path, '/artworks');
        expect(url.queryParameters['searchterm'], work.title);
      }
      expect(work.rightsLicense,'CC0');
      final bytes=await rootBundle.load(work.bootstrapAsset);
      expect(bytes.lengthInBytes,inInclusiveRange(201,32000));
      final blob=bytes.buffer.asUint8List();
      expect(blob.sublist(0,4),[82,73,70,70]);
      expect(blob.sublist(8,12),[87,69,66,80]);
      expect(Artwork.fromJson({...work.toJson(),'rights_license':'CC BY-NC'}).displayable,isFalse);
      expect(Artwork.fromJson({...work.toJson(),
          'remote_preview_url':'https://attacker.example/a.jpg'}).displayable,isFalse);
      expect(Artwork.fromJson({...work.toJson(),
          'source_identity':'ngamodern:wrong'}).displayable,isFalse);
    }
    final catalog=await const MuseumCatalog().bundled();
    expect(catalog.where((a)=>a.museumSource=='ngamodern').length,
        fastTrackNgaModernDisplayCount);
  });
}
