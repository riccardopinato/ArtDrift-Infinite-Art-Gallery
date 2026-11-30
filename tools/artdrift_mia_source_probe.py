#!/usr/bin/env python3
"""Probe the new Minneapolis Institute of Art official image deliverer.

Mia's official CC0 metadata is separate from rights in its actual image.
Probe only a few known official public-domain paintings; never copy images
to the app merely because their object metadata is public domain.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

MIA_GITHUB = "https://raw.githubusercontent.com/artsmia/collection/main/objects"
OFFICIAL_POLICY = "https://new.artsmia.org/copyright-and-image-access"
UA = "ArtDrift-MIA-SourceProbe/1.0 (github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery)"
EXAMPLES = (1218, 1, 100)

def fetch(source: str, *, max_bytes=4_000_000, timeout=16):
    uri = urlsplit(source)
    if uri.scheme != "https" or uri.hostname not in {
        "raw.githubusercontent.com", "api.artsmia.org",
        "images.artsmia.org", "collections.artsmia.org", "search.artsmia.org",
    } or uri.username or uri.password:
        raise ValueError("Source not in official host allowlist")
    req = Request(source, headers={"User-Agent": UA,
           "Accept": "application/json,image/jpeg,image/png,*/*;q=.1"})
    with urlopen(req, timeout=timeout) as response:
        payload = response.read(max_bytes + 1)
        if len(payload) > max_bytes:
            raise ValueError("Response too large")
        return {
            "requested": source, "final_url": response.geturl(),
            "status": response.status,
            "content_type": response.headers.get("Content-Type", ""),
            "bytes_read": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
            "image_magic": (
                "jpeg" if payload.startswith(b"\\xff\\xd8\\xff")
                else "png" if payload.startswith(b"\\x89PNG") else "none"),
        }, payload

def official_row_url(ident):
    if not isinstance(ident, int) or not 1 <= ident <= 999999:
        raise ValueError("Invalid museum-native Mia ID")
    return f"{MIA_GITHUB}/{ident // 1000}/{ident}.json"

def probe():
    rows = []
    for ident in EXAMPLES:
        url = official_row_url(ident)
        try:
            ev, data = fetch(url, max_bytes=200_000)
            obj = json.loads(data)
            row = {k: obj.get(k) for k in (
                "id", "title", "artist", "life_date", "classification",
                "rights_type", "restricted", "image", "image_copyright")}
            rows.append({"kind": "metadata", "evidence": ev, "record": row})
        except Exception as exc:
            rows.append({"kind": "metadata", "requested": url,
                         "error_type": type(exc).__name__,
                         "message": str(exc)[:160]})
    for url in [
        "https://api.artsmia.org/images/1218/small.jpg",
        "https://api.artsmia.org/images/1218/medium.jpg",
        "https://api.artsmia.org/images/1218/large.jpg",
        "https://images.artsmia.org/1218.jpg",
        "https://collections.artsmia.org/art/1218",
    ]:
        try:
            ev, _ = fetch(url)
            rows.append({"kind": "image_delivery", "evidence": ev,
                         "effective_host": urlsplit(ev["final_url"]).hostname})
        except Exception as exc:
            rows.append({"kind": "image_delivery", "requested": url,
                         "error_type": type(exc).__name__,
                         "message": str(exc)[:180]})
    return {"schema": "artdrift.mia.source_probe.v1",
            "checked_utc": datetime.now(timezone.utc).isoformat(),
            "source": "artsmia/collection (museum-operated CC0 metadata repo)",
            "image_policy": OFFICIAL_POLICY,
            "actual_app_artworks_added": 0,
            "results": rows}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    opt = parser.parse_args()
    result = probe()
    opt.out.parent.mkdir(parents=True,exist_ok=True)
    opt.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    for x in result["results"]:
        ev=x.get("evidence",{})
        print("MIA_SOURCE_PROBE", x["kind"],
              ev.get("requested",x.get("requested", "")),
              ev.get("status",x.get("error_type")),
              ev.get("content_type",""),
              ev.get("image_magic",""),
              x.get("effective_host",""),
              flush=True)
    print("MIA_IMAGE_PUBLICATION_NOT_ATTEMPTED")

if __name__=="__main__":
    main()
