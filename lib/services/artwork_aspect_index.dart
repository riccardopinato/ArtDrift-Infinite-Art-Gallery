import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

import '../models/artwork.dart';

/// Real pixel aspect ratio of each packaged, source-verified WebP preview.
/// This prevents museum metadata or generic slot shapes from stretching,
/// clipping or letterboxing full artworks. No network request is performed.
class ArtworkAspectIndex {
  ArtworkAspectIndex._();
  static final instance = ArtworkAspectIndex._();
  static const asset = 'assets/museums/artwork_aspects_v1.json';

  Map<String, double> _ratios = const {};
  Future<void>? _loading;

  @visibleForTesting
  int get sourceCount => _ratios.length;

  @visibleForTesting
  static Map<String, double> decode(String source) {
    final data = jsonDecode(source);
    if (data is! Map || data['schema_version'] != 1 ||
        data['sources'] is! Map || data['source_count'] is! int) {
      throw const FormatException('Invalid source image aspect manifest');
    }
    final result = <String, double>{};
    final pattern = RegExp(r'^[a-z]+:[0-9]+$');
    for (final entry in (data['sources'] as Map).entries) {
      final dim = entry.value;
      if (entry.key is! String || !pattern.hasMatch(entry.key as String) ||
          dim is! List || dim.length != 2 ||
          dim[0] is! int || dim[1] is! int ||
          dim[0] <= 0 || dim[1] <= 0 ||
          dim[0] > 32768 || dim[1] > 32768) {
        throw const FormatException('Invalid verified WebP dimensions');
      }
      result[entry.key as String] = (dim[0] as int) / (dim[1] as int);
    }
    if (result.length != data['source_count']) {
      throw const FormatException('Source WebP aspect count mismatch');
    }
    return Map.unmodifiable(result);
  }

  Future<void> initialize() => _loading ??= _load();

  Future<void> _load() async {
    try {
      _ratios = decode(await rootBundle.loadString(asset));
    } catch (error) {
      if (kDebugMode) {
        debugPrint('Source-image aspect manifest unavailable: $error');
      }
      _ratios = const {};
    }
  }

  double forArtwork(Artwork artwork) =>
      _ratios[artwork.catalogKey] ?? artwork.naturalAspectRatio;

  List<double> forCatalog(List<Artwork> artworks) =>
      List<double>.unmodifiable(artworks.map(forArtwork));
}
