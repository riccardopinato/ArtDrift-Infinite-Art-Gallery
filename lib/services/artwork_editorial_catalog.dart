import 'dart:convert';

import 'package:flutter/services.dart';

import '../models/artwork.dart';

/// Explicitly curated editorial text. Empty or malformed assets fail closed.
///
/// Neither Qwen generation, CI lint nor offline semantic preflight can set
/// this app-visible gate. Only a separate, recorded editorial approval can.
class ArtworkEditorialEntry {
  const ArtworkEditorialEntry({
    required this.sourceKey,
    required this.sourceFacts,
    required this.locales,
  });
  final String sourceKey;
  final Map<String, String> sourceFacts;
  final Map<String, Map<String, String>> locales;

  /// Fall back to the original caption when the museum catalog changes.
  bool matchesArtwork(Artwork artwork) =>
      sourceFacts['title'] == artwork.title &&
      sourceFacts['artist'] == artwork.artist &&
      sourceFacts['date'] == artwork.date &&
      sourceFacts['medium'] == artwork.medium &&
      sourceFacts['museum'] == artwork.displayedMuseum;

  Map<String, String>? textFor(String locale) => locales[locale];
}

abstract final class ArtEditorialCatalog {
  static const assetPath = 'assets/gallery/editorial_approved.json';
  static const waltersAssetPath = 'assets/gallery/editorial_walters_6lang.json';
  static const yaleAssetPath = 'assets/gallery/editorial_yale_6lang.json';
  static const ngaAssetPath = 'assets/gallery/editorial_nga_modern_6lang.json';
  static const locales = <String>{'it', 'en', 'fr', 'es', 'de', 'pt'};
  static final _sourceKey = RegExp(
    r'^(aic|cleveland|met|nga|ngamodern|rijks|smithsonian|walters|yale):[0-9]+);
  static final _fingerprint = RegExp(r'^[0-9a-f]{64}$');

  static Future<Map<String, ArtworkEditorialEntry>> load({
    AssetBundle? bundle,
  }) async {
    final source = bundle ?? rootBundle;
    final result = <String, ArtworkEditorialEntry>{};
    // An optional pack fails closed without deleting other reviewed captions.
    // The second pack cannot overwrite an identical already-approved key.
    for (final path in <String>[assetPath, waltersAssetPath, yaleAssetPath, ngaAssetPath]) {
      try {
        final approved = parse(await source.loadString(path));
        if (approved.keys.any(result.containsKey)) continue;
        result.addAll(approved);
      } catch (_) {
        // Stale or missing optional assets never crash the original gallery.
      }
    }
    return Map.unmodifiable(result);
  }

  /// Fail-closed validation; no claim to authenticate a reviewer or a museum.
  /// The publishing tool enforces original-source provenance and review logs.
  static Map<String, ArtworkEditorialEntry> parse(String content) {
    try {
      final decoded = jsonDecode(content);
      if (decoded is! Map<String, dynamic> ||
          decoded['schemaVersion'] != 1 ||
          !const {'CURATED_MANUAL', 'CURATED_AI'}
              .contains(decoded['reviewMode']) ||
          decoded['records'] is! List) return const {};
      final mode = decoded['reviewMode'] as String;
      final result = <String, ArtworkEditorialEntry>{};
      for (final raw in decoded['records'] as List) {
        if (raw is! Map<String, dynamic> ||
            raw['status'] != 'APPROVED' ||
            raw['sourceFactChecked'] != true ||
            raw['translationReviewed'] != true ||
            raw['editorialReviewApproved'] != true ||
            raw['sourceKey'] is! String ||
            raw['sourceFingerprint'] is! String ||
            !_fingerprint.hasMatch(raw['sourceFingerprint'] as String) ||
            raw['reviewedBy'] is! String ||
            (raw['reviewedBy'] as String).trim().isEmpty ||
            raw['reviewEvidence'] is! String ||
            (raw['reviewEvidence'] as String).trim().isEmpty ||
            raw['sourceFacts'] is! Map<String, dynamic> ||
            raw['locales'] is! Map<String, dynamic>) return const {};
        if (mode == 'CURATED_AI' &&
            (raw['reviewMethod'] != 'AI_SOURCE_BOUND' ||
             !(raw['reviewedBy'] as String).contains('App Factory AI') ||
             !(raw['reviewEvidence'] as String).startsWith('docs/'))) {
          return const {};
        }
        final sourceMap = raw['sourceFacts'] as Map<String, dynamic>;
        if (sourceMap.keys.toSet().difference(
                const {'title', 'artist', 'date', 'medium', 'museum'}).isNotEmpty ||
            sourceMap.length != 5 ||
            sourceMap.values.any((v) => v is! String) ||
            (sourceMap['title'] as String).trim().isEmpty ||
            (sourceMap['artist'] as String).trim().isEmpty ||
            (sourceMap['date'] as String).trim().isEmpty ||
            (sourceMap['museum'] as String).trim().isEmpty) return const {};
        final key = raw['sourceKey'] as String;
        if (!_sourceKey.hasMatch(key) || result.containsKey(key)) {
          return const {};
        }
        final translations = raw['locales'] as Map<String, dynamic>;
        if (translations.keys.toSet().difference(locales).isNotEmpty ||
            translations.keys.length != locales.length) return const {};
        final texts = <String, Map<String, String>>{};
        for (final locale in locales) {
          final entry = translations[locale];
          if (entry is! Map<String, dynamic> ||
              entry.keys.toSet().difference(const {'short', 'detail'}).isNotEmpty ||
              entry.length != 2) return const {};
          final short = entry['short'];
          final detail = entry['detail'];
          if (short is! String || detail is! String ||
              short.trim().length < 15 || detail.trim().length < 15 ||
              short.length > 700 || detail.length > 700 ||
              short.contains('<') || detail.contains('<') ||
              short.contains('http://') || detail.contains('http://') ||
              short.contains('https://') || detail.contains('https://')) {
            return const {};
          }
          texts[locale] = Map.unmodifiable({
            'short': short.trim(), 'detail': detail.trim(),
          });
        }
        result[key] = ArtworkEditorialEntry(
          sourceKey: key,
          sourceFacts: Map.unmodifiable(sourceMap.map(
              (k, v) => MapEntry(k, v as String))),
          locales: Map.unmodifiable(texts));
      }
      return Map.unmodifiable(result);
    } catch (_) {
      return const {};
    }
  }
}
);
  static final _fingerprint = RegExp(r'^[0-9a-f]{64}$');

  static Future<Map<String, ArtworkEditorialEntry>> load({
    AssetBundle? bundle,
  }) async {
    final source = bundle ?? rootBundle;
    final result = <String, ArtworkEditorialEntry>{};
    // An optional pack fails closed without deleting other reviewed captions.
    // The second pack cannot overwrite an identical already-approved key.
    for (final path in <String>[assetPath, waltersAssetPath, yaleAssetPath]) {
      try {
        final approved = parse(await source.loadString(path));
        if (approved.keys.any(result.containsKey)) continue;
        result.addAll(approved);
      } catch (_) {
        // Stale or missing optional assets never crash the original gallery.
      }
    }
    return Map.unmodifiable(result);
  }

  /// Fail-closed validation; no claim to authenticate a reviewer or a museum.
  /// The publishing tool enforces original-source provenance and review logs.
  static Map<String, ArtworkEditorialEntry> parse(String content) {
    try {
      final decoded = jsonDecode(content);
      if (decoded is! Map<String, dynamic> ||
          decoded['schemaVersion'] != 1 ||
          !const {'CURATED_MANUAL', 'CURATED_AI'}
              .contains(decoded['reviewMode']) ||
          decoded['records'] is! List) return const {};
      final mode = decoded['reviewMode'] as String;
      final result = <String, ArtworkEditorialEntry>{};
      for (final raw in decoded['records'] as List) {
        if (raw is! Map<String, dynamic> ||
            raw['status'] != 'APPROVED' ||
            raw['sourceFactChecked'] != true ||
            raw['translationReviewed'] != true ||
            raw['editorialReviewApproved'] != true ||
            raw['sourceKey'] is! String ||
            raw['sourceFingerprint'] is! String ||
            !_fingerprint.hasMatch(raw['sourceFingerprint'] as String) ||
            raw['reviewedBy'] is! String ||
            (raw['reviewedBy'] as String).trim().isEmpty ||
            raw['reviewEvidence'] is! String ||
            (raw['reviewEvidence'] as String).trim().isEmpty ||
            raw['sourceFacts'] is! Map<String, dynamic> ||
            raw['locales'] is! Map<String, dynamic>) return const {};
        if (mode == 'CURATED_AI' &&
            (raw['reviewMethod'] != 'AI_SOURCE_BOUND' ||
             !(raw['reviewedBy'] as String).contains('App Factory AI') ||
             !(raw['reviewEvidence'] as String).startsWith('docs/'))) {
          return const {};
        }
        final sourceMap = raw['sourceFacts'] as Map<String, dynamic>;
        if (sourceMap.keys.toSet().difference(
                const {'title', 'artist', 'date', 'medium', 'museum'}).isNotEmpty ||
            sourceMap.length != 5 ||
            sourceMap.values.any((v) => v is! String) ||
            (sourceMap['title'] as String).trim().isEmpty ||
            (sourceMap['artist'] as String).trim().isEmpty ||
            (sourceMap['date'] as String).trim().isEmpty ||
            (sourceMap['museum'] as String).trim().isEmpty) return const {};
        final key = raw['sourceKey'] as String;
        if (!_sourceKey.hasMatch(key) || result.containsKey(key)) {
          return const {};
        }
        final translations = raw['locales'] as Map<String, dynamic>;
        if (translations.keys.toSet().difference(locales).isNotEmpty ||
            translations.keys.length != locales.length) return const {};
        final texts = <String, Map<String, String>>{};
        for (final locale in locales) {
          final entry = translations[locale];
          if (entry is! Map<String, dynamic> ||
              entry.keys.toSet().difference(const {'short', 'detail'}).isNotEmpty ||
              entry.length != 2) return const {};
          final short = entry['short'];
          final detail = entry['detail'];
          if (short is! String || detail is! String ||
              short.trim().length < 15 || detail.trim().length < 15 ||
              short.length > 700 || detail.length > 700 ||
              short.contains('<') || detail.contains('<') ||
              short.contains('http://') || detail.contains('http://') ||
              short.contains('https://') || detail.contains('https://')) {
            return const {};
          }
          texts[locale] = Map.unmodifiable({
            'short': short.trim(), 'detail': detail.trim(),
          });
        }
        result[key] = ArtworkEditorialEntry(
          sourceKey: key,
          sourceFacts: Map.unmodifiable(sourceMap.map(
              (k, v) => MapEntry(k, v as String))),
          locales: Map.unmodifiable(texts));
      }
      return Map.unmodifiable(result);
    } catch (_) {
      return const {};
    }
  }
}
