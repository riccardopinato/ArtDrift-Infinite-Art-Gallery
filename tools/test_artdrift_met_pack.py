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


if __name__ == '__main__':
    unittest.main()
