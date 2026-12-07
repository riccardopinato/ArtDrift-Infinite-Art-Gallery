import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/services/art_similar_research.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  Artwork painting(int id) => Artwork(
    id: id,
    title: 'Research painting $id',
    artist: 'Monet',
    date: '1900',
    imageId: 'abcdefab-cdef-abcd-1234-abcd1234abcd',
    publicDomain: true,
    artworkType: 'Painting',
    bootstrapAsset: 'assets/gallery/thumbs/$id.webp',
  );

  test('explicit opt-in resolves valid nearby AIC image, not source itself', () {
    final source = painting(103139);
    final target = painting(20701);
    final available = [source, target, painting(874)];
    expect(ArtSimilarResearch.enabled, true);
    expect(ArtSimilarResearch.candidates(
      source, available, hasPreview: (_) => true),
      [target],
    );
    expect(ArtSimilarResearch.candidates(
      source, available, hasPreview: (art) => art.id != 20701),
      isEmpty,
    );
    expect(ArtSimilarResearch.candidates(
      source, available, hasPreview: (art) => art.id != 103139),
      isEmpty,
    );
  }, skip: !ArtSimilarResearch.enabled);

  test('non-AIC or non-public-domain originals never get suggestions', () {
    final source = painting(103139);
    final target = painting(20701);
    final foreign = Artwork(
      id: source.id, title: source.title, artist: source.artist,
      date: source.date, imageId: source.imageId,
      publicDomain: true, artworkType: 'Painting',
      museumSource: 'met', bootstrapAsset: source.bootstrapAsset,
    );
    final private = Artwork(
      id: source.id, title: source.title, artist: source.artist,
      date: source.date, imageId: source.imageId,
      publicDomain: false, artworkType: 'Painting',
      bootstrapAsset: source.bootstrapAsset,
    );
    expect(ArtSimilarResearch.candidates(
      foreign, [source, target], hasPreview: (_) => true), isEmpty);
    expect(ArtSimilarResearch.candidates(
      private, [source, target], hasPreview: (_) => true), isEmpty);
  }, skip: !ArtSimilarResearch.enabled);
}
