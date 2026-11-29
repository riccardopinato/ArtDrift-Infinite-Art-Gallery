#!/usr/bin/env python3
"""Read-only network smoke for actual artwork JPEG bytes from official CMA.

Checks 36 spread across three batches and 6 high-definition 'print' assets.
No image bytes are stored in the repository or shipped into the app.
No cloud writes. Fail closed on missing response or non-JPEG header.
"""
import concurrent.futures
import json
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

ROOT = Path(__file__).resolve().parents[1]
NAME = "catalog_fasttrack_cleveland_20261129_%03d.json"
USER_AGENT = "ArtDriftVisualQA/1.0 (+https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery)"

def sample():
    entries = []
    for wave in range(1, 4):
        rows = json.loads((ROOT / "assets/museums" / (NAME % wave)).read_text())
        assert len(rows) == 100
        for offset in range(0, 100, 8):
            art = rows[offset]
            entries.append(("web", art["source_identity"], art["remote_preview_url"]))
        for offset in (10, 55, 90):
            art = rows[offset]
            entries.append(("print", art["source_identity"], art["remote_full_url"]))
    # The source records must be distinct across all three waves.
    assert len({(kind, identity) for kind, identity, _ in entries}) == len(entries)
    return entries

def verify(entry):
    kind, identity, url = entry
    assert url.startswith("https://openaccess-cdn.clevelandart.org/")
    req = Request(url, headers={
        "User-Agent": USER_AGENT,
        "Range": "bytes=0-63",
        "Accept": "image/jpeg",
    })
    for trial in range(2):
        try:
            with urlopen(req, timeout=16) as response:
                if response.status not in (200, 206):
                    raise ValueError(f"status {response.status}")
                first = response.read(64)
                if len(first) < 10 or first[:3] != b"\xff\xd8\xff":
                    raise ValueError("not a real JPEG source")
                content_type = response.headers.get("content-type", "").lower()
                if "jpeg" not in content_type and "jpg" not in content_type:
                    raise ValueError(f"unexpected MIME {content_type}")
                return {"kind": kind, "id": identity, "status": response.status,
                        "content_type": content_type}
        except (URLError, HTTPError, TimeoutError, ValueError) as err:
            if trial:
                return {"kind": kind, "id": identity, "error": str(err)}
            time.sleep(1.0)
    raise AssertionError("unreachable")

def main():
    entries = sample()
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(verify, entries))
    failures = [v for v in results if "error" in v]
    print("CLEVELAND_JPEG_NETWORK_QA", json.dumps({
        "sample_total": len(results),
        "sample_web": sum(v["kind"] == "web" for v in results),
        "sample_hd": sum(v["kind"] == "print" for v in results),
        "passed": len(results) - len(failures), "failures": failures,
    }), flush=True)
    if failures:
        sys.exit(1)

if __name__ == "__main__":
    main()
