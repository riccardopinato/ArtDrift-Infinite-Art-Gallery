#!/usr/bin/env python3
"""FastTrack 2.0 Smithsonian paintings discovery, read-only research gate.

Smithsonian metadata may be CC0 even if corresponding photographs are NOT.
A painting is a CANDIDATE only when specific media's usage is explicitly CC0.
The official API requires a free api.data.gov key, never placed in git.
Run with SMITHSONIAN_API_KEY set as GitHub Actions secret.
"""
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

OUT = Path("data/research/fasttrack2/smithsonian_modern_probe_20261129.json")
BASE = "https://api.si.edu/openaccess/api/v1.0"
QUERIES = ("paintings modern", "American paintings", "abstract art",
           "landscape painting", "colorful painting")
MAX_RESULT_ROWS = 30

def media_rights(media):
    """Fail closed: record-level CC0 does not imply image-level CC0."""
    if not isinstance(media, dict):
        return False
    usage = (media.get("usage") or media.get("rights") or
             media.get("metadata_usage") or media.get("media_usage"))
    return isinstance(usage, dict) and any(
        str(value).strip().upper() in ("CC0", "CC0 1.0", "PUBLIC DOMAIN")
        for value in usage.values()
    ) or isinstance(usage, str) and usage.strip().upper() in (
        "CC0", "CC0 1.0", "PUBLIC DOMAIN")

def normalize(item):
    if not isinstance(item, dict):
        return None
    content = item.get("content") or {}
    detail = content.get("descriptiveNonRepeating") or {}
    media_list = detail.get("online_media") or {}
    candidates = media_list.get("media") or []
    if not isinstance(candidates, list):
        return None
    approved = []
    for media in candidates:
        if not media_rights(media):
            continue
        url = media.get("content") or media.get("thumbnail")
        if isinstance(url, str) and url.startswith("https://"):
            approved.append({"url": url, "license": "CC0"})
    if not approved:
        return None
    identity = item.get("id")
    if not isinstance(identity, str) or not identity:
        return None
    return {"source_identity": "smithsonian:" + identity,
            "official_api_id": identity,
            "image_candidates": approved,
            "publication_status": "RESEARCH_ONLY"}

def search(query, key):
    params = urlencode({"api_key": key, "q": query,
                        "start": 0, "rows": MAX_RESULT_ROWS})
    url = BASE + "/search?" + params
    with urlopen(Request(url, headers={
        "User-Agent": "ArtDrift-FastTrack-2.0",
        "Accept": "application/json",
    }), timeout=25) as response:
        if response.status != 200:
            raise RuntimeError(f"Smithsonian status {response.status}")
        raw = response.read(4_000_001)
    if len(raw) > 4_000_000:
        raise ValueError("Oversized source payload")
    parsed = json.loads(raw)
    return ((parsed.get("response") or {}).get("rows") or [])

def main():
    key = os.getenv("SMITHSONIAN_API_KEY", "").strip()
    if not key:
        print("SMITHSONIAN_NO_KEY: requires user-provided free api.data.gov key; "
              "research lane staged, not falsely marked complete.")
        sys.exit(0)
    discovered = {}
    stats = []
    for query in QUERIES:
        raw = search(query, key)
        valid = 0
        for item in raw:
            row = normalize(item)
            if row:
                discovered[row["source_identity"]] = row
                valid += 1
        stats.append({"query": query, "rows": len(raw), "candidates": valid})
        time.sleep(1.0)
    payload = {
        "schema_version": 1,
        "museum": "Smithsonian Institution",
        "rights_source": "https://www.si.edu/openaccess/devtools",
        "recorded_candidates": len(discovered),
        "status": "RESEARCH_ONLY",
        "scope": "metadata AND individual image explicitly CC0",
        "searches": stats,
        "records": list(discovered.values()),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2)+"\n", encoding="utf-8")
    print("SMITHSONIAN_SOURCE_RESEARCH", json.dumps({
        "candidates": len(discovered), "searches": stats
    }), flush=True)

if __name__ == "__main__":
    main()
