import unittest
import importlib.util
from unittest.mock import patch
import artdrift_fasttrack43_modern as m
class FakeResponse:
    def __init__(self,body,url):self._body=body;self._url=url;self.status=200
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def geturl(self):return self._url
    def read(self,n):return self._body
@unittest.skipUnless(importlib.util.find_spec('bs4') is not None, 'optional bs4 used only in live Paris importer')
class ParisModernCrosswalkTests(unittest.TestCase):
    url="https://www.parismuseescollections.paris.fr/en/node/205906"
    def mocknode(self):return {"entityId":"205906","title":"Le modèle","absolutePath":self.url,"fieldOeuvreNumInventaire":"AMVP 1664"}
    def page(self,inv="AMVP 1664",title="Le modèle",author="Dufy, Raoul",death="1953"):
        return ('<html><h1>'+title+'</h1><p>Auteur(s):</p><p><a>'+author+'</a> (Le Havre, 1877 - Forcalquier, '+death+')</p>'
                '<p>Numéro d’inventaire:</p><p>'+inv+'</p></html>').encode()*13
    def runpage(self,body,node=None):
        n=node or self.mocknode()
        with patch.object(m,"urlopen",return_value=FakeResponse(body,self.url)):
            return m.modern_paris_public_artist(n)
    def test_exact_official_artist_and_inventory_and_death(self):
        artist,ev=self.runpage(self.page());self.assertEqual(artist,"Dufy, Raoul")
        self.assertEqual(ev["artist_death_year"],1953)
        self.assertEqual(ev["public_page_inventory"],"AMVP 1664")
    def test_no_invented_rights_or_wrong_object(self):
        for body in (self.page(inv="WRONG"),self.page(title="Another painting"),self.page(death="1963")):
            with self.assertRaises(ValueError):self.runpage(body)
    def test_disallow_offsite_page(self):
        bad=self.mocknode();bad["absolutePath"]="https://example.com/node/205906"
        with self.assertRaises(ValueError):self.runpage(self.page(),bad)
