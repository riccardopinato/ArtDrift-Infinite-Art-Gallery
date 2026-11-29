import 'dart:convert';
import 'dart:math' as math;
import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:http/http.dart' as http;

import '../models/artwork.dart';
import 'art_offline_thumbnail_index.dart';
import 'art_joyful_palette.dart';

enum PaletteMatchMode { any, balanced, dominant }

@immutable
class PaletteMatch {
  const PaletteMatch(this.artwork, this.score);
  final Artwork artwork;
  final double score;
}

/// An RGB histogram of real bundled WebP pixels, not inferred from metadata.
/// Each bin uses five bits per channel; processing decodes only one 32px image
/// at a time and stores a resumable index locally, never uploads artwork.
class PaletteIndex {
  PaletteIndex._(this.identity, this._bins);
  final int identity;
  final Map<String, List<List<int>>> _bins;

  static const _cacheKey = 'artdrift.palette.pixel-index.v1';
  static const _schema = 3;
  static const _pixelCountMarker = 32768;
  static const bundledColorManifest =
      'assets/museums/palette_histograms_v1.json';

  static List<Artwork> indexedCandidates(List<Artwork> catalog) =>
      catalog.where((a) => a.displayable &&
          (a.hasBundledPreview ||
              ArtOfflineThumbnailIndex.instance.has(a)))
          .toList(growable: false);

  static int identityOf(List<Artwork> candidates) {
    final ids = candidates.map((a) => a.catalogKey).toList()..sort();
    return ArtJoyfulPalette.fingerprint(ids);
  }

  /// Rejects stale or forged color records. Pixel color bins must be keyed
  /// to precisely the same catalog identity as the preview files used by
  /// this build. Valid manifests open instantly without downloading or
  /// decoding thousands of individual WebP files on every new device.
  @visibleForTesting
  static PaletteIndex fromPackagedManifest(
      List<Artwork> candidates, String raw) {
    final record = jsonDecode(raw);
    if (record is! Map ||
        record['schema_version'] != 1 ||
        record['source_count'] is! int ||
        record['entries'] is! Map) {
      throw const FormatException('Stale bundled palette color index');
    }
    final entries = record['entries'] as Map;
    // The verified WebP pack may include paintings withheld by license
    // policy or catalog filters. A valid subset is safe, provided EVERY
    // displayed artwork is keyed to a source pixel record. Check the full
    // pack fingerprint independently so a stale/modified pack fails closed.
    if (entries.length != record['source_count'] ||
        entries.keys.any((key) => key is! String) ||
        ArtJoyfulPalette.fingerprint(
          entries.keys.cast<String>().toList()..sort()) !=
            record['catalog_fingerprint_fnv1a32']) {
      throw const FormatException('Incorrect source-pixel manifest identity');
    }
    final bins = <String, List<List<int>>>{};
    for (final art in candidates) {
      final encoded = entries[art.catalogKey];
      if (encoded is! String || encoded.isEmpty) {
        throw const FormatException('Missing source-bound palette pixels');
      }
      final bytes = base64Decode(encoded);
      if (bytes.isEmpty || bytes.length % 4 != 0 || bytes.length > 256) {
        throw const FormatException('Invalid palette histogram encoding');
      }
      var total = 0;
      final seen = <int>{};
      final colors = <List<int>>[];
      for (var i = 0; i < bytes.length; i += 4) {
        final id = bytes[i] | bytes[i + 1] << 8;
        final count = bytes[i + 2] | bytes[i + 3] << 8;
        if (id >= _pixelCountMarker || !seen.add(id) ||
            count == 0 || count > 1024) {
          throw const FormatException('Invalid measured color histogram');
        }
        total += count;
        colors.add(<int>[id, count]);
      }
      if (total < 1 || total > 1024) {
        throw const FormatException('Invalid pixel sample count');
      }
      bins[art.catalogKey] = <List<int>>[
        <int>[_pixelCountMarker, total],
        ...colors,
      ];
    }
    return PaletteIndex._(identityOf(candidates), Map.unmodifiable(bins));
  }

  static Future<PaletteIndex> build(List<Artwork> source, {
    void Function(int done, int total)? onProgress,
  }) async {
    final candidates = indexedCandidates(source);
    final identity = identityOf(candidates);
    try {
      final raw = await rootBundle.loadString(bundledColorManifest);
      final packaged = fromPackagedManifest(candidates, raw);
      onProgress?.call(candidates.length, candidates.length);
      return packaged;
    } catch (error) {
      // Only a missing/mismatched pack falls back to the original resumable
      // local sampling. Never pair a color bin with the wrong artwork.
      if (kDebugMode) debugPrint('Palette manifest fallback: $error');
    }
    final prefs = await SharedPreferences.getInstance();
    final bins = <String, List<List<int>>>{};
    try {
      final stored = jsonDecode(prefs.getString(_cacheKey) ?? '');
      if (stored is Map && stored['schema'] == _schema &&
          stored['identity'] == identity &&
          stored['count'] == candidates.length &&
          stored['entries'] is Map) {
        final records = stored['entries'] as Map;
        for (final art in candidates) {
          final packed = records[art.catalogKey];
          if (packed is List && packed.every((x) =>
              x is List && x.length == 2 &&
              x[0] is int && x[1] is int &&
              x[0] >= 0 && x[0] <= _pixelCountMarker && x[1] >= 0)) {
            bins[art.catalogKey] = packed.map((x) =>
                <int>[x[0] as int, x[1] as int]).toList(growable: false);
          }
        }
      }
    } catch (_) {
      // Invalid or stale caches must never yield a misidentified painting.
    }
    var processed = bins.length;
    var consecutiveFailures = 0;
    onProgress?.call(processed, candidates.length);
    for (final art in candidates) {
      if (bins.containsKey(art.catalogKey)) continue;
      try {
        final bytes = await _imageBytes(art);
        bins[art.catalogKey] = await _sample(bytes);
        consecutiveFailures = 0;
      } catch (_) {
        // Do not permanently cache missing thumbnails: a later online
        // visit may recover an existing, licensed same-origin preview.
        consecutiveFailures++;
        if (kIsWeb && consecutiveFailures >= 12) break;
      }
      processed++;
      if (processed % 50 == 0) {
        await _save(prefs, identity, candidates.length, bins);
      }
      onProgress?.call(processed, candidates.length);
    }
    await _save(prefs, identity, candidates.length, bins);
    if (bins.isEmpty && candidates.isNotEmpty) {
      throw const FormatException('No local image previews could be indexed');
    }
    return PaletteIndex._(identity, Map.unmodifiable(bins));
  }

  static Future<void> _save(SharedPreferences prefs, int identity,
      int count, Map<String, List<List<int>>> entries) async {
    await prefs.setString(_cacheKey, jsonEncode({
      'schema': _schema, 'identity': identity,
      'count': count, 'entries': entries,
    }));
  }

  static Future<Uint8List> _imageBytes(Artwork art) async {
    if (kIsWeb && !art.hasBundledPreview) {
      final url = ArtOfflineThumbnailIndex.instance.urlFor(art);
      if (url == null) throw const FormatException('No thumbnail');
      final response = await http.get(Uri.parse(url)).timeout(
        const Duration(seconds: 8));
      if (response.statusCode != 200) throw const FormatException('Missing thumbnail');
      return response.bodyBytes;
    }
    final path = art.hasBundledPreview ? art.bootstrapAsset :
        ArtOfflineThumbnailIndex.instance.assetFor(art);
    if (path == null) throw const FormatException('No bundled thumbnail');
    final bytes = await rootBundle.load(path);
    return bytes.buffer.asUint8List(bytes.offsetInBytes, bytes.lengthInBytes);
  }

  static Future<List<List<int>>> _sample(Uint8List bytes) async {
    final codec = await ui.instantiateImageCodec(
      bytes,
      targetWidth: 32, targetHeight: 32,
    );
    try {
      final frame = await codec.getNextFrame();
      try {
        final data = await frame.image.toByteData(format: ui.ImageByteFormat.rawRgba);
        if (data == null) throw const FormatException('No image pixels');
        final values = data.buffer.asUint8List(
            data.offsetInBytes, data.lengthInBytes);
        return histogramFromRgba(values);
      } finally {
        frame.image.dispose();
      }
    } finally {
      codec.dispose();
    }
  }

  /// Aggregate every opaque pixel into at most 64 RGB color families.
  /// Storing the measured centroid of each family preserves gradient
  /// coverage without an unbounded 5-bit-per-channel histogram or top-N
  /// truncation, which wrongly discards textured artwork colors.
  @visibleForTesting
  static List<List<int>> histogramFromRgba(Uint8List values) {
    final buckets = <int, List<int>>{};
    var total = 0;
    for (var i = 0; i + 3 < values.length; i += 4) {
      if (values[i + 3] < 128) continue;
      final r = values[i], g = values[i + 1], b = values[i + 2];
      final key = ((r >> 6) << 4) | ((g >> 6) << 2) | (b >> 6);
      final bucket = buckets.putIfAbsent(key, () => <int>[0, 0, 0, 0]);
      bucket[0] += r;
      bucket[1] += g;
      bucket[2] += b;
      bucket[3]++;
      total++;
    }
    final result = <List<int>>[[_pixelCountMarker, total]];
    for (final entry in (buckets.entries.toList()
        ..sort((a, b) => a.key.compareTo(b.key)))) {
      final acc = entry.value;
      final count = acc[3];
      final r = (acc[0] ~/ count) >> 3;
      final g = (acc[1] ~/ count) >> 3;
      final b = (acc[2] ~/ count) >> 3;
      final packed = (r << 10) | (g << 5) | b;
      result.add([packed, count]);
    }
    return result;
  }

  @visibleForTesting
  static PaletteIndex fromHistogram(int identity,
      Map<String, List<List<int>>> entries) =>
      PaletteIndex._(identity, entries);

  /// Returns a stable, deterministic playlist. A matching color needs a
  /// measured share of the actual image; balanced requires every swatch.
  List<PaletteMatch> match(List<Artwork> source, List<int> colors,
      {PaletteMatchMode mode = PaletteMatchMode.any,
       double tolerance = .5}) {
    if (colors.isEmpty || colors.length > 6) return const [];
    final radius = .045 + tolerance.clamp(0, 1) * .27;
    // Targets use the same five-bit bin center as source pixel histograms.
    // Without this, pure black at minimum tolerance is incorrectly rejected.
    final targets = colors.map((c) => _oklab(
      _binCenter((c >> 16) & 255),
      _binCenter((c >> 8) & 255),
      _binCenter(c & 255))).toList();
    final results = <PaletteMatch>[];
    for (final art in source) {
      final histogram = _bins[art.catalogKey];
      if (histogram == null || histogram.isEmpty) continue;
      // A sentinel stores the number of ALL sampled opaque pixels. Without
      // it, a top-20-only denominator would exaggerate minority colors.
      final total = histogram.first[0] == _pixelCountMarker
          ? histogram.first[1]
          : histogram.fold<int>(0, (v, e) => v + e[1]);
      if (total == 0) continue;
      final shares = List<double>.filled(targets.length, 0);
      for (final bin in histogram) {
        final id = bin[0];
        if (id == _pixelCountMarker) continue;
        final sample = _oklab(
          (((id >> 10) & 31) << 3) + 4,
          (((id >> 5) & 31) << 3) + 4,
          ((id & 31) << 3) + 4);
        for (var i = 0; i < targets.length; i++) {
          final d = _distance(sample, targets[i]);
          if (d < radius) {
            shares[i] += bin[1] / total * (1 - d / radius * .4);
          }
        }
      }
      final maxShare = shares.reduce(math.max);
      final minShare = shares.reduce(math.min);
      double score;
      switch (mode) {
        case PaletteMatchMode.any:
          if (maxShare < .045) continue;
          score = maxShare;
        case PaletteMatchMode.balanced:
          if (minShare < .025) continue;
          score = shares.reduce((a, b) => a + b) / shares.length +
              minShare * .8;
        case PaletteMatchMode.dominant:
          if (maxShare < .20) continue;
          score = maxShare;
      }
      results.add(PaletteMatch(art, score));
    }
    results.sort((a, b) {
      final c = b.score.compareTo(a.score);
      return c != 0 ? c : a.artwork.catalogKey.compareTo(b.artwork.catalogKey);
    });
    return List.unmodifiable(results);
  }

  static int _binCenter(int channel) => ((channel >> 3) << 3) + 4;

  static double _distance(List<double> a, List<double> b) {
    final dl = a[0] - b[0], da = a[1] - b[1], db = a[2] - b[2];
    return math.sqrt(dl * dl + da * da + db * db);
  }

  // OKLab: perceptual color distance with sRGB linearization.
  static List<double> _oklab(int r, int g, int b) {
    double linear(int c) {
      final v = c / 255.0;
      return v <= .04045 ? v / 12.92 : math.pow((v + .055) / 1.055, 2.4).toDouble();
    }
    final red = linear(r), green = linear(g), blue = linear(b);
    final l = math.pow(.4122214708 * red + .5363325363 * green +
        .0514459929 * blue, 1 / 3).toDouble();
    final m = math.pow(.2119034982 * red + .6806995451 * green +
        .1073969566 * blue, 1 / 3).toDouble();
    final s = math.pow(.0883024619 * red + .2817188376 * green +
        .6299787005 * blue, 1 / 3).toDouble();
    return [
      .2104542553 * l + .7936177850 * m - .0040720468 * s,
      1.9779984951 * l - 2.4285922050 * m + .4505937099 * s,
      .0259040371 * l + .7827717662 * m - .8086757660 * s,
    ];
  }
}
