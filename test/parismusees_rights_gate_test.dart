import 'package:flutter_test/flutter_test.dart';
import 'package:artdrift/models/artwork.dart';

void main() {
  test('Paris Musées source-id, inventory and per-image CC0 gate is fail-closed', () {
    final json=<String,dynamic>{
      'id':16000226737,
      'title':'Sample painting',
      'artist_title':'Sample artist',
      'date_display':'1880',
      'image_id':'226737',
      'is_public_domain':true,
      'museum_source':'parismusees',
      'museum_name':'Petit Palais, musée des Beaux-arts de la Ville de Paris',
      'museum_native_id':'PP-123',
      'source_identity':'parismusees:226737:PP-123',
      'artwork_type_title':'Painting',
      'pixel_manifest_additive':true,
      'bootstrap_asset':'assets/museums/thumbs/parismusees_16000226737.webp',
      'remote_preview_url':'https://apicollections.parismusees.paris.fr/sites/default/files/sample.jpg',
      'remote_full_url':'https://apicollections.parismusees.paris.fr/sites/default/files/sample.jpg',
      'remote_museum_url':'https://parismuseescollections.paris.fr/node/226737',
      'rights_evidence_url':'https://parismuseescollections.paris.fr/node/226737',
      'rights_license':'CC0',
      'image_license_url':'https://creativecommons.org/publicdomain/zero/1.0/',
      'commercially_approved':true,
      'source_provenance_verified':true,
      'worldwide_distribution_reviewed':true,
      'rights_review_reference':
        'docs/evidence/ARTDRIFT_PARISMUSEES_SOURCE_IMAGE_RIGHTS_20261130.json'
    };
    final good=Artwork.fromJson(json);
    expect(good.parisMuseesRightsEvidenceComplete,isTrue);
    expect(good.displayable,isTrue);
    for(final changes in [
      {'rights_license':'Copyright'},
      {'image_license_url':'https://creativecommons.org/licenses/by-nc/4.0/'},
      {'museum_native_id':''},
      {'source_identity':'parismusees:226737:fake'},
      {'remote_preview_url':'https://example.net/sites/default/files/image.jpg'},
      {'remote_museum_url':'https://parismuseescollections.paris.fr.evil.test/node/226737'},
      {'remote_museum_url':'https://parismuseescollections.paris.fr/node/22'},
      {'commercially_approved':false},
      {'source_provenance_verified':false},
      {'bootstrap_asset':'assets/museums/thumbs/parismusees_wrong.webp'},
    ]) {
      final work=Artwork.fromJson({...json,...changes});
      expect(work.displayable,isFalse,reason:changes.toString());
    }
  });
}
