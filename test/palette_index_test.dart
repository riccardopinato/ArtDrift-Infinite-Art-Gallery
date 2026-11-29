import 'dart:convert';
import 'package:flutter/services.dart' show rootBundle;
import 'dart:typed_data';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/services/palette_index.dart';

Artwork art(int id) => Artwork(
  id:id, title:'Test painting', artist:'Test artist', date:'1880',
  imageId:'00000000-0000-0000-0000-000000000000',
  publicDomain:true, bootstrapAsset:'assets/gallery/thumbs/$id.webp',
);

int bin(int red,int green,int blue) =>
    ((red>>3)<<10)|((green>>3)<<5)|(blue>>3);

void main() {
  test('single-color palette selects actual measured matching image', () {
    final red=art(1), blue=art(2);
    final index=PaletteIndex.fromHistogram(123, {
      red.catalogKey:[[bin(255,0,0),1000]],
      blue.catalogKey:[[bin(0,0,255),1000]],
    });
    final result=index.match([red,blue],[0xFF0000],tolerance:.15);
    expect(result.map((m)=>m.artwork.catalogKey),[red.catalogKey]);
  });

  test('balanced requires every swatch; OR accepts either', () {
    final mixed=art(3), red=art(4);
    final index=PaletteIndex.fromHistogram(123,{
      mixed.catalogKey:[[bin(255,0,0),500],[bin(0,0,255),500]],
      red.catalogKey:[[bin(255,0,0),1000]],
    });
    expect(index.match([mixed,red],[0xFF0000,0x0000FF],
      mode:PaletteMatchMode.balanced,tolerance:.15)
      .map((m)=>m.artwork.catalogKey),[mixed.catalogKey]);
    expect(index.match([mixed,red],[0xFF0000,0x0000FF],
      mode:PaletteMatchMode.any,tolerance:.15).length,2);
  });

  test('dominant mode excludes insignificant color fractions', () {
    final a=art(5),b=art(6);
    final index=PaletteIndex.fromHistogram(123,{
      a.catalogKey:[[bin(255,0,0),10],[bin(0,0,255),990]],
      b.catalogKey:[[bin(255,0,0),900],[bin(0,0,255),100]],
    });
    expect(index.match([a,b],[0xFF0000],
      mode:PaletteMatchMode.dominant,tolerance:.15)
      .map((m)=>m.artwork.catalogKey),[b.catalogKey]);
  });

  test('deterministic tie-breaker, missing histogram and invalid palette', () {
    final a=art(8),b=art(7),missing=art(9);
    final histogram=[[bin(255,0,0),1000]];
    final index=PaletteIndex.fromHistogram(123,{
      a.catalogKey:histogram,b.catalogKey:histogram,
    });
    expect(index.match([a,missing,b],[0xFF0000],tolerance:.15)
      .map((m)=>m.artwork.catalogKey),isNot(contains(missing.catalogKey)));
    expect(index.match([a,missing,b],[]),isEmpty);
    expect(index.match([a,missing,b],List<int>.filled(7,0xFF0000)),isEmpty);
    expect(index.match([a,missing,b],[0xFF0000],tolerance:.15)
      .map((m)=>m.artwork.catalogKey),[b.catalogKey,a.catalogKey]);
  });
  test('dominant share is measured against all sampled pixels', () {
    final artWithTinyRedPatch=art(10);
    final index=PaletteIndex.fromHistogram(321,{
      artWithTinyRedPatch.catalogKey:[
        [32768,1000],
        [bin(255,0,0),35],
        [bin(0,0,255),300],
      ],
    });
    expect(index.match([artWithTinyRedPatch],[0xFF0000],
      mode:PaletteMatchMode.dominant,tolerance:.15),isEmpty);
    expect(index.match([artWithTinyRedPatch],[0xFF0000],
      mode:PaletteMatchMode.any,tolerance:.15),isEmpty);
  });

  test('textured red gradient retains whole image color coverage', () {
    final work = art(11);
    final rgba = Uint8List(32 * 32 * 4);
    for (var pixel = 0; pixel < 1024; pixel++) {
      final i = pixel * 4;
      rgba[i] = 255;
      rgba[i + 1] = pixel % 64;
      rgba[i + 2] = 0;
      rgba[i + 3] = 255;
    }
    final histogram = PaletteIndex.histogramFromRgba(rgba);
    expect(histogram.length, lessThanOrEqualTo(65));
    expect(histogram.first, [32768, 1024]);
    final index = PaletteIndex.fromHistogram(321, {
      work.catalogKey: histogram,
    });
    expect(index.match([work], [0xFF0000],
        mode: PaletteMatchMode.any), hasLength(1));
    expect(index.match([work], [0xFF0000],
        mode: PaletteMatchMode.dominant), hasLength(1));
  });


  test('pure black remains selectable at minimum tolerance', () {
    final blackPainting = art(27);
    final rgba = Uint8List(32 * 32 * 4);
    for (var i = 0; i < rgba.length; i += 4) {
      rgba[i + 3] = 255;
    }
    final index = PaletteIndex.fromHistogram(27, {
      blackPainting.catalogKey: PaletteIndex.histogramFromRgba(rgba),
    });
    expect(index.match([blackPainting], [0x000000], tolerance: 0),
        hasLength(1));
  });

  test('packaged WebP color index contains 4499 verified source entries',
      () async {
    final raw = await rootBundle.loadString(
        PaletteIndex.bundledColorManifest);
    final data = jsonDecode(raw) as Map<String, dynamic>;
    expect(data['schema_version'], 1);
    expect(data['source_count'], 4499);
    final entries = data['entries'] as Map<String, dynamic>;
    expect(entries.length, 4499);
    final sorted = entries.keys.toList()..sort();
    expect(data['catalog_fingerprint_fnv1a32'],
        PaletteIndex.identityOf(sorted.map((key) => Artwork(
          id: int.parse(key.split(':').last),
          museumSource: key.split(':').first,
          title: '', artist: '', date: '', imageId: '',
          publicDomain: true,
        )).toList()));
  });

  test('source-bound index opens instantly for an eligible catalog subset',
      () {
    final red = art(31);
    final blue = art(32);
    final redId = bin(201, 90, 84);
    final blueId = bin(0, 0, 255);
    String encoded(int id) => base64Encode(<int>[
      id & 255, id >> 8, 0, 4,
    ]);
    final keys = [red.catalogKey, blue.catalogKey]..sort();
    final manifest = jsonEncode({
      'schema_version': 1,
      'source_count': 2,
      'catalog_fingerprint_fnv1a32': PaletteIndex.identityOf([red,blue]),
      'entries': {
        red.catalogKey: encoded(redId),
        blue.catalogKey: encoded(blueId),
      },
    });
    final index = PaletteIndex.fromPackagedManifest([red], manifest);
    expect(index.match([red], [0xC95A54]), hasLength(1));
    expect(index.match([red], [0x0000FF]), isEmpty);
    expect(keys, hasLength(2));
    final bad = jsonEncode({
      'schema_version': 1,
      'source_count': 2,
      'catalog_fingerprint_fnv1a32': 0,
      'entries': {
        red.catalogKey: encoded(redId),
        blue.catalogKey: encoded(blueId),
      },
    });
    expect(() => PaletteIndex.fromPackagedManifest([red], bad),
        throwsFormatException);
  });

}
