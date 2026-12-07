import 'dart:convert';

import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/services/art_approved_visual_neighbors.dart';
import 'package:artdrift/services/art_visual_similarity_index.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  Artwork art(int id) => Artwork(
    id: id,
    title: 'Painting $id',
    artist: 'Artist',
    date: '1900',
    imageId: 'abcdefab-cdef-abcd-1234-abcd1234abcd',
    publicDomain: true,
    artworkType: 'painting',
    bootstrapAsset: 'assets/gallery/thumbs/$id.webp',
  );

  Map<String, dynamic> valid() => {
    'schema_version': 1,
    'type': 'human_reviewed_compact_tai036_neighbors',
    'model_id': ArtVisualSimilarityIndex.modelId,
    'model_sha256': ArtVisualSimilarityIndex.modelSha256,
    'scale': 10000,
    'reviewed_pair_count': 216,
    'approved_pair_count': 2,
    'neighbors': {
      'aic:1': [
        ['aic:2', 4703],
        ['aic:3', 2581],
      ],
    },
    'evidence_sha256': {
      'screen': 'a' * 64,
      'review': 'b' * 64,
      'model_clearance': 'c' * 64,
      'artwork_clearance': 'd' * 64,
    },
  };

  test('compact typed index preserves exact approved order', () {
    final index = ArtApprovedVisualNeighborIndex.fromJson(jsonEncode(valid()));
    expect(index.sourceCount, 1);
    expect(ArtApprovedVisualNeighborIndex.releaseEnabled, false);
    final works = [art(1), art(2), art(3)];
    expect(index.find(works.first, works, imageAvailable: (_) => true),
        isEmpty, reason: 'Release authorization is off by default');
  });

  test('rejects spoofed model hash, missing review fingerprints and count',
      () {
    final wrongHash = valid()..['model_sha256'] = 'fake';
    expect(() => ArtApprovedVisualNeighborIndex.fromJson(jsonEncode(wrongHash)),
        throwsFormatException);
    final missing = valid()..remove('evidence_sha256');
    expect(() => ArtApprovedVisualNeighborIndex.fromJson(jsonEncode(missing)),
        throwsFormatException);
    final count = valid()..['approved_pair_count'] = 3;
    expect(() => ArtApprovedVisualNeighborIndex.fromJson(jsonEncode(count)),
        throwsFormatException);
  });

  test('rejects duplicate or self links and oversized cosine', () {
    final repeated = valid()
      ..['neighbors'] = {
        'aic:1': [
          ['aic:2', 10000],
          ['aic:2', 9999],
        ],
      };
    expect(() => ArtApprovedVisualNeighborIndex.fromJson(jsonEncode(repeated)),
        throwsFormatException);
    final self = valid()
      ..['neighbors'] = {
        'aic:1': [
          ['aic:1', 10000],
          ['aic:3', 2000],
        ],
      };
    expect(() => ArtApprovedVisualNeighborIndex.fromJson(jsonEncode(self)),
        throwsFormatException);
    final excess = valid()
      ..['neighbors'] = {
        'aic:1': [
          ['aic:2', 10001],
          ['aic:3', 2000],
        ],
      };
    expect(() => ArtApprovedVisualNeighborIndex.fromJson(jsonEncode(excess)),
        throwsFormatException);
  });
}
