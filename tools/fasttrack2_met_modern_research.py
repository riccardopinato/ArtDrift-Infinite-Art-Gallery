#!/usr/bin/env python3
"""Fast Track 2.0 — modern MET painting discovery from the official API.

Source: collectionapi.metmuseum.org/public/collection/v1
Rights: isPublicDomain == true AND official primaryImage JPEG.
Only stages candidates; no image downloads, Cloudflare writes or auto merge.
Public-domain work threshold and individual image permission are both gated.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import re
import time
from collections import Counter
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

ROOT = Path(__file__).resolve().parents[1]
API = "https://collectionapi.metmuseum.org/public/collection/v1"
PACK = ROOT / "data/research/fasttrack2/met_modern_candidates_20261129.json"
TARGET = 100
MIN_YEAR = 1850
MAX_YEAR = 2026
LIMIT_ARTIST = 6
TERMS = (
    "impressionism", "post impressionism", "modern painting",
    "landscape", "seascape", "abstract", "cubism", "expressionism",
    "still life", "flowers", "garden", "monet", "van gogh",
    "cezanne", "gauguin", "seurat", "american art", "japanese painting",
    "color", "painted portrait", "painting",
)
UA = "ArtDrift-MuseumSourceResearch/2.0"

def fetch_json(url, attempts=2):
    for trial in range(attempts):
        try:
            with urlopen(Request(url, headers={
                "User-Agent": UA, "Accept": "application/json",
            }), timeout=18) as response:
                if response.status != 200:
                    raise RuntimeError(f"status {response.status}")
                raw = response.read(3_000_001)
            if len(raw) > 3_000_000:
                raise ValueError("oversized source")
            return json.loads(raw)
        except (URLError, HTTPError, TimeoutError) as error:
            if trial + 1 == attempts:
                raise RuntimeError(f"MET upstream unavailable: {url}") from error
            time.sleep(1.5)
    raise RuntimeError("unreachable")

def official_image(url):
    if not isinstance(url, str):
        return False
    try:
        p = urlsplit(url)
        return (p.scheme == "https" and
                p.hostname == "images.metmuseum.org" and
                not p.username and not p.password and
                p.port in (None, 443) and
                p.path.lower().endswith((".jpg", ".jpeg")) and
                not p.fragment)
    except ValueError:
        return False

def existing():
    files = [
        ROOT / "assets/gallery/catalog.json",
        ROOT / "assets/museums/catalog.json",
        ROOT / "assets/museums/catalog_global.json",
        ROOT / "assets/museums/catalog_fasttrack_cleveland_20261129_001.json",
        ROOT / "assets/museums/catalog_fasttrack_cleveland_20261129_002.json",
        ROOT / "assets/museums/catalog_fasttrack_cleveland_20261129_003.json",
    ]
    present = set()
    for path in files:
        if not path.is_file():
            raise FileNotFoundError(path)
        rows = json.loads(path.read_text(encoding="utf-8"))
        for row in rows:
            if row.get("museum_source") == "met":
                native = row.get("museum_native_id")
                if native and str(native).isdigit():
                    present.add(int(native))
    return present

def normalize(obj):
    if not isinstance(obj, dict):
        return None, "malformed"
    oid = obj.get("objectID")
    if not isinstance(oid, int) or oid <= 0:
        return None, "identity"
    if obj.get("isPublicDomain") is not True:
        return None, "not_pd"
    classification = str(obj.get("classification") or "").lower()
    object_name = str(obj.get("objectName") or "").lower()
    if "painting" not in classification and "painting" not in object_name:
        return None, "not_painting"
    year = obj.get("objectEndDate") or obj.get("objectBeginDate")
    if not isinstance(year, int) or year < MIN_YEAR or year > MAX_YEAR:
        return None, "date"
    title = str(obj.get("title") or "").strip()[:240]
    artist = str(obj.get("artistDisplayName") or "").strip()[:160]
    if not title or not artist:
        return None, "metadata"
    preview = obj.get("primaryImageSmall") or ""
    original = obj.get("primaryImage") or ""
    if not (official_image(preview) and official_image(original)):
        return None, "no_official_image"
    return {
        "source_identity": f"met:{oid}",
        "museum_native_id": str(oid),
        "museum_source": "met",
        "museum_name": "The Metropolitan Museum of Art",
        "title": title,
        "artist_title": artist,
        "date_display": str(obj.get("objectDate") or "")[:70],
        "period_sort_year": year,
        "artwork_type_title": "Painting",
        "medium_display": str(obj.get("medium") or "")[:140],
        "remote_preview_url": preview,
        "remote_full_url": original,
        "remote_museum_url": f"https://www.metmuseum.org/art/collection/search/{oid}",
        "rights_evidence_url": API + f"/objects/{oid}",
        "rights_license": "CC0",
        "source_rights_flag": "isPublicDomain=true",
        "image_id": "",
        "is_public_domain": True,
        "image_attribution": (artist + ", " + title +
                              " — The Metropolitan Museum of Art"),
        "publication_status": "RESEARCH_ONLY",
    }, None

def collect():
    present = existing()
    seen = set()
    sources = []
    per_lane = []
    # Official search returns IDs, not paintings; individual detail is the
    # only reliable source of year, rights, object classification and image.
    for term in TERMS:
        url = "https://collectionapi.metmuseum.org/public/collection/v1.1/search?" + urlencode({
            "q": term, "hasImages": "true",
            "dateBegin": 1850, "dateEnd": 2026,
            "limit": 200, "offset": 0,
        })
        result = fetch_json(url)
        ids = result.get("objectIDs") or []
        if not isinstance(ids, list):
            raise ValueError("Invalid MET search response")
        accepted = 0
        for oid in ids[:150]:
            if isinstance(oid, int) and oid not in present and oid not in seen:
                seen.add(oid)
                sources.append(oid)
                accepted += 1
        per_lane.append({"term": term, "returned": len(ids),
                         "new_ids": accepted})
    sources = sources[:450]
    rejection = Counter()
    accepted = []
    per_artist = Counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        future_map = {pool.submit(
            fetch_json, API + f"/objects/{oid}"): oid for oid in sources}
        for future in concurrent.futures.as_completed(future_map):
            oid = future_map[future]
            try:
                raw = future.result()
            except Exception:
                rejection["upstream"] += 1
                continue
            row, reason = normalize(raw)
            if reason:
                rejection[reason] += 1
                continue
            artist = row["artist_title"].lower()
            if per_artist[artist] >= LIMIT_ARTIST:
                rejection["artist_cap"] += 1
                continue
            per_artist[artist] += 1
            accepted.append(row)
    accepted.sort(key=lambda x: (x["period_sort_year"], x["source_identity"]))
    selected = accepted[:TARGET]
    payload = {
        "schema_version": 1,
        "source_api": API,
        "rights_policy": "https://www.metmuseum.org/hubs/open-access",
        "status": "RESEARCH_ONLY",
        "target": TARGET,
        "selected": len(selected),
        "examined_detail_ids": len(sources),
        "rejections": dict(rejection),
        "search_lanes": per_lane,
        "ids_sha256": hashlib.sha256(
            ",".join(x["source_identity"] for x in selected)
            .encode("ascii")).hexdigest(),
        "records": selected,
    }
    PACK.parent.mkdir(parents=True, exist_ok=True)
    PACK.write_text(json.dumps(payload, indent=2)+"\n", encoding="utf-8")
    print("FASTTRACK_MET_RESEARCH_RESULT", json.dumps({
        "selected": len(selected),
        "examined": len(sources),
        "rejections": dict(rejection),
        "distinct_artists": len({x["artist_title"] for x in selected}),
    }), flush=True)

def validate():
    data = json.loads(PACK.read_text(encoding="utf-8"))
    rows = data["records"]
    if data["status"] != "RESEARCH_ONLY" or len(rows) != data["selected"]:
        raise ValueError("Research status/count invalid")
    seen = set()
    for row in rows:
        native = int(row["museum_native_id"])
        if row["source_identity"] != f"met:{native}" or \
           row["is_public_domain"] is not True or \
           row["rights_license"] != "CC0" or \
           row["artwork_type_title"] != "Painting" or \
           not 1850 <= row["period_sort_year"] <= 2026 or \
           not official_image(row["remote_preview_url"]) or \
           not official_image(row["remote_full_url"]):
            raise ValueError("Invalid MET candidate rights/image")
        if native in seen or native in existing():
            raise ValueError("MET duplicate")
        seen.add(native)
    print("FASTTRACK_MET_RESEARCH_QA_PASS", len(rows))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--verify", action="store_true")
    opt = parser.parse_args()
    if opt.collect:
        collect()
    elif opt.verify:
        validate()
    else:
        parser.error("--collect or --verify")
