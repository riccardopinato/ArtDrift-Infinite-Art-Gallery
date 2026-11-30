"""Paris Musées: genuine manifest-level CC0 rights, real image and SHA gates."""
import hashlib
from io import BytesIO
import json
from unittest import TestCase
from unittest.mock import patch
from PIL import Image
from artdrift_parismusees_verified_import import (
    LICENCE,convert,cc0_canvas,image_to_webp,list_work_page,source_url
)

MANIFEST="https://apicollections.parismusees.paris.fr/iiif/160008006/manifest"
IMAGE="https://apicollections.parismusees.paris.fr/sites/default/files/styles/4k/collections/atoms/images/PPA/sample.jpg?itok=x"
OBJECT={
 "entityId":"226737","entityBundle":"oeuvre","title":"Soleil couchant sur la Seine à Lavacourt, effet d'hiver",
 "absolutePath":"https://www.parismuseescollections.paris.fr/node/226737",
 "fieldLrefAdlib":160008006,"fieldOeuvreNumInventaire":"PPP439",
 "fieldCartelAuteur":"Monet, Claude",
 "fieldDateProduction":{"startYear":1880,"endYear":None}}
META=[
 {"label":"Auteur","value":["Monet, Claude"]},
 {"label":"Type d'objet","value":"Peinture"},
 {"label":"Numéro d’inventaire","value":"PPP439"},
 {"label":"Institution","value":"Petit Palais, musée des Beaux-arts de la Ville de Paris"},
]
CANVAS={"@id":MANIFEST+"/canvas/001",
        "metadata":[{"label":"Droits","value":"CC0 Paris Musées / Petit Palais"},
                    {"label":"Copyright","value":LICENCE}],
        "images":[{"resource":{"@id":IMAGE}}]}
SAMPLE={"@id":MANIFEST,"label":OBJECT["title"],"metadata":META,
        "sequences":[{"canvases":[CANVAS]}]}

class ParisSourceTests(TestCase):
    def jpeg(self):
        image=Image.new("RGB",(640,430),(111,75,47))
        blob=BytesIO()
        image.save(blob,format="JPEG")
        return blob.getvalue()

    def test_license_belongs_to_single_canvas(self):
        self.assertTrue(cc0_canvas(CANVAS)[0])
        for bad in [
          {"label":"Copyright","value":"https://creativecommons.org/licenses/by-nc/4.0/"},
          {"label":"Copyright","value":""},
          {"label":"Droits","value":"Tous droits réservés"},
        ]:
            c=json.loads(json.dumps(CANVAS))
            c["metadata"]=[bad if x["label"]==bad["label"] else x for x in c["metadata"]]
            self.assertFalse(cc0_canvas(c)[0])

    def test_official_https_file_hosts_and_manifest_only(self):
        self.assertTrue(source_url(IMAGE))
        self.assertTrue(source_url(MANIFEST,manifest=True))
        self.assertFalse(source_url("http://apicollections.parismusees.paris.fr/sites/default/files/a.jpg"))
        self.assertFalse(source_url("https://apicollections.parismusees.paris.fr.evil.test/sites/default/files/x.jpg"))
        self.assertFalse(source_url("https://apicollections.parismusees.paris.fr/iiif/160008006/manifest",manifest=False))

    def test_exact_official_object_and_image_admitted(self):
        jpeg=self.jpeg()
        def fake(url,**kwargs):
            return json.dumps(SAMPLE).encode() if url==MANIFEST else jpeg
        with patch("artdrift_parismusees_verified_import.download",side_effect=fake):
            record,picture,proof=convert(OBJECT)
        self.assertEqual(record["museum_native_id"],"PPP439")
        self.assertEqual(record["rights_license"],"CC0")
        self.assertEqual(record["id"],16000226737)
        self.assertEqual(record["source_identity"],"parismusees:226737:PPP439")
        self.assertEqual(record["museum_source"],"parismusees")
        self.assertEqual(proof["webp_sha256"],hashlib.sha256(picture).hexdigest())
        self.assertTrue(picture[:4]==b"RIFF" and picture[8:12]==b"WEBP")
        self.assertLessEqual(len(picture),32000)

    def test_manifest_not_source_title_or_wrong_inventory_holds(self):
        for changed in [
          dict(SAMPLE,label="Unrelated painting"),
          dict(SAMPLE,metadata=[*META[:2],{"label":"Numéro d’inventaire","value":"WRONG"},META[-1]]),
          dict(SAMPLE,sequences=[{"canvases":[{"@id":MANIFEST+"/canvas/1",
                                              "metadata":[{"label":"Droits","value":"Copyright"}],
                                              "images":[{"resource":{"@id":IMAGE}}]}]}])
        ]:
            with patch("artdrift_parismusees_verified_import.download",
                       return_value=json.dumps(changed).encode()):
                with self.assertRaises(ValueError):
                    convert(OBJECT)

    def test_authenticated_graphql_batch_query_is_strictly_readonly(self):
        def fake(query,token):
            self.assertIn('field:"type",value:"oeuvre"',query)
            self.assertIn('limit:40,offset:80',query)
            self.assertNotIn("mutation",query.lower())
            self.assertNotIn("my-test-secret",query)
            return {"nodeQuery":{"entities":[dict(OBJECT)]}}
        with patch("artdrift_parismusees_verified_import.graphql",side_effect=fake):
            result=list_work_page("my-test-secret",40,80)
        self.assertEqual(result[0]["fieldLrefAdlib"],160008006)
