"""Offline source-preserving merge into a moving PR head (no API calls)."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image
from artdrift_parismusees_reconcile import reconcile
from artdrift_parismusees_verified_import import LICENCE, PACK, AUDIT, COUNTS, ROOT_ID

RIGHTS = 'CC0 Paris Musées / Petit Palais, musée des Beaux-Arts de la Ville de Paris'


def fixture(nid, inventory, title, tint):
    n = ROOT_ID + nid
    out = BytesIO()
    img = Image.new('RGB', (240, 240))
    img.putdata([((x * 3 + tint[0]) % 256, (y * 2 + tint[1]) % 256, (x + y + tint[2]) % 256)
                 for y in range(240) for x in range(240)])
    img.save(out, format='WEBP', quality=65)
    binary = out.getvalue()
    art = dict(id=n, image_id=str(nid), museum_source='parismusees',
               source_identity=f'parismusees:{nid}:{inventory}',
               museum_name='Petit Palais, musée des Beaux-arts de la Ville de Paris',
               museum_native_id=inventory, title=title, artist_title='Claude Monet',
               rights_license='CC0', image_license_url=LICENCE,
               source_provenance_verified=True, commercially_approved=True,
               worldwide_distribution_reviewed=True,
               bootstrap_asset=f'assets/museums/thumbs/parismusees_{n}.webp',
               thumbnail={'width': 240, 'height': 240})
    proof = dict(drupal_node_id=str(nid), status='SOURCE_IMAGE_CC0_VERIFIED',
                 inventory=inventory, museum=art['museum_name'], title=title,
                 verified_media_field_image_libre=True,
                 verified_media_field_image_droits=RIGHTS,
                 image_specific_copyright=LICENCE,
                 original_image_url='https://www.parismuseescollections.paris.fr/sites/default/files/a.jpg',
                 webp_sha256=hashlib.sha256(binary).hexdigest(),
                 webp_bytes=len(binary))
    return art, proof, binary


class ReconcileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'branch'
        self.stage = Path(self.tmp.name) / 'stage'
        self.root.mkdir()
        (self.stage / 'thumbs').mkdir(parents=True)
        self.before = fixture(226737, 'PPP439', 'Soleil couchant', (30, 60, 90))
        self.next = fixture(226738, 'PPP440', 'Portrait', (80, 60, 40))
        self.extra = fixture(226739, 'PPP441', 'Landscape', (90, 100, 110))
        self.seed(self.root, [self.before])
        self.seed(self.stage, [self.before, self.next], staged=True)

    def seed(self, directory, rows, staged=False):
        catalog = [r[0] for r in rows]
        audit = {'records': [r[1] for r in rows],
                 'verified_official_cc0_images': len(rows)}
        if staged:
            (directory / 'catalog.json').write_text(json.dumps(catalog))
            (directory / 'audit.json').write_text(json.dumps(audit))
            for art, _, data in rows:
                (directory / 'thumbs' / Path(art['bootstrap_asset']).name).write_bytes(data)
        else:
            (directory / PACK).parent.mkdir(parents=True, exist_ok=True)
            (directory / AUDIT).parent.mkdir(parents=True, exist_ok=True)
            (directory / COUNTS).parent.mkdir(parents=True, exist_ok=True)
            (directory / PACK).write_text(json.dumps(catalog))
            (directory / AUDIT).write_text(json.dumps(audit))
            (directory / COUNTS).write_text(
                'const int fastTrackParisMuseesNetNewCount = 1;\n'
                'const int fastTrackParisMuseesPinnedCount = 1;\n')
            for art, _, data in rows:
                p = directory / art['bootstrap_asset']
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(data)

    def test_merge_and_idempotent_second_run(self):
        self.assertEqual(reconcile(self.root, self.stage), 1)
        self.assertEqual(len(json.loads((self.root / PACK).read_text())), 2)
        before = (self.root / AUDIT).read_bytes()
        self.assertEqual(reconcile(self.root, self.stage), 0)
        self.assertEqual(before, (self.root / AUDIT).read_bytes())
        self.assertIn(' = 2;', (self.root / COUNTS).read_text())

    def test_preserve_new_upstream_records(self):
        self.seed(self.root, [self.before, self.extra])
        self.assertEqual(reconcile(self.root, self.stage), 1)
        self.assertEqual(len(json.loads((self.root / PACK).read_text())), 3)

    def test_corrupt_image_fails_closed_without_changes(self):
        picture = self.stage / 'thumbs' / Path(self.next[0]['bootstrap_asset']).name
        picture.write_bytes(b'bad')
        before = (self.root / PACK).read_bytes()
        with self.assertRaisesRegex(ValueError, 'WebP SHA256 mismatch'):
            reconcile(self.root, self.stage)
        self.assertEqual(before, (self.root / PACK).read_bytes())

    def test_same_id_modified_bitmap_never_overwrites(self):
        self.seed(self.root, [self.before, self.next])
        bad = fixture(226738, 'PPP440', 'Portrait', (11, 12, 13))
        self.seed(self.stage, [self.before, bad], staged=True)
        with self.assertRaisesRegex(ValueError, 'Conflicting already published'):
            reconcile(self.root, self.stage)

    def test_latest_search_wave_metadata_reconciles_with_image_proofs(self):
        staged_path = self.stage / 'audit.json'
        staged = json.loads(staged_path.read_text())
        staged.update({
            'generated_utc': '2026-11-30T22:54:11+00:00',
            'wave2_search_wave': 2,
            'wave2_search_terms': ['nature morte', 'marine'],
            'wave2_candidate_ids': 90,
            'wave2_rights_painting_candidates': 4,
            'wave2_net_new': 2,
            'wave2_hold_categories': {'MISSING_PROVENANCE': 2},
        })
        staged_path.write_text(json.dumps(staged))
        self.assertEqual(reconcile(self.root, self.stage), 1)
        audit = json.loads((self.root / AUDIT).read_text())
        self.assertEqual(audit['verified_official_cc0_images'], 2)
        self.assertEqual(audit['wave2_search_wave'], 2)
        self.assertEqual(audit['wave2_search_terms'], staged['wave2_search_terms'])
        self.assertEqual(audit['wave2_candidate_ids'], 90)
        self.assertEqual(audit['wave2_rights_painting_candidates'], 4)
        self.assertEqual(audit['wave2_net_new'], 1)
        self.assertEqual(audit['source_batch_events'][-1]['pipeline_verified_new'], 2)
        self.assertEqual(audit['source_batch_events'][-1]['net_new_merged'], 1)
        previous_bytes = (self.root / AUDIT).read_bytes()
        self.assertEqual(reconcile(self.root, self.stage), 0)
        self.assertEqual(previous_bytes, (self.root / AUDIT).read_bytes())

    def test_malformed_wave_metadata_rejected_before_bitmap_write(self):
        staged_path = self.stage / 'audit.json'
        staged = json.loads(staged_path.read_text())
        staged.update({
            'generated_utc': '2026-11-30T22:54:11+00:00',
            'wave2_search_wave': 2,
            'wave2_search_terms': ['valid', 'valid'],
            'wave2_candidate_ids': 90,
            'wave2_rights_painting_candidates': 4,
            'wave2_net_new': 2,
            'wave2_hold_categories': {},
        })
        staged_path.write_text(json.dumps(staged))
        old_catalog = (self.root / PACK).read_bytes()
        with self.assertRaisesRegex(ValueError, 'Malformed Paris Musées search wave evidence'):
            reconcile(self.root, self.stage)
        self.assertEqual((self.root / PACK).read_bytes(), old_catalog)
        self.assertFalse((self.root / self.next[0]['bootstrap_asset']).exists())

    def test_duplicate_inventory_fails_closed(self):
        duplicate = fixture(226740, 'PPP439', 'Different', (12, 14, 16))
        self.seed(self.stage, [self.before, duplicate], staged=True)
        with self.assertRaisesRegex(ValueError, 'Conflicting new museum inventory'):
            reconcile(self.root, self.stage)


if __name__ == '__main__':
    unittest.main()
