import 'dart:convert';

import '../models/artwork.dart';
import 'art_visual_similarity_index.dart';

/// Compact, human-adjudicated artwork links. Never generated from score alone.
///
/// Release flag remains FALSE in all ordinary builds. No model or image assets
/// are loaded, and import does not confer art/redistribution rights.
class ArtApprovedVisualNeighborIndex {
  ArtApprovedVisualNeighborIndex._(this._neighbors);

  static const bool releaseEnabled = bool.fromEnvironment(
    'ARTDRIFT_ENABLE_TAI036_SIMILAR', defaultValue: false,
  );
  final Map<String, List<ArtApprovedVisualNeighbor>> _neighbors;
  int get sourceCount => _neighbors.length;

  factory ArtApprovedVisualNeighborIndex.fromJson(String text) {
    final raw = jsonDecode(text);
    if (raw is! Map ||
        raw['schema_version'] != 1 ||
        raw['type'] != 'human_reviewed_compact_tai036_neighbors' ||
        raw['model_id'] != ArtVisualSimilarityIndex.modelId ||
        raw['model_sha256'] != ArtVisualSimilarityIndex.modelSha256 ||
        raw['scale'] != 10000 ||
        (raw['reviewed_pair_count'] != 216 &&
            raw['reviewed_pair_count'] != 29) ||
        (raw['reviewed_pair_count'] == 29 &&
            raw['screened_pair_count'] != 216) ||
        raw['approved_pair_count'] is! int ||
        raw['neighbors'] is! Map ||
        raw['evidence_sha256'] is! Map) {
      throw const FormatException('TAI-036 approved index contract mismatch');
    }
    final sha = RegExp(r'^[a-f0-9]{64}$');
    final evidence = raw['evidence_sha256'] as Map;
    const baseNames = ['screen', 'review', 'model_clearance', 'artwork_clearance'];
    const shortlistNames = ['shortlist', 'highres', 'aic'];
    final names = raw['reviewed_pair_count'] == 29
        ? [...baseNames, ...shortlistNames] : baseNames;
    if (evidence.length != names.length ||
        names.any((name) =>
            evidence[name] is! String || !sha.hasMatch(evidence[name]))) {
      throw const FormatException('Missing approval ledger fingerprints');
    }
    final matches = <String, List<ArtApprovedVisualNeighbor>>{};
    final keyPattern = RegExp(r'^[a-z][a-z0-9_]*:[0-9]+$');
    var count = 0;
    for (final entry in (raw['neighbors'] as Map).entries) {
      if (entry.key is! String || !keyPattern.hasMatch(entry.key) ||
          entry.value is! List || (entry.value as List).isEmpty ||
          (entry.value as List).length > 3) {
        throw const FormatException('Invalid reviewed source neighbor list');
      }
      final values = <ArtApprovedVisualNeighbor>[];
      final targets = <String>{};
      for (final item in entry.value as List) {
        if (item is! List || item.length != 2 ||
            item[0] is! String || !keyPattern.hasMatch(item[0]) ||
            item[0] == entry.key || !targets.add(item[0]) ||
            item[1] is! int || item[1] < -10000 || item[1] > 10000) {
          throw const FormatException('Invalid reviewed target neighbor');
        }
        values.add(ArtApprovedVisualNeighbor(
            item[0] as String, (item[1] as int) / 10000.0));
        count++;
      }
      matches[entry.key] = List.unmodifiable(values);
    }
    if (matches.isEmpty || count != raw['approved_pair_count'] ||
        count > 216) {
      throw const FormatException('Approved pair count mismatch');
    }
    return ArtApprovedVisualNeighborIndex._(Map.unmodifiable(matches));
  }

  /// In a normal app build the feature remains fully disabled.
  List<Artwork> find(
    Artwork source,
    Iterable<Artwork> catalog, {
    required bool Function(Artwork) imageAvailable,
  }) {
    if (!releaseEnabled || !source.displayable) return const [];
    final candidates = _neighbors[source.catalogKey];
    if (candidates == null) return const [];
    final byKey = <String, Artwork>{
      for (final art in catalog)
        if (art.displayable && imageAvailable(art)) art.catalogKey: art,
    };
    return List.unmodifiable([
      for (final pair in candidates)
        if (byKey[pair.targetKey] != null &&
            pair.targetKey != source.catalogKey) byKey[pair.targetKey]!,
    ]);
  }
}

class ArtApprovedVisualNeighbor {
  const ArtApprovedVisualNeighbor(this.targetKey, this.cosine);
  final String targetKey;
  final double cosine;
}
