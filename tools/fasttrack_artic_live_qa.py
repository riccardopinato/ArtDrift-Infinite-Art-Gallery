#!/usr/bin/env python3
"""Read-only sample check of actual official AIC IIIF painting JPEGs.

Museum asks hotlink-first and conservative request rates. This accesses
only ten 400px previews, sequentially with >= 1 second delay; downloads
are ephemeral and are never committed. Fail closed on HTTP/format issues.
"""
import json
import sys
import time
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "assets/museums/catalog_fasttrack_aic_20261129_004.json"
HOST = "https://www.artic.edu/iiif/2/"

def main():
    rows = json.loads(PACK.read_text())
    assert len(rows) == 100
    selected = [rows[i] for i in range(0, 100, 10)]
    checked = []
    failures = []
    for row in selected:
        url = row["remote_preview_url"]
        if not url.startswith(HOST) or not url.endswith("/full/400,/0/default.jpg"):
            failures.append({"id": row["id"], "reason": "untrusted IIIF"})
            continue
        try:
            request = Request(url, headers={
                "User-Agent": "ArtDriftImageQA/2.0",
                "Accept": "image/jpeg",
            })
            with urlopen(request, timeout=22) as response:
                prefix = response.read(64)
                if response.status != 200 or prefix[:3] != b"\xff\xd8\xff":
                    raise ValueError(f"status or image type {response.status}")
            checked.append(row["id"])
        except (URLError, HTTPError, TimeoutError, ValueError) as err:
            failures.append({"id": row["id"], "reason": str(err)})
        time.sleep(1.05)
    print("AIC_IIIF_10_IMAGE_QA", json.dumps({
        "tested": len(selected), "passed": len(checked),
        "failed": len(failures), "failures": failures,
    }), flush=True)
    if failures:
        sys.exit(1)

if __name__ == "__main__":
    main()
