import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/services/art_museum_diversity.dart';
import 'package:artdrift/services/catalog_service.dart';
import 'package:artdrift/museums/museum_catalog.dart';

Artwork painting(String source, String museum, int id) {
  const previewHosts = {
    'met': 'https://images.metmuseum.org/test.jpg',
    'cleveland': 'https://openaccess-cdn.clevelandart.org/test.jpg',
    'rijks': 'https://iiif.micr.io/test/full/400,/0/default.jpg',
  };
  return Artwork(
    id: id,
    title: 'Painting $id',
    artist: 'Verified artist',
    date: '1880',
    imageId: '',
    publicDomain: true,
    artworkType: 'Painting',
    museumSource: source,
    museumName: museum,
    museumNativeId: '$id',
    remotePreviewUrl: previewHosts[source]!,
    rightsLicense: 'CC0',
    rightsEvidenceUrl: 'https://example.org/official-rights',
  );
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('real bundled thumbnails represent at least seven museums', () async {
    final catalog = CatalogService();
    addTearDown(catalog.close);
    final original = await catalog.bundled();
    final international = await const MuseumCatalog().bundled();
    final selected = ArtMuseumDiversity.select(
        [...original, ...international], maxPerMuseum: 50);
    final byMuseum = <String, int>{};
    for (final work in selected) {
      expect(work.hasBundledPreview, isTrue);
      byMuseum.update(work.displayedMuseum, (v) => v + 1,
          ifAbsent: () => 1);
    }
    expect(byMuseum.length, greaterThanOrEqualTo(7));
    expect(byMuseum.values.every((v) => v <= 50), isTrue);
    expect(selected.map((a) => a.catalogKey).toSet().length,
        selected.length);
  });
  test('balances museums without reproducing the oversized source', () {
    final catalogue = [
      for (var i = 0; i < 80; i++) painting('cleveland', 'Cleveland', i + 1),
      for (var i = 0; i < 7; i++) painting('met', 'Met', i + 101),
      for (var i = 0; i < 12; i++) painting('rijks', 'Rijks', i + 201),
    ];
    final mix = ArtMuseumDiversity.select(catalogue,
        maxPerMuseum: 7, hasPreview: (_) => true);
    expect(mix.length, 21);
    expect(mix.map((a) => a.catalogKey).toSet().length, mix.length);
    final counts = <String, int>{};
    for (final art in mix) {
      counts.update(art.displayedMuseum, (v) => v + 1, ifAbsent: () => 1);
    }
    expect(counts, {'Cleveland': 7, 'Met': 7, 'Rijks': 7});
    for (var index = 1; index < mix.length; index++) {
      expect(mix[index].displayedMuseum,
          isNot(mix[index - 1].displayedMuseum));
    }
    expect(ArtMuseumDiversity.select(catalogue, maxPerMuseum: 7,
      hasPreview: (_) => true).map((a) => a.catalogKey).toList(),
      mix.map((a) => a.catalogKey).toList());
  });

  test('requires actual image-backed candidates and preserves source IDs', () {
    final met = painting('met', 'Met', 1);
    final rijks = painting('rijks', 'Rijks', 2);
    final picked = ArtMuseumDiversity.select([met, rijks, met],
        hasPreview: (art) => art.museumSource == 'rijks');
    expect(picked.single.catalogKey, rijks.catalogKey);
    expect(ArtMuseumDiversity.select([met, rijks]), isEmpty);
  });

  test('invalid quotas are rejected', () {
    expect(() => ArtMuseumDiversity.select(const [],
        maxPerMuseum: 0), throwsArgumentError);
  });
}
