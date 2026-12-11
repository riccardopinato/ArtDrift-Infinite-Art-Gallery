"""Never let the Paris Musées API token enter logs or public files."""
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from artdrift_parismusees_probe import graphql,run,URL

class ParisMuseesProbeTests(unittest.TestCase):
    def test_graphql_uses_auth_header_without_persisting_credential(self):
        secret="test-secret-only-in-request-header-1234567"
        def response(req, timeout):
            self.assertEqual(req.headers["Auth-token"],secret)
            self.assertEqual(req.get_full_url(),URL)
            self.assertEqual(json.loads(req.data)["query"],"query{hello}")
            class R:
                status=200
                def geturl(self): return URL
                def read(self,n): return b'{"data":{"hello":"world"}}'
                def __enter__(self): return self
                def __exit__(self,*args): return False
            return R()
        self.assertEqual(graphql("query{hello}",secret,response)["hello"],"world")
    def test_http_failure_does_not_expose_token_or_server_body(self):
        secret="test-secret-only-in-request-header-1234567"
        def fail(req,timeout):
            raise HTTPError(URL,403,secret,{},io.BytesIO(secret.encode()))
        with self.assertRaises(RuntimeError) as cm:
            graphql("query{hello}",secret,fail)
        self.assertNotIn(secret,str(cm.exception))
    def test_exception_message_cannot_be_written_to_artifact(self):
        secret="testsecret-123456789012345678901234"
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"report.json"
            with patch.dict(os.environ,{"PARIS_MUSEES_API_KEY":secret+"\\n"}):
                with patch("artdrift_parismusees_probe.graphql",
                           side_effect=ValueError("Invalid header value "+secret)):
                    self.assertFalse(run(path))
            output=path.read_text()
            self.assertNotIn(secret,output)
            self.assertEqual(json.loads(output)["diagnostic_type"],"ValueError")

    def test_no_secret_is_a_report_only_and_not_published(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"report.json"
            with patch.dict(os.environ,{},clear=True):
                ok=run(path)
            self.assertFalse(ok)
            report=json.loads(path.read_text())
            self.assertEqual(report["status"],"HOLD_MISSING_GITHUB_ACTIONS_SECRET")
            self.assertEqual(report["app_artworks_added"],0)
            self.assertEqual(report["image_downloads"],0)

if __name__=="__main__":
    unittest.main()
