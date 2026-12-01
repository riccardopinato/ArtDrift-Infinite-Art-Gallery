"""Paris Musées diagnosis is read-only and never records API tokens."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from artdrift_parismusees_transport_diagnostic import (
    http_status, diagnose, API, SITE
)

class ParisMuseesTransportTests(unittest.TestCase):
    def test_only_exact_official_hosts_allowed(self):
        for url in ("https://attacker.example/graphql",
                    "https://apicollections.parismusees.paris.fr.evil.test/graphql"):
            with self.assertRaises(ValueError):
                http_status(url)

    def test_post_has_auth_header_not_url_or_body(self):
        token="test-token-id-12345678901234567"
        def inspect(req, timeout):
            self.assertEqual(req.get_full_url(),API)
            self.assertEqual(req.headers.get("Auth-token"),token)
            self.assertEqual(json.loads(req.data),{"query":"{__typename}"})
            class Response:
                status=200
                def geturl(self): return API
                def __enter__(self): return self
                def __exit__(self,*args): return False
            return Response()
        self.assertEqual(http_status(API,"POST",token,opener=inspect),200)

    def test_no_secret_exposed_on_403(self):
        token="test-token-id-12345678901234567"
        with tempfile.TemporaryDirectory() as d:
            output=Path(d)/"report.json"
            with patch.dict(os.environ,{"PARIS_MUSEES_API_KEY":token}):
                with patch("artdrift_parismusees_transport_diagnostic.http_status",
                           return_value=403):
                    status=diagnose(output)
            self.assertEqual(status,"HOLD_PUBLIC_AND_AUTH_REQUESTS_BLOCKED_403")
            self.assertNotIn(token,output.read_text())
            self.assertTrue(all(v==403 for v in
                  json.loads(output.read_text())["request_status"].values()))

if __name__=="__main__":
    unittest.main()
