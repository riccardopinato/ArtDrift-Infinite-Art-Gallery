import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/services/artwork_editorial_catalog.dart';

Map<String, dynamic> approvedFixture() {
  final entries = <String, Object>{};
  for (final locale in ArtEditorialCatalog.locales) {
    entries[locale] = {
      'short': 'A documented artwork by an identified artist, $locale.',
      'detail': 'Its source, date and material were reviewed for $locale.',
    };
  }
  return {
    'sourceKey': 'aic:12345',
    'sourceFingerprint': List.filled(64, 'a').join(),
    'status': 'APPROVED',
    'sourceFactChecked': true,
    'translationReviewed': true,
    'editorialReviewApproved': true,
    'reviewedBy': 'Named reviewer',
    'reviewEvidence': 'Reviewer decision #1234',
    'locales': entries,
  };
}

String encodePack(List<Map<String, dynamic>> records) => jsonEncode({
  'schemaVersion': 1,
  'reviewMode': 'CURATED_MANUAL',
  'records': records,
});

void main() {
  test('empty approved pack leaves original captions intact', () {
    final actual = ArtEditorialCatalog.parse(encodePack([]));
    expect(actual, isEmpty);
  });

  test('only complete manually approved six-language packs are displayed', () {
    final record = approvedFixture();
    final actual = ArtEditorialCatalog.parse(encodePack([record]));
    expect(actual.keys, ['aic:12345']);
    expect(actual['aic:12345']!.textFor('it')!['short'],
        contains('identified artist'));
    expect(actual['aic:12345']!.textFor('fr')!['detail'],
        contains('reviewed'));
    expect(actual['aic:12345']!.textFor('xx'), isNull);
  });

  test('a generated but unreviewed Qwen record is never displayed', () {
    final record = approvedFixture()..['status'] = 'REVIEW_PENDING';
    expect(ArtEditorialCatalog.parse(encodePack([record])), isEmpty);
    final notFactChecked = approvedFixture()..['sourceFactChecked'] = false;
    expect(ArtEditorialCatalog.parse(encodePack([notFactChecked])), isEmpty);
    final noReviewEvidence = approvedFixture()..['reviewEvidence'] = '';
    expect(ArtEditorialCatalog.parse(encodePack([noReviewEvidence])), isEmpty);
  });

  test('missing locale or field blocks entire editorial pack', () {
    final record = approvedFixture();
    final locales = record['locales'] as Map<String, Object>;
    locales.remove('pt');
    expect(ArtEditorialCatalog.parse(encodePack([record])), isEmpty);
    final record2 = approvedFixture();
    final locales2 = record2['locales'] as Map<String, Object>;
    (locales2['en'] as Map<String, String>).remove('detail');
    expect(ArtEditorialCatalog.parse(encodePack([record2])), isEmpty);
  });

  test('malicious markup, duplicate keys and invalid provenance fail closed', () {
    final bad = approvedFixture();
    final locales = bad['locales'] as Map<String, Object>;
    (locales['it'] as Map<String, String>)['short'] =
        '<script>alert(1)</script>';
    expect(ArtEditorialCatalog.parse(encodePack([bad])), isEmpty);
    final valid = approvedFixture();
    expect(ArtEditorialCatalog.parse(encodePack([valid, valid])), isEmpty);
    final invalid = approvedFixture()..['sourceKey'] = 'unknown:123';
    expect(ArtEditorialCatalog.parse(encodePack([invalid])), isEmpty);
  });
}
