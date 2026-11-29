import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/services/artwork_aspect_index.dart';

void main() {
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
