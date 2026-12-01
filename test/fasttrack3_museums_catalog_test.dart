import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';
import 'package:artdrift/museums/museum_catalog.dart';
import 'support/fasttrack_counts.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const path = 'assets/museums/catalog_fasttrack_museum3_20261201_001.json';

  test('Fast Track 3.0 separates Yale Art Gallery, Europe and Australia rights', () async {
    final raw = jsonDecode(await rootBundle.loadString(path)) as List;
    expect(raw.length, fastTrackMuseum3NetNewCount);
    expect(raw.length, inInclusiveRange(0, 100));
    expect(fastTrackMuseum3PinnedCount, raw.length);
    final nativeIds = <String>{};
    final art = <Artwork>[];
    for (final item in raw) {
      final work = Artwork.fromJson((item as Map).cast<String, dynamic>());
      final museum = work.museumName;
      expect(museum, anyOf('Yale University Art Gallery, New Haven',
          'Kunsthistorisches Museum, Vienna'));
      expect(museum, isNot('Yale Center for British Art'));
      expect(work.museumSource, 'museum3');
      expect(work.sourceIdentity, startsWith('museum3:'));
      expect(nativeIds.add(work.sourceIdentity), isTrue);
      expect(work.fastTrack3RightsEvidenceComplete, isTrue);
      expect(work.displayable, isTrue);
      expect(work.hasBundledPreview, isTrue);
      expect(work.rightsLicense, 'Public Domain');
      expect(work.imageLicenseUrl,
          'https://creativecommons.org/publicdomain/mark/1.0/');
      expect(work.rightsReviewReference,
          'docs/evidence/ARTDRIFT_FASTTRACK3_MUSEUM_IMAGE_RIGHTS_20261201.json');
      expect(work.imageWidth, inInclusiveRange(90, 480));
      expect(work.imageHeight, inInclusiveRange(90, 480));
      final binary = await rootBundle.load(work.bootstrapAsset);
      expect(binary.lengthInBytes, inInclusiveRange(250, 32000));
      final data = binary.buffer.asUint8List();
      expect(data.take(4).toList(), [82, 73, 70, 70]);
      expect(data.skip(8).take(4).toList(), [87, 69, 66, 80]);
      art.add(work);
    }
    final all = await const MuseumCatalog().bundled();
    expect(all.where((w) => w.museumSource == 'museum3').length, raw.length);
    // Existing Yale Center for British Art must remain a separate identity.
    expect(all.where((w) => w.museumSource == 'yale').length, 177);
  });

  test('unverified museum candidates never become displayable', () {
    const source = Artwork(id: 17000012345, imageId: '12345',
      title: 'Unverified source', artist: 'Unverified artist', date: '1888',
      publicDomain: true, artworkType: 'Painting',
      museumSource: 'museum3',
      museumName: 'National Gallery of Victoria, Melbourne',
      museumNativeId: '123',
      sourceIdentity: 'museum3:ngv:123',
      bootstrapAsset: 'assets/museums/thumbs/museum3_17000012345.webp',
      rightsLicense: 'Public Domain',
      imageLicenseUrl: 'https://creativecommons.org/publicdomain/mark/1.0/',
      rightsEvidenceUrl: 'https://commons.wikimedia.org/wiki/File:Unverified.jpg',
      remoteMuseumUrl: 'https://www.ngv.vic.gov.au/explore/collection/work/5990/',
      remotePreviewUrl: 'https://thumb.wikimedia.org/wikipedia/commons/thumb/a/a/file.jpg/480px.jpg',
      remoteFullUrl: 'https://thumb.wikimedia.org/wikipedia/commons/thumb/a/a/file.jpg/480px.jpg',
      rightsReviewReference: 'docs/evidence/ARTDRIFT_FASTTRACK3_MUSEUM_IMAGE_RIGHTS_20261201.json',
      pixelManifestAdditive: true,
      imageWidth: 480, imageHeight: 360);
    expect(source.fastTrack3RightsEvidenceComplete, isFalse);
    expect(source.displayable, isFalse);
    expect(Artwork.officialImageUrl('https://thumb.wikimedia.org.evil.test/a.jpg',
        'museum3'), isFalse);
  });
}
