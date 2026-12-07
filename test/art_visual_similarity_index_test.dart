import 'dart:convert';

import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/services/art_visual_similarity_index.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  Artwork art(int id) => Artwork(
    id: id,
    title: 'Artwork $id',
    artist: 'Artist',
    date: '1900',
    imageId: 'abcdefab-cdef-abcd-1234-abcd1234abcd',
    publicDomain: true,
    artworkType: 'painting',
    bootstrapAsset: 'assets/gallery/thumbs/$id.webp',
  );

  List<double> vector(double x, double y) => <double>[
    x, y, ...List<double>.filled(1022, 0),
  ];

  String manifest(Map<String, Object> values, {String? hash}) => jsonEncode({
    'schema_version': 1,
    'model_id': 'TAI-036',
    'model_sha256': hash ?? ArtVisualSimilarityIndex.modelSha256,
    'dimensions': 1024,
    'vectors': values,
  });

  test('ranks actual indexed artwork identities without changing catalog', () {
    final catalog = [art(1), art(2), art(3), art(4)];
    final raw = manifest({
      'aic:1': vector(1, 0),
      'aic:2': vector(0.9, 0.1),
      'aic:3': vector(0, 1),
      'aic:4': vector(-1, 0),
    });
    final index = ArtVisualSimilarityIndex.fromJson(raw);
    final originalOrder = catalog.map((a) => a.id).toList();
    final results = index.findSimilar(catalog.first, catalog, imageAvailable: (_) => true);
    expect(results.map((m) => m.artwork.id).toList(), [2, 3, 4]);
    expect(results.first.similarity, greaterThan(results[1].similarity));
    expect(catalog.map((a) => a.id).toList(), originalOrder);
    expect(index.length, 4);
  });

  test('missing image or embedding is excluded; limit is enforced', () {
    final catalog = [art(1), art(2), art(3)];
    final index = ArtVisualSimilarityIndex.fromJson(manifest({
      'aic:1': vector(1, 0),
      'aic:2': vector(1, 0),
      'aic:3': vector(0, 1),
    }));
    expect(index.findSimilar(catalog.first, catalog, limit: 1,
        imageAvailable: (a) => a.id != 2).single.artwork.id, 3);
    expect(index.findSimilar(art(99), catalog, imageAvailable: (_) => true), isEmpty);
    expect(() => index.findSimilar(catalog.first, catalog, limit: 101, imageAvailable: (_) => true),
        throwsRangeError);
  });

  test('rejects spoofed model hash, malformed shapes and invalid norms', () {
    expect(() => ArtVisualSimilarityIndex.fromJson(manifest({
      'aic:1': vector(1, 0),
    }, hash: 'unverified')), throwsFormatException);
    expect(() => ArtVisualSimilarityIndex.fromJson(manifest({
      'aic:1': [1, 0],
    })), throwsFormatException);
    expect(() => ArtVisualSimilarityIndex.fromJson(manifest({
      'aic:1': List<double>.filled(1024, 0),
    })), throwsFormatException);
    final bad = vector(1, 0)..[2] = double.infinity;
    // jsonEncode rejects non-finite numbers before the index is read.
    expect(() => manifest({'aic:1': bad}), throwsA(isA<JsonUnsupportedObjectError>()));
    expect(() => ArtVisualSimilarityIndex.fromJson(manifest({})),
        throwsFormatException);
  });

  test('a tied cosine ranks by stable source identity', () {
    final catalog = [art(3), art(2), art(1)];
    final index = ArtVisualSimilarityIndex.fromJson(manifest({
      'aic:1': vector(1, 0),
      'aic:2': vector(1, 0),
      'aic:3': vector(1, 0),
    }));
    expect(index.findSimilar(art(1), catalog, imageAvailable: (_) => true)
        .map((e) => e.artwork.catalogKey).toList(), ['aic:2', 'aic:3']);
  });
}
