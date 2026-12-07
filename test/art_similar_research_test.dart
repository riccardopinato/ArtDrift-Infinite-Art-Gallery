import 'dart:convert';
import 'dart:io';

import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/services/art_similar_research.dart';
import 'package:artdrift/ui/localization.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('default released configuration never exposes research results', () {
    expect(ArtSimilarResearch.enabled, false);
    expect(ArtSimilarResearch.candidates(
      const Artwork(
        id: 100191,
        title: 'Stack of Wheat',
        artist: 'Claude Monet',
        date: '1890',
        imageId: '8bd40b36-43ea-8b02-d76a-b325962b86db',
        publicDomain: true,
        artworkType: 'Painting',
        bootstrapAsset: 'assets/gallery/thumbs/100191.webp',
      ),
      const <Artwork>[],
      hasPreview: (_) => true,
    ), isEmpty);
  });

  test('research shortlist faithfully reproduces 29 links, 20 undirected pairs',
      () {
    final raw = jsonDecode(File(
      'research/tai036/TAI036_SHORTLIST_29_RESEARCH_ONLY.json',
    ).readAsStringSync()) as Map<String, dynamic>;
    expect(raw['release_enabled'], false);
    expect(raw['model_redistribution'], 'HOLD');
    expect(raw['image_derived_rights'], 'HOLD');
    final jsonLinks = (raw['neighbors'] as Map<String, dynamic>).map(
      (key, value) => MapEntry(key, (value as List).cast<String>()),
    );
    expect(ArtSimilarResearch.candidateKeys, jsonLinks);
    expect(jsonLinks.values.fold<int>(0, (n, v) => n + v.length), 29);
    final unique = <String>{};
    for (final entry in jsonLinks.entries) {
      expect(entry.key, startsWith('aic:'));
      expect(entry.value.length, inInclusiveRange(1, 3));
      expect(entry.value.toSet().length, entry.value.length);
      for (final target in entry.value) {
        expect(target, startsWith('aic:'));
        expect(target, isNot(entry.key));
        unique.add(([entry.key, target]..sort()).join('|'));
      }
    }
    expect(unique.length, 20);
  });

  test('every research artwork has a bundled public-domain AIC preview', () {
    final raw = jsonDecode(
        File('assets/gallery/catalog.json').readAsStringSync()) as List;
    final paintings = <String, Map<String, dynamic>>{
      for (final row in raw.cast<Map<String, dynamic>>())
        'aic:${row['id']}': row,
    };
    final keys = <String>{
      ...ArtSimilarResearch.candidateKeys.keys,
      ...ArtSimilarResearch.candidateKeys.values.expand((values) => values),
    };
    expect(keys.length, 29);
    for (final key in keys) {
      final item = paintings[key];
      expect(item, isNotNull, reason: 'Missing source identity $key');
      expect(item!['is_public_domain'], true);
      expect(item['artwork_type_title'], 'Painting');
      final path = item['bootstrap_asset'] as String;
      expect(File(path).existsSync(), true, reason: 'Missing image $path');
    }
  });

  test('all six translations explicitly label the research state', () {
    for (final locale in ArtDriftLocale.codes) {
      ArtDriftLocale.current.value = locale;
      expect(ArtDriftLocale.text('similarResearchTitle'), isNotEmpty);
      expect(ArtDriftLocale.text('similarResearchNotice'), isNotEmpty);
      expect(ArtDriftLocale.text('similarResearchButton'), isNotEmpty);
      expect(ArtDriftLocale.text('similarResearchTitle'),
          isNot('similarResearchTitle'));
    }
    ArtDriftLocale.current.value = 'it';
  });
}
