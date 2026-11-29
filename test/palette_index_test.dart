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

}
