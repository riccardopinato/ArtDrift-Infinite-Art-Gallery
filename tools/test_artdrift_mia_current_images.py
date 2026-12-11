"""Only museum-domain images, no external mirrors, no fabricated acquisitions."""
import unittest
import artdrift_mia_current_images as m

class MiaCurrentTests(unittest.TestCase):
    def test_extract_real_html_image_elements_only_on_official_domains(self):
        body='''<meta property="og:image" content="https://images.artsmia.org/1218.jpg">
        <img src="/images/another.jpg">
        <img src="https://other.invalid/example.jpg">'''
        self.assertEqual(m.candidates("https://collections.artsmia.org/art/1218",body),
          ["https://images.artsmia.org/1218.jpg",
           "https://collections.artsmia.org/images/another.jpg"])
    def test_no_untrusted_web_resources(self):
        for url in ("http://images.artsmia.org/a.jpg",
           "https://images.artsmia.org.attacker.invalid/a.jpg",
           "https://evil@images.artsmia.org/a.jpg"):
            self.assertFalse(m.safe(url))
            with self.assertRaises(ValueError):
                m.fetch(url)

if __name__=="__main__":
    unittest.main()
