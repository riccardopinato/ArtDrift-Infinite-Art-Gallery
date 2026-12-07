import 'dart:convert';
import 'dart:math' as math;

import '../models/artwork.dart';

/// Offline ART_ONLY ranking of embeddings produced by the pinned TAI-036
/// MediaPipe Image Embedder. This class does NOT run model inference.
class ArtVisualSimilarityIndex {
  ArtVisualSimilarityIndex._(this._vectors);

  static const modelId = 'TAI-036';
  static const modelSha256 =
      'bbbb4c51a55a53905af1daec995ca1aae355046f8839bb8c9f5ce9271394bc40';
  static const dimensions = 1024;
  static const maxEntries = 10000;

  final Map<String, List<double>> _vectors;
  int get length => _vectors.length;

  /// Import an explicitly generated, versioned index. Never trust a model ID
  /// alone: model hash and all coordinates are validated before use.
  factory ArtVisualSimilarityIndex.fromJson(String source) {
    final decoded = jsonDecode(source);
    if (decoded is! Map ||
        decoded['schema_version'] != 1 ||
        decoded['model_id'] != modelId ||
        decoded['model_sha256'] != modelSha256 ||
        decoded['dimensions'] != dimensions ||
        decoded['vectors'] is! Map) {
      throw const FormatException('Unsupported TAI-036 index');
    }
    final raw = decoded['vectors'] as Map;
    if (raw.isEmpty || raw.length > maxEntries) {
      throw const FormatException('TAI-036 index count out of range');
    }
    final vectors = <String, List<double>>{};
    final keyPattern = RegExp(r'^[a-z][a-z0-9_]*:[0-9]+$');
    for (final entry in raw.entries) {
      final key = entry.key;
      final values = entry.value;
      if (key is! String || !keyPattern.hasMatch(key) ||
          values is! List || values.length != dimensions) {
        throw const FormatException('Invalid TAI-036 vector entry');
      }
      final vector = <double>[];
      var normSquared = 0.0;
      for (final value in values) {
        if (value is! num || !value.toDouble().isFinite) {
          throw const FormatException('Non-finite TAI-036 coordinate');
        }
        final number = value.toDouble();
        vector.add(number);
        normSquared += number * number;
      }
      if (!normSquared.isFinite || normSquared <= 0) {
        throw const FormatException('Invalid TAI-036 vector norm');
      }
      final inverseNorm = 1 / math.sqrt(normSquared);
      vectors[key] = List.unmodifiable(
        vector.map((value) => value * inverseNorm),
      );
    }
    return ArtVisualSimilarityIndex._(Map.unmodifiable(vectors));
  }

  /// Rankings are suggestions, never art-history claims or rights approval.
  /// Only records already displayable in Art Drift can appear in the results.
  List<ArtVisualSimilarityMatch> findSimilar(
    Artwork source,
    Iterable<Artwork> catalog, {
    int limit = 12,
    bool Function(Artwork)? imageAvailable,
  }) {
    if (limit <= 0 || limit > 100) {
      throw RangeError.range(limit, 1, 100, 'limit');
    }
    final probe = _vectors[source.catalogKey];
    if (probe == null || !source.displayable) return const [];
    final matches = <ArtVisualSimilarityMatch>[];
    final seen = <String>{};
    for (final art in catalog) {
      final key = art.catalogKey;
      if (key == source.catalogKey || !seen.add(key) ||
          !art.displayable || imageAvailable?.call(art) == false) {
        continue;
      }
      final vector = _vectors[key];
      if (vector == null) continue;
      var score = 0.0;
      for (var i = 0; i < dimensions; i++) {
        score += probe[i] * vector[i];
      }
      if (!score.isFinite) continue;
      matches.add(ArtVisualSimilarityMatch(art, score.clamp(-1.0, 1.0).toDouble()));
    }
    matches.sort((a, b) {
      final compare = b.similarity.compareTo(a.similarity);
      return compare != 0 ? compare :
          a.artwork.catalogKey.compareTo(b.artwork.catalogKey);
    });
    return List.unmodifiable(matches.take(limit));
  }
}

class ArtVisualSimilarityMatch {
  const ArtVisualSimilarityMatch(this.artwork, this.similarity);
  final Artwork artwork;
  final double similarity;
}
