import 'dart:convert';

import 'package:flutter/services.dart';

/// Explicitly curated editorial text. Empty or malformed assets fail closed.
///
/// Neither Qwen generation, CI lint nor offline semantic preflight can set
/// this app-visible gate. Only a separate, recorded editorial approval can.
class ArtworkEditorialEntry {
  const ArtworkEditorialEntry({
    required this.sourceKey,
    required this.locales,
  });
  final String sourceKey;
  final Map<String, Map<String, String>> locales;

  Map<String, String>? textFor(String locale) => locales[locale];
}

abstract final class ArtEditorialCatalog {
  static const assetPath = 'assets/gallery/editorial_approved.json';
  static const locales = <String>{'it', 'en', 'fr', 'es', 'de', 'pt'};
  static final _sourceKey = RegExp(
    r'^(aic|cleveland|met|nga|rijks|smithsonian):[0-9]+$');
  static final _fingerprint = RegExp(r'^[0-9a-f]{64}$');

  static Future<Map<String, ArtworkEditorialEntry>> load({
    AssetBundle? bundle,
  }) async {
    try {
      final content = await (bundle ?? rootBundle).loadString(assetPath);
      return parse(content);
    } catch (_) {
      // An absent or broken optional editorial pack never breaks the gallery.
      return const {};
    }
  }

  /// Fail-closed validation; no claim to authenticate a reviewer or a museum.
  /// The publishing tool enforces original-source provenance and review logs.
  static Map<String, ArtworkEditorialEntry> parse(String content) {
    try {
      final decoded = jsonDecode(content);
      if (decoded is! Map<String, dynamic> ||
          decoded['schemaVersion'] != 1 ||
          decoded['reviewMode'] != 'CURATED_MANUAL' ||
          decoded['records'] is! List) return const {};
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
            raw['locales'] is! Map<String, dynamic>) return const {};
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
          sourceKey: key, locales: Map.unmodifiable(texts));
      }
      return Map.unmodifiable(result);
    } catch (_) {
      return const {};
    }
  }
}
