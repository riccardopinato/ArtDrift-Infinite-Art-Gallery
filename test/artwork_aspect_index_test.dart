import 'package:artdrift/models/artwork.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/services/artwork_aspect_index.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('all 4499 source WebP pixel dimensions are packaged and accessible',
      () async {
    await ArtworkAspectIndex.instance.initialize();
    expect(ArtworkAspectIndex.instance.sourceCount, 4499);
    const art = Artwork(id: 100191, title: 'Source test',
        artist: '', date: '', imageId: '', publicDomain: true,
        imageWidth: 100, imageHeight: 900);
    // Verified source preview is 200 x 139, despite intentionally
    // contradictory museum metadata of 100 x 900.
    expect(ArtworkAspectIndex.instance.forArtwork(art),
        closeTo(200 / 139, 1e-9));
  });
  test('measured WebP pixels override untrusted artwork metadata geometry', () {
    final ratios = ArtworkAspectIndex.decode(
      '{"schema_version":1,"source_count":2,"sources":'
      '{"aic:12":[250,500],"met:99":[800,400]},'
      '"duplicate_aspect_mismatches":[]}');
    expect(ratios['aic:12'], 0.5);
    expect(ratios['met:99'], 2.0);
  });

  test('source mismatch and invalid dimensions cannot enter the layout', () {
    expect(() => ArtworkAspectIndex.decode(
      '{"schema_version":1,"source_count":2,'
      '"sources":{"aic:12":[250,500]}}'), throwsFormatException);
    expect(() => ArtworkAspectIndex.decode(
      '{"schema_version":1,"source_count":1,'
      '"sources":{"aic:12":[0,500]}}'), throwsFormatException);
    expect(() => ArtworkAspectIndex.decode(
      '{"schema_version":1,"source_count":1,'
      '"sources":{"aic:12":[250,-500]}}'), throwsFormatException);
  });
}
