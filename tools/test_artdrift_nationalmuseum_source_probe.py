"""Offline national museum archive safety, source and LIDO schema probe."""
import io
import tarfile
import unittest

import artdrift_nationalmuseum_source_probe as n

class MuseumNationalProbeTests(unittest.TestCase):
    def archive(self,filename="sample.xml"):
        f=io.BytesIO()
        with tarfile.open(fileobj=f,mode="w:gz") as t:
            raw=(b'<lido xmlns="http://www.lido-schema.org"><lidoRecID>'
                 b'official-id</lidoRecID></lido>')
            info=tarfile.TarInfo(filename)
            info.size=len(raw)
            t.addfile(info,io.BytesIO(raw))
        return f.getvalue()
    def test_exact_pinned_source_version(self):
        self.assertEqual(len(n.SHA),40)
        self.assertEqual(len(n.ARCHIVES),3)
        self.assertEqual(n.local("{http://www.lido-schema.org}lido"),"lido")
    def test_structured_member_audit_without_disk_extraction(self):
        evidence=n.summarize_archive(self.archive(),"sample.tgz")
        self.assertEqual(evidence["xml_files"],1)
        self.assertEqual(evidence["source_records_examined"],1)
        self.assertEqual(evidence["xml_structure_samples"][0]["root"],"lido")
    def test_tar_traversal_is_rejected(self):
        with self.assertRaises(ValueError):
            n.summarize_archive(self.archive("../unsafe.xml"),"bad.tgz")

if __name__=="__main__":
    unittest.main()
