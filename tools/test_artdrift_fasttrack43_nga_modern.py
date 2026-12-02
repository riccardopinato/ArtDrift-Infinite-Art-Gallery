import tempfile,unittest,csv,json
from pathlib import Path
import artdrift_fasttrack43_nga_modern as m
class NgaModernOffline(unittest.TestCase):
    def csv(self,path,keys,items):
        with path.open("w",newline="",encoding="utf-8") as f:
            w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(items)
    def test_source_rows_rights_artist_year_and_uuid(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            self.csv(d/"constituents.csv",["constituentID","beginYear","endYear","forwardDisplayName"],
               [{"constituentID":1,"beginYear":1850,"endYear":1930,"forwardDisplayName":"Known Modern"},
                {"constituentID":2,"beginYear":1890,"endYear":1970,"forwardDisplayName":"Still Copyrighted"}])
            self.csv(d/"objects.csv",["objectID","classification","beginYear","endYear","displayDate","accessioned","accessionNum","title","attribution"],
              [{"objectID":12,"classification":"Painting","beginYear":1905,"endYear":1905,"displayDate":"1905","accessioned":1,"accessionNum":"1905.1","title":"Colorful Garden","attribution":"Known Modern"},
               {"objectID":13,"classification":"Painting","beginYear":1920,"endYear":1920,"displayDate":"1920","accessioned":1,"accessionNum":"1920.2","title":"Current Rights","attribution":"Still Copyrighted"}])
            self.csv(d/"objects_constituents.csv",["objectID","constituentID","roleType"],
              [{"objectID":12,"constituentID":1,"roleType":"artist"},{"objectID":13,"constituentID":2,"roleType":"artist"}])
            uuid="36bd94fc-291f-43cb-9fd4-7b391fe3f0e5"
            self.csv(d/"published_images.csv",["depictstmsobjectid","openaccess","viewtype","uuid","iiifURL"],
              [{"depictstmsobjectid":12,"openaccess":1,"viewtype":"primary","uuid":uuid,"iiifURL":"https://api.nga.gov/iiif/"+uuid},
               {"depictstmsobjectid":13,"openaccess":1,"viewtype":"primary","uuid":uuid,"iiifURL":"https://api.nga.gov/iiif/"+uuid}])
            known=(set(),set(),set(),set(),set())
            good,stat=m.select_records(d,known)
            self.assertEqual(len(good),1)
            self.assertEqual(good[0][2],12)
            self.assertGreaterEqual(stat["artist_rights_unverified"],1)
            # Even a public-domain painting may have an individually restricted photo.
            im=(d/"published_images.csv")
            txt=im.read_text().replace(",1,primary",",0,primary")
            im.write_text(txt)
            blocked,_=m.select_records(d,known)
            self.assertEqual(blocked,[])
    def test_untrusted_image_hosts_and_image_ids(self):
        uuid="36bd94fc-291f-43cb-9fd4-7b391fe3f0e5"
        self.assertIn("/full/!480,480/0/default.jpg",m.official_iiif("https://api.nga.gov/iiif/"+uuid))
        for url in ("http://api.nga.gov/iiif/"+uuid,
            "https://api.nga.gov.attacker.net/iiif/"+uuid,
            "https://api.nga.gov/iiif/test"):
            with self.assertRaises(ValueError):m.official_iiif(url)
    def test_record_existing_native_prevents_double_import(self):
        with self.assertRaises(ValueError):m.require(False,"duplicate")
if __name__=="__main__":unittest.main()
