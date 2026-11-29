#!/usr/bin/env python3
"""FastTrack 2.0 NGA modern-painting research: two public OPEN DATA CSVs.

NGA differentiates free open-access source images (published_images.openaccess=1)
from fair-use-only thumbnails (openaccess=0). Never accept the latter.
Always join image depictsTMSObjectID to objects.objectid and dedupe.
No publication, no app code, no copies of source photographs.
"""
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/research/fasttrack2/nga_modern_candidates_20261129.json"
REMOTE = "https://raw.githubusercontent.com/NationalGalleryOfArt/opendata/main/data/"
FILES = ("objects.csv", "published_images.csv")
MAX_ARTISTS = 6
SAMPLE_SIZE = 100

def official_iiif(url):
    if not isinstance(url,str) or not url:
        return False
    try:
        p = urlsplit(url)
        return p.scheme == "https" and p.hostname == "api.nga.gov" and \
            not p.username and not p.password and not p.fragment
    except ValueError:
        return False

def rows(filename):
    if filename not in FILES:
        raise ValueError("unapproved source")
    url = REMOTE + filename
    with urlopen(Request(url, headers={"User-Agent": "ArtDriftOpenAccessResearch/2.0"}),
                 timeout=60) as response:
        if response.status != 200:
            raise RuntimeError(f"source unavailable {filename}")
        text = io.TextIOWrapper(response, encoding="utf-8-sig", newline="")
        yield from csv.DictReader(text)

def as_year(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0

def existing():
    present = set()
    for path in [
        "assets/gallery/catalog.json",
        "assets/museums/catalog.json",
        "assets/museums/catalog_global.json",
        "assets/museums/catalog_nga_openaccess_20261127.json",
    ]:
        real = ROOT / path
        if not real.is_file():
            raise FileNotFoundError(path)
        for obj in json.loads(real.read_text(encoding="utf-8")):
            if obj.get("museum_source") == "nga":
                identity = obj.get("museum_native_id")
                if identity is not None and str(identity).isdigit():
                    present.add(int(identity))
    return present

def painting(obj):
    classification = (obj.get("classification") or "").lower()
    browser = (obj.get("visualbrowserclassification") or "").lower()
    year = as_year(obj.get("endyear"))
    return (("painting" in classification or "painting" in browser)
            and 1850 <= year <= 2026)

def normalize(obj,image):
    oid = as_year(obj.get("objectid"))
    uuid = (image.get("uuid") or "").lower()
    if oid <= 0 or as_year(image.get("depictstmsobjectid")) != oid:
        return None
    if str(image.get("openaccess")).strip() != "1":
        return None
    if not painting(obj) or (image.get("viewtype") or "").lower() != "primary":
        return None
    iiif = image.get("iiifurl") or ""
    if not official_iiif(iiif):
        return None
    width = as_year(image.get("width"))
    height = as_year(image.get("height"))
    if width < 800 or height < 300 or max(width,height) < 1400:
        return None
    title = (obj.get("title") or "").strip()[:250]
    artist = (obj.get("attribution") or "").strip()[:160]
    if not title or not artist:
        return None
    base = iiif.rstrip("/")
    return {
        "source_identity": f"nga:{oid}",
        "museum_native_id": str(oid),
        "museum_source": "nga",
        "title": title, "artist_title": artist,
        "date_display": (obj.get("displaydate") or "")[:70],
        "period_sort_year": as_year(obj.get("endyear")),
        "artwork_type_title": "Painting",
        "medium_display": (obj.get("medium") or "")[:160],
        "image_id": uuid,
        "thumbnail": {"width": width, "height": height},
        "remote_preview_url": base + "/full/!600,600/0/default.jpg",
        "remote_full_url": base + "/full/!1600,1600/0/default.jpg",
        "remote_museum_url":
            f"https://www.nga.gov/collection/art-object-page.{oid}.html",
        "rights_evidence_url":
            "https://www.nga.gov/artworks/free-images-and-open-access",
        "source_rights_flag": "published_images.openaccess=1",
        "rights_license": "CC0 1.0",
        "is_public_domain": True,
        "publication_status": "RESEARCH_ONLY",
    }

def main():
    prior = existing()
    paintings = {}
    stats = Counter()
    object_columns = []
    for o in rows("objects.csv"):
        stats["objects_read"] += 1
        if not object_columns: object_columns = list(o.keys())
        if painting(o):
            stats["modern_paintings"] += 1
            paintings[as_year(o.get("objectid"))] = o
    candidate_images = {}
    image_columns = []
    for image in rows("published_images.csv"):
        stats["images_read"] += 1
        if not image_columns: image_columns = list(image.keys())
        id_ = as_year(image.get("depictstmsobjectid"))
        if str(image.get("openaccess")).strip() == "1":
            stats["openaccess_image_rows"] += 1
        if id_ > 0: stats["image_has_valid_object_reference"] += 1
        if id_ in paintings: stats["matched_modern_image_rows"] += 1
        if id_ in prior:
            stats["existing_nga"] += 1
            continue
        if id_ not in paintings:
            continue
        if str(image.get("openaccess")).strip() != "1":
            stats["fair_use_rejected"] += 1
            continue
        item = normalize(paintings[id_], image)
        if item and id_ not in candidate_images:
            candidate_images[id_] = item
    by_artist = Counter()
    selected = []
    # Fast Track 2.0 editorial priority: real post-war and 20th-century
    # paintings first. 1850–1899 only backfills if licensed modern sources
    # are insufficient. Do not select the earliest 100 by accident.
    for item in sorted(candidate_images.values(),
                       key=lambda x: (-x["period_sort_year"], x["source_identity"])):
        artist = item["artist_title"].lower()
        if by_artist[artist] >= MAX_ARTISTS:
            continue
        by_artist[artist] += 1
        selected.append(item)
        if len(selected) == SAMPLE_SIZE:
            break
    payload = {
        "schema_version": 1,
        "source_dataset": "NationalGalleryOfArt/opendata",
        "rights_policy": "https://www.nga.gov/artworks/free-images-and-open-access",
        "release_status": "RESEARCH_ONLY",
        "target": SAMPLE_SIZE,
        "selected": len(selected),
        "stats": dict(stats),
        "images_rights_eligible": len(candidate_images),
        "ids_sha256": hashlib.sha256(
            ",".join(x["source_identity"] for x in selected)
            .encode("ascii")).hexdigest(),
        "records": selected,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2)+"\n")
    packed = json.dumps(payload, separators=(",", ":"), ensure_ascii=True)
    for index, start in enumerate(range(0, len(packed), 8000)):
        print(f"ARTDRIFT_NGA_CANDIDATE_CHUNK:{index:05}:{packed[start:start+8000]}",
              flush=True)
    print("FASTTRACK_NGA_RESEARCH_RESULT", json.dumps({
        "selected": len(selected), "eligible": len(candidate_images),
        "stats": dict(stats), "artists": len(by_artist),
        "object_columns": object_columns,
        "image_columns": image_columns
    }), flush=True)

if __name__ == "__main__":
    main()
