"""Offline cross-checks for the remote-only, source-bound Met batch."""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
ASSET = ROOT / 'assets/museums/catalog_fasttrack_met_20261217_001.json'
TEXT = ROOT / 'assets/gallery/editorial_met_20261217_6lang.json'
TRACE = 'docs/evidence/ARTDRIFT_MET_20261217_001.json'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def digest(data):
    content = json.dumps(data, ensure_ascii=False, sort_keys=True,
                         separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(content).hexdigest()


class TestMetPack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = read(ASSET)
        cls.trace = read(ROOT / TRACE)
        cls.texts = read(TEXT)

    def test_disjoint_source_id_object_and_image(self):
        existing = set()
        for other in [ROOT / 'assets/gallery/catalog.json',
                      *(ROOT / 'assets/museums').glob('catalog*.json')]:
            if other == ASSET:
                continue
            for row in read(other):
                if row.get('museum_source') == 'met':
                    existing.add(str(row['museum_native_id']))
        self.assertEqual(len(self.rows), 100)
        self.assertEqual(len(self.trace['records']), 100)
        self.assertFalse(self.trace['commercialRelease'])
        self.assertFalse(self.trace['humanReviewClaimed'])
        self.assertEqual(len({r['artist_title'] for r in self.rows}), 51)
        excluded = self.trace['excludedResearch']
        self.assertEqual(excluded['artifact'], 15330559994)
        self.assertEqual(set(excluded['excludedMetIDs']),
                         {'437344','13183','437430','436880','441104','11105'})
        existing.update(excluded['excludedMetIDs'])
        self.assertEqual(len({r['remote_preview_url'] for r in self.rows}), 100)
        self.assertEqual(len({r['previewSHA256'] for r in self.trace['records']}), 100)
        for row, proof in zip(self.rows, self.trace['records']):
            native = str(proof['objectID'])
            self.assertNotIn(native, existing)
            existing.add(native)
            self.assertEqual(row['museum_native_id'], native)
            self.assertEqual(row['id'], 10000000 + int(native))
            self.assertEqual(row['source_identity'], f'met:{native}')
            self.assertEqual(proof['sourceKey'], row['source_identity'])
            self.assertEqual(proof['catalogSHA256'], digest(row))
            self.assertTrue(proof['isPublicDomain'])
            self.assertFalse(proof['rightsAndReproduction'])
            self.assertLessEqual(int(proof['artistEndDate']), 1950)
            self.assertTrue(1850 <= proof['objectEndDate'] <= 1930)
            self.assertEqual(proof['objectName'], 'Painting')
            self.assertEqual(row['rights_license'], 'CC0')
            self.assertEqual(proof['apiURL'], row['rights_evidence_url'])
            self.assertEqual(proof['objectURL'], row['remote_museum_url'])
            self.assertEqual(proof['primaryImageSmall'], row['remote_preview_url'])
            self.assertEqual(proof['primaryImage'], row['remote_full_url'])
            self.assertEqual(proof['originalHeader']['mime'], 'image/jpeg')
            self.assertIn(proof['originalHeader']['http'], [200, 206])
            self.assertGreaterEqual(min(proof['jpeg']), 280)
            self.assertGreater(proof['previewBytes'], 0)
            for fingerprint in [proof['apiSHA256'], proof['previewSHA256'],
                                proof['originalHeader']['prefix128sha256']]:
                self.assertRegex(fingerprint, r'^[0-9a-f]{64}$')
            self.assertFalse(row.get('bootstrap_asset'))
            self.assertTrue(row['pixel_manifest_additive'])
            self.assertFalse(row['commercially_approved'])
            self.assertFalse(row['worldwide_distribution_reviewed'])

    def test_source_bound_captions(self):
        self.assertEqual(self.texts['reviewMode'], 'CURATED_AI')
        self.assertEqual(len(self.texts['records']), 100)
        for work, text, trace in zip(self.rows, self.texts['records'],
                                     self.trace['records']):
            facts = {'artist': work['artist_title'], 'date': work['date_display'],
                     'medium': work['medium_display'], 'title': work['title'],
                     'museum': work['museum_name']}
            self.assertEqual(text['sourceKey'], work['source_identity'])
            self.assertEqual(text['sourceFacts'], facts)
            self.assertEqual(text['sourceFingerprint'], digest(facts))
            self.assertEqual(text['reviewEvidence'], TRACE)
            self.assertEqual(trace['captionsSHA256'], digest(text))
            self.assertEqual(trace['sourceFingerprint'], text['sourceFingerprint'])
            self.assertEqual(set(text['locales']), {'it','en','fr','es','de','pt'})
            self.assertEqual(len({c['detail'] for c in text['locales'].values()}), 6)
            for translation in text['locales'].values():
                self.assertIn(facts['title'], translation['short'])
                self.assertIn(facts['artist'], translation['short'])
                self.assertIn(facts['date'], translation['detail'])
                self.assertTrue(any(term in translation['detail']
                                    for term in work['subject_terms']))


class TestMetWave2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.asset = ROOT / 'assets/museums/catalog_fasttrack_met_20261217_002.json'
        cls.text = ROOT / 'assets/gallery/editorial_met_20261217_002_6lang.json'
        cls.trace_path = 'docs/evidence/ARTDRIFT_MET_20261217_002.json'
        cls.catalogue = read(cls.asset)
        cls.captions = read(cls.text)
        cls.receipt = read(ROOT / cls.trace_path)

    def test_wave_remains_source_bound_and_disjoint(self):
        old = [row for path in [ROOT / 'assets/gallery/catalog.json',
                               *(ROOT / 'assets/museums').glob('catalog*.json')]
               if path != self.asset for row in read(path)]
        source_ids = {str(row.get('museum_native_id') or row['id']) for row in old
                      if row.get('museum_source') == 'met'}
        source_ids.update(map(str, self.receipt['excludedResearchMetIds']))
        artwork_ids = {row['id'] for row in old if row.get('museum_source') == 'met'}
        media = {row.get(k) for row in old for k in ('remote_preview_url', 'remote_full_url')}
        images = {x['previewSHA256'] for x in read(ROOT / TRACE)['records']}
        previous_dhash = set()
        self.assertEqual(self.receipt['basis'], '2198121260ce865faf90b22e35e80a79cdf62a3b')
        self.assertFalse(self.receipt['commercialRelease'])
        self.assertFalse(self.receipt['humanReviewClaimed'])
        self.assertFalse(self.receipt['mainCatalogMediaChanged'])
        self.assertEqual(len(self.catalogue), 100)
        self.assertEqual(len(self.receipt['records']), len(self.catalogue))
        self.assertLess(self.asset.stat().st_size + self.text.stat().st_size, 440_000)
        for artwork, proof in zip(self.catalogue, self.receipt['records']):
            identifier = proof['objectID']
            native = str(identifier)
            self.assertNotIn(native, source_ids)
            source_ids.add(native)
            self.assertNotIn(artwork['id'], artwork_ids)
            artwork_ids.add(artwork['id'])
            self.assertEqual(artwork['id'], 10000000 + identifier)
            self.assertEqual(artwork['museum_native_id'], native)
            self.assertEqual(artwork['source_identity'], f'met:{native}')
            self.assertEqual(proof['sourceKey'], artwork['source_identity'])
            self.assertEqual(proof['catalogSHA256'], digest(artwork))
            self.assertEqual(proof['objectName'], 'Painting')
            self.assertTrue(proof['isPublicDomain'])
            self.assertFalse(proof['rightsAndReproduction'])
            self.assertLessEqual(int(proof['artistEndDate']), 1950)
            self.assertTrue(1750 <= proof['objectEndDate'] <= 1929)
            self.assertEqual(artwork['rights_license'], 'CC0')
            self.assertTrue(artwork['source_provenance_verified'])
            self.assertTrue(artwork['pixel_manifest_additive'])
            self.assertFalse(artwork['commercially_approved'])
            self.assertFalse(artwork['worldwide_distribution_reviewed'])
            self.assertFalse(artwork.get('bootstrap_asset'))
            self.assertEqual(artwork['rights_review_reference'], self.trace_path)
            for field, proof_field in [('remote_preview_url', 'primaryImageSmall'),
                                       ('remote_full_url', 'primaryImage')]:
                self.assertEqual(artwork[field], proof[proof_field])
                self.assertNotIn(artwork[field], media)
                media.add(artwork[field])
            self.assertEqual(artwork['rights_evidence_url'], proof['apiURL'])
            self.assertEqual(artwork['remote_museum_url'], proof['objectURL'])
            self.assertEqual([artwork['thumbnail']['width'],
                              artwork['thumbnail']['height']], proof['jpeg'])
            self.assertGreaterEqual(min(proof['jpeg']), 280)
            self.assertLessEqual(max(proof['jpeg']), 1250)
            self.assertGreater(proof['previewBytes'], 0)
            self.assertLessEqual(proof['previewBytes'], 1_500_000)
            self.assertEqual(proof['originalHeader']['mime'], 'image/jpeg')
            self.assertIn(proof['originalHeader']['http'], [200, 206])
            for fingerprint in [proof['apiSHA256'], proof['previewSHA256'],
                                proof['originalHeader']['prefix128sha256']]:
                self.assertRegex(fingerprint, r'^[0-9a-f]{64}$')
            self.assertNotIn(proof['previewSHA256'], images)
            images.add(proof['previewSHA256'])
            dhash = int(proof['dHash64'], 16)
            self.assertTrue(all((dhash ^ old).bit_count() >= 7 for old in previous_dhash))
            previous_dhash.add(dhash)

    def test_every_artwork_has_six_linked_captions(self):
        self.assertEqual(self.captions['reviewMode'], 'CURATED_AI')
        self.assertEqual(len(self.captions['records']), len(self.catalogue))
        self.assertEqual(len({a['sourceKey'] for a in self.captions['records']}), len(self.catalogue))
        for art, item, proof in zip(self.catalogue, self.captions['records'], self.receipt['records']):
            expected = {'artist': art['artist_title'], 'date': art['date_display'],
                        'medium': art['medium_display'], 'title': art['title'],
                        'museum': art['museum_name']}
            self.assertEqual(item['sourceKey'], art['source_identity'])
            self.assertEqual(item['sourceFacts'], expected)
            self.assertEqual(item['sourceFingerprint'], digest(expected))
            self.assertEqual(proof['sourceFingerprint'], item['sourceFingerprint'])
            self.assertEqual(proof['captionsSHA256'], digest(item))
            self.assertEqual(item['reviewEvidence'], self.trace_path)
            self.assertEqual(set(item['locales']), {'it','en','fr','es','de','pt'})
            self.assertEqual(len({v['detail'] for v in item['locales'].values()}), 6)
            for pair in item['locales'].values():
                self.assertIn(expected['title'], pair['short'])
                self.assertIn(expected['artist'], pair['short'])
                self.assertIn(expected['date'], pair['detail'])
                self.assertIn('Metropolitan Museum of Art', pair['detail'])


if __name__ == '__main__':
    unittest.main()
