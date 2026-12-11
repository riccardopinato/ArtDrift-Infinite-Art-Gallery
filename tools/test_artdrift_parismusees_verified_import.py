"""Authoritative Paris Musées GraphQL per-image CC0 gate plus actual bitmap SHA tests."""
from io import BytesIO
import hashlib
import unittest
from unittest.mock import patch
from PIL import Image
from artdrift_parismusees_verified_import import (
    LICENCE, convert, cc0_rights, official_cc0_media, image_to_webp,
    list_work_page, source_url
)

IMAGE=("https://www.parismuseescollections.paris.fr/"
       "sites/default/files/collections/images/PPA/sample.jpg")
MANIFEST="https://apicollections.parismusees.paris.fr/iiif/160008006/manifest"
RIGHTS="CC0 Paris Musées / Petit Palais, musée des Beaux-Arts de la Ville de Paris"
OBJECT={
 "entityId":"226737","entityBundle":"oeuvre",
 "title":"Soleil couchant sur la Seine à Lavacourt, effet d'hiver",
 "absolutePath":"https://parismuseescollections.paris.fr/node/226737",
 "fieldLrefAdlib":160008006,"fieldOeuvreNumInventaire":"PPP439",
 "fieldCartelAuteur":"Monet, Claude",
 "fieldMusee":{"entity":{"name":"Petit Palais, musée des Beaux-arts de la Ville de Paris"}},
 "fieldOeuvreTypesObjet":[{"entity":{"name":"Peinture"}}],
 "fieldVisuels":[{"entity":{"fieldImageLibre":True,
                              "fieldImageDroits":RIGHTS,"publicUrl":IMAGE,
                              "vignette":None}}],
 "fieldDateProduction":{"startYear":1880,"endYear":None}}
class ParisSourceTests(unittest.TestCase):
    def jpeg(self):
        image=Image.new("RGB",(640,430),(111,75,47))
        blob=BytesIO()
        image.save(blob,format="JPEG")
        return blob.getvalue()

    def test_license_belongs_to_single_official_image(self):
        self.assertTrue(cc0_rights(RIGHTS))
        self.assertEqual(len(official_cc0_media(OBJECT)),1)
        for rights,libre,url in [
          ("Tous droits réservés",True,IMAGE),
          ("CC0 Paris Musées / Unregistered museum",True,IMAGE),
          (RIGHTS,False,IMAGE),
          (RIGHTS,True,"https://attacker.example/sites/default/files/a.jpg"),
          (RIGHTS,True,"http://www.parismuseescollections.paris.fr/sites/default/files/a.jpg")
        ]:
            modified=dict(OBJECT,fieldVisuels=[{"entity":{
                "fieldImageLibre":libre,"fieldImageDroits":rights,"publicUrl":url}}])
            self.assertEqual(official_cc0_media(modified),[])

    def test_official_https_file_hosts_and_manifest_only(self):
        self.assertTrue(source_url(IMAGE))
        self.assertTrue(source_url(MANIFEST,manifest=True))
        self.assertFalse(source_url("http://apicollections.parismusees.paris.fr/sites/default/files/a.jpg"))
        self.assertFalse(source_url("https://apicollections.parismusees.paris.fr.evil.test/sites/default/files/x.jpg"))
        self.assertFalse(source_url(MANIFEST,manifest=False))

    def test_exact_official_image_admitted(self):
        jpeg=self.jpeg()
        with patch("artdrift_parismusees_verified_import.download",return_value=jpeg):
            record,picture,proof=convert(OBJECT)
        self.assertEqual(record["museum_native_id"],"PPP439")
        self.assertEqual(record["rights_license"],"CC0")
        self.assertEqual(record["id"],16000226737)
        self.assertEqual(record["source_identity"],"parismusees:226737:PPP439")
        self.assertEqual(record["remote_full_url"],IMAGE)
        self.assertEqual(proof["verified_media_field_image_libre"],True)
        self.assertEqual(proof["verified_media_field_image_droits"],RIGHTS)
        self.assertEqual(proof["webp_sha256"],hashlib.sha256(picture).hexdigest())
        self.assertTrue(picture[:4]==b"RIFF" and picture[8:12]==b"WEBP")
        self.assertLessEqual(len(picture),32000)

    def test_nonpainting_or_noncc0_image_or_missing_metadata_holds(self):
        examples=[
          dict(OBJECT,fieldOeuvreTypesObjet=[{"entity":{"name":"Dessin"}}]),
          dict(OBJECT,fieldVisuels=[{"entity":{"fieldImageLibre":False,
                               "fieldImageDroits":RIGHTS,"publicUrl":IMAGE}}]),
          dict(OBJECT,fieldOeuvreNumInventaire=""),
          dict(OBJECT,fieldMusee={"entity":{"name":""}}),
          dict(OBJECT,fieldDateProduction={"startYear":1975}),
        ]
        for ex in examples:
            with patch("artdrift_parismusees_verified_import.download",
                       return_value=self.jpeg()):
                with self.assertRaises(ValueError):
                    convert(ex)

    def test_authenticated_graphql_search_filters_to_image_free_only(self):
        def fake(query,token):
            self.assertIn('field:"type",value:["oeuvre"]',query)
            self.assertIn('field_visuels.entity.field_image_libre',query)
            self.assertIn('limit:40,offset:80',query)
            self.assertNotIn("mutation",query.lower())
            self.assertNotIn("my-test-secret",query)
            return {"nodeQuery":{"entities":[dict(OBJECT)]}}
        with patch("artdrift_parismusees_verified_import.graphql",side_effect=fake):
            result=list_work_page("my-test-secret",40,80)
        self.assertEqual(result[0]["fieldLrefAdlib"],160008006)

if __name__=="__main__":
    unittest.main()
