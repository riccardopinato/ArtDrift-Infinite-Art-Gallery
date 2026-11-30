import 'package:artdrift/models/artwork.dart';
import 'package:flutter_test/flutter_test.dart';

Map<String, dynamic> verifiedNationalmuseum() => {
  'id': 10000019008,
  'museum_source': 'nationalmuseum',
  'museum_native_id': '19008',
  'source_identity': 'nationalmuseum:19008',
  'museum_name': 'Nationalmuseum, Stockholm',
  'title': 'Birds',
  'artist_title': 'Unknown artist',
  'date_display': '1810',
  'artwork_type_title': 'Painting',
  'pixel_manifest_additive': true,
  'is_public_domain': true,
  'rights_license': 'Public Domain',
  'rights_evidence_url':
      'https://commons.wikimedia.org/wiki/File:Birds_-_Nationalmuseum_-_19008.tif',
  'remote_museum_url':
      'https://commons.wikimedia.org/wiki/File:Birds_-_Nationalmuseum_-_19008.tif',
  'remote_preview_url':
      'https://thumb.wikimedia.org/wikipedia/commons/thumb/a/b/image.tif/480px-image.tif.jpg',
  'remote_full_url':
      'https://thumb.wikimedia.org/wikipedia/commons/thumb/a/b/image.tif/480px-image.tif.jpg',
  'bootstrap_asset': 'assets/museums/thumbs/nationalmuseum_10000019008.webp',
};

void main() {
  test('Nationalmuseum source ID, local image and PDM file are all required', () {
    final work = Artwork.fromJson(verifiedNationalmuseum());
    expect(work.displayable, true);
    expect(work.hasBundledPreview, true);
    expect(work.displayedMuseum, 'Nationalmuseum, Stockholm');
    expect(work.imageUrl(), contains('thumb.wikimedia.org'));
    expect(work.museumUrl, startsWith('https://commons.wikimedia.org/wiki/File:'));
    expect(Artwork.fromJson(work.toJson()).nationalmuseumRightsEvidenceComplete,
      true);
  });

  test('unverified museum name cannot impersonate licensed image', () {
    for (final change in <String, Object>{
      'is_public_domain': false,
      'pixel_manifest_additive': false,
      'rights_license': 'CC BY-NC 4.0',
      'museum_native_id': '19009',
      'source_identity': 'nationalmuseum:99999',
      'bootstrap_asset': 'assets/museums/thumbs/fake.webp',
      'remote_preview_url': 'https://upload.wikimedia.org.attacker.test/evil.jpg',
      'remote_museum_url': 'https://attacker.test/wiki/File:bad.jpg',
      'artwork_type_title': 'Photograph',
    }.entries) {
      final modified = verifiedNationalmuseum()..[change.key] = change.value;
      expect(Artwork.fromJson(modified).displayable, false,
          reason: change.key);
    }
  });

  test('non-verified museum source URL cannot masquerade as an image', () {
    expect(Artwork.officialImageUrl(
      'https://upload.wikimedia.org/wikipedia/commons/thumb/a/b/c.jpg',
      'nationalmuseum'), true);
    expect(Artwork.officialImageUrl(
      'https://upload.wikimedia.org/wikipedia/en/a/b/c.jpg',
      'nationalmuseum'), false);
    expect(Artwork.officialImageUrl(
      'https://thumb.wikimedia.org/wikipedia/commons/thumb/a/b/c.jpg',
      'nationalmuseum'), true);
    expect(Artwork.officialImageUrl(
      'https://thumb.wikimedia.org.attacker.invalid/wikipedia/commons/c.jpg',
      'nationalmuseum'), false);
  });
}
