#!/usr/bin/env python3
"""Fast Track 2.0 wave 4: 100 NEW Art Institute of Chicago PD paintings.

Rights: every record must explicitly have is_public_domain=true, verified
official image_id and IIIF endpoint. Metadata CC0 alone is never accepted
as proof for images. Use official API, HTTPS, no local image downloads.
The 300 Cleveland paintings and pre-existing AIC IDs are immutable.
"""
import argparse
import concurrent.futures
import hashlib
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

import artdrift_fasttrack2_cleveland as core

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets/museums/catalog_fasttrack_aic_20261129_004.json"
LEDGER = ROOT / "data/fasttrack2/aic_20261129_wave4_manifest.json"
API = "https://api.artic.edu/api/v1/artworks"
BASE = "https://www.artic.edu/iiif/2/"
FIELDS = ",".join((
    "id", "title", "image_id", "is_public_domain", "artwork_type_title",
    "artist_title", "artist_display", "date_display", "thumbnail",
    "medium_display", "place_of_origin", "credit_line", "copyright_notice",
    "dimensions", "classification_title",
))
UUID = re.compile(r"^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$", re.I)
TARGET = 100
# Museum recommends filtering is_public_domain; multiple independent search
# terms reduce duplicates and rescue the batch when some lanes are sparse.
TERMS = (
    "painting", "landscape", "portrait", "impressionism", "flowers",
    "garden", "still life", "village", "woman", "nature", "city",
    "abstract", "modern", "sky", "forest", "summer", "winter",
    "sea", "river", "trees", "fruit", "flowers and vase",
    "mountain", "figurative", "color", "animal",
)
LANES = [(f"{term.replace(' ', '_')}_{page}", term, page)
         for term in TERMS for page in (1, 2)]
# Avoid more than 60 AIC requests/minute per their public documentation.
REQUEST_INTERVAL_SEC = 1.15
MAX_BYTES = 7_000_000

def fetch_lane(lane):
    name, term, page = lane
    params = {
        "q": term,
        "query[term][is_public_domain]": "true",
        "limit": 100,
        "page": page,
        "fields": FIELDS,
    }
    url = API + "/search?" + urlencode(params)
    req = Request(url, headers={
        "User-Agent": "ArtDrift-PD-Curation/2.0",
        "Accept": "application/json",
    })
    for trial in range(3):
        try:
            with urlopen(req, timeout=25) as response:
                if response.status != 200:
                    raise RuntimeError(f"AIC HTTP {response.status}")
                raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError("AIC oversized source result")
            data = json.loads(raw)
            if not isinstance(data, dict) or not isinstance(data.get("data"), list):
                raise ValueError("Invalid AIC schema")
            return name, data["data"], url
        except (URLError, HTTPError, TimeoutError) as error:
            if trial == 2:
                raise RuntimeError(f"AIC {name} unreachable: {error}") from error
            time.sleep(2 * (trial + 1))

def normalize(raw):
    if not isinstance(raw, dict):
        return None, "malformed"
    identity = raw.get("id")
    if not isinstance(identity, int) or identity <= 0:
        return None, "identity"
    if raw.get("is_public_domain") is not True:
        return None, "rights"
    if core.clean(raw.get("artwork_type_title")).lower() != "painting":
        return None, "not_painting"
    image_id = raw.get("image_id")
    if not isinstance(image_id, str) or not UUID.fullmatch(image_id):
        return None, "missing_image"
    notice = core.clean(raw.get("copyright_notice"), 256)
    if "©" in notice or "copyright" in notice.lower():
        return None, "copyright_notice"
    title = core.clean(raw.get("title"), 240)
    artist = core.clean(raw.get("artist_title") or raw.get("artist_display"), 150)
    if not title or not artist:
        return None, "metadata"
    thumb = raw.get("thumbnail")
    if not isinstance(thumb, dict):
        return None, "missing_dims"
    width = core.int_in_range(thumb.get("width"), 1, 40000)
    height = core.int_in_range(thumb.get("height"), 1, 40000)
    if max(width, height) < 1200 or min(width, height) < 250:
        return None, "quality"
    if max(width / height, height / width) > 5.2:
        return None, "extreme"
    image_id = image_id.lower()
    preview = BASE + image_id + "/full/400,/0/default.jpg"
    hd = BASE + image_id + "/full/1686,/0/default.jpg"
    if not core.valid_https(preview, {"www.artic.edu"}, ".jpg") or \
       not core.valid_https(hd, {"www.artic.edu"}, ".jpg"):
        return None, "unsafe_url"
    return {
        "id": identity, "museum_source": "aic",
        "museum_native_id": str(identity),
        "source_identity": "aic:" + str(identity),
        "museum_name": "Art Institute of Chicago",
        "title": title, "artist_title": artist,
        "date_display": core.clean(raw.get("date_display"), 70),
        "image_id": image_id, "is_public_domain": True,
        "artwork_type_title": "Painting",
        "medium_display": core.clean(raw.get("medium_display"), 150),
        "place_of_origin": core.clean(raw.get("place_of_origin"), 100),
        "credit_line": core.clean(raw.get("credit_line"), 240),
        "thumbnail": {"width": width, "height": height},
        "rights_license": "Public Domain",
        "rights_evidence_url": API + "/" + str(identity),
        "image_license_url": "https://www.artic.edu/terms",
        "remote_preview_url": preview,
        "remote_full_url": hd,
        "remote_museum_url": "https://www.artic.edu/artworks/" + str(identity),
        "image_creator": "Art Institute of Chicago",
        "image_attribution": artist + ", " + title + " — Art Institute of Chicago",
    }, None

def gather():
    previously = core.existing_ids(ROOT, include_fasttrack=True)
    if len(previously) < 4700:
        raise ValueError("Missing prior 300 source IDs")
    # We run two concurrent fetches with inter-request delays and a further
    # small sleep per completion. Bounded by ~55 requests/minute.
    rows = []
    rejected = Counter()
    seen = set()
    artists = Counter()
    accepted = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        futures = []
        for lane in LANES:
            futures.append(pool.submit(fetch_lane, lane))
            time.sleep(REQUEST_INTERVAL_SEC)
        for future in futures:
            name, records, url = future.result()
            print("AIC_WAVE4_LANE", name, len(records), flush=True)
            rows.extend(records)
            for raw in records:
                item, reason = normalize(raw)
                if reason:
                    rejected[reason] += 1
                    continue
                key = ("aic", item["id"])
                if key in previously:
                    rejected["prior_catalog"] += 1
                    continue
                if key in seen:
                    rejected["cross_lane"] += 1
                    continue
                seen.add(key)
                artist_key = item["artist_title"].lower()
                if artists[artist_key] >= 6:
                    rejected["artist_cap"] += 1
                    continue
                artists[artist_key] += 1
                accepted.append(item)
                if len(accepted) >= TARGET:
                    break
            if len(accepted) >= TARGET:
                break
    if len(accepted) != TARGET:
        print("AIC_WAVE4_INSUFFICIENT", len(accepted), dict(rejected), flush=True)
        raise ValueError(f"Only {len(accepted)} rights-valid new AIC works")
    manifest = {
        "schema_version": 1,
        "provider": "Art Institute of Chicago",
        "source_api": API,
        "source_rights_gate": "is_public_domain=true per image-bearing Painting",
        "image_source": "https://www.artic.edu/iiif/2",
        "records": TARGET,
        "distinct_artists": len(artists),
        "prior_cleveland_300_preserved": True,
        "catalog_already_present_excluded": True,
        "data_rows_examined": len(rows),
        "rejected": dict(sorted(rejected.items())),
        "sha256_ids": hashlib.sha256(
            ",".join(str(item["id"]) for item in accepted)
            .encode("ascii")).hexdigest(),
        "moma_images_published": 0,
        "cloud_writes": False,
        "visual_qa_required": True,
    }
    return accepted, manifest

def verify():
    prior = core.existing_ids(ROOT, include_fasttrack=True)
    rows = json.loads(OUT.read_text(encoding="utf-8"))
    manifest = json.loads(LEDGER.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or len(rows) != TARGET:
        raise ValueError("Incomplete AIC source pack")
    seen = set()
    for row in rows:
        identity = row.get("id")
        if ("aic", identity) in prior or identity in seen:
            raise ValueError("Source duplicates")
        seen.add(identity)
        item, reason = normalize(dict(
            row, artwork_type_title=row["artwork_type_title"],
            copyright_notice=None, artist_title=row["artist_title"],
            is_public_domain=row["is_public_domain"],
        ))
        if reason or not item or item["image_id"] != row["image_id"]:
            raise ValueError("Invalid rights/identity/IIIF image: "+str(reason))
    digest = hashlib.sha256(
        ",".join(str(item["id"]) for item in rows).encode("ascii")
    ).hexdigest()
    if digest != manifest["sha256_ids"] or \
       not manifest["prior_cleveland_300_preserved"] or \
       manifest["cloud_writes"] or manifest["moma_images_published"] != 0:
        raise ValueError("Invalid immutable rights and provenance manifest")
    print("AIC_WAVE4_VERIFIED", len(rows), manifest["distinct_artists"],
          digest, flush=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--emit", action="store_true")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.collect:
        records, manifest = gather()
        source = json.dumps(records, ensure_ascii=True, separators=(",", ":"))
        ledger = json.dumps(manifest, ensure_ascii=True, separators=(",", ":"))
        if args.emit:
            for index, start in enumerate(range(0, len(source), 8000)):
                print(f"AIC_FASTTRACK4_CHUNK:{index:05}:{source[start:start+8000]}",
                      flush=True)
            print("AIC_FASTTRACK4_MANIFEST:"+ledger, flush=True)
        else:
            OUT.write_text(source + "\n", encoding="utf-8")
            LEDGER.parent.mkdir(parents=True, exist_ok=True)
            LEDGER.write_text(ledger + "\n", encoding="utf-8")
        print("AIC_FASTTRACK4_READY", len(records), manifest["distinct_artists"],
              manifest["sha256_ids"], flush=True)
    elif args.verify:
        verify()
    else:
        parser.error("--collect or --verify")

if __name__ == "__main__":
    main()
