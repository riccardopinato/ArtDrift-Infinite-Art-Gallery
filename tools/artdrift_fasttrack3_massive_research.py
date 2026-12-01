#!/usr/bin/env python3
"""Fast Track IA 3.0 MASSIVO: 20 museum source-hypothesis lanes, all HOLD.

This is inventory work, not publication: Wikimedia Commons category membership,
file PD tags and a museum name do NOT verify an official accession, ownership,
underlying artwork copyright or commercial image reuse rights. No artwork,
thumb file, catalog, count or Flutter package is ever changed here.

Each source lane is capped at 100 image-page candidates and 3 Commons pages.
Five independent shards provide a 2,000-identifier logical campaign with no
LLM paid API, maximum ten concurrent museum API searches, immutable HOLD
labels and an exact cross-shard source-ID reconciliation.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
from pathlib import Path
import re

from artdrift_multimuseum_commons_discovery import MUSEUM_CATEGORIES, collect

YALE = ("yalemuseum_newhaven",)
EUROPE = (
    "national_gallery_ireland", "kunsthistorisches_vienna",
    "mauritshuis_hague", "prado_madrid", "louvre_paris",
    "orsay_paris", "uffizi_florence", "national_gallery_london",
    "kunst_museum_basel", "thyssen_madrid", "musee_orangerie",
    "belvedere_vienna", "pinacoteca_brera", "fine_arts_brussels",
    "dresden_old_masters", "staedel_frankfurt",
)
AUSTRALIA = (
    "national_gallery_australia", "national_gallery_victoria",
    "gallery_south_australia",
)
LANES = YALE + EUROPE + AUSTRALIA
SHARDS = 5
TARGET_PER_LANE = 100
SOURCE_ONLY = "HOLD_MUSEUM_OBJECT_ID_ARTIST_RIGHTS_AND_IMAGE_VALIDATION"
SUMMARY = "docs/evidence/ARTDRIFT_FASTTRACK3_MASSIVE_YALE_EU_AU_SOURCE_HOLD_20261201.json"

if len(LANES) != 20 or len(set(LANES)) != len(LANES):
    raise RuntimeError("Bad 20-lane source campaign")
if not set(LANES).issubset(MUSEUM_CATEGORIES):
    raise RuntimeError("Unregistered museum category in Fast Track campaign")


def region(key):
    if key in YALE: return "yale_university_art_gallery"
    if key in EUROPE: return "europe"
    if key in AUSTRALIA: return "australia"
    raise ValueError("Unregistered museum lane")


def shard_members(number):
    if not isinstance(number, int) or number < 0 or number >= SHARDS:
        raise ValueError("Invalid source search shard")
    return [key for index, key in enumerate(LANES) if index % SHARDS == number]


def inspect_source(key, *, fetch=collect):
    if key not in LANES:
        raise ValueError("Unapproved source museum")
    doc = fetch(key, target=TARGET_PER_LANE, max_pages=3)
    if (doc.get("schema") != "artdrift.multi_museum.discovery.v1" or
        doc.get("museum_key") != key or
        doc.get("provider") != "wikimedia_commons" or
        doc.get("app_visible_artworks_added") != 0 or
        doc.get("licensed_images_downloaded") != 0):
        raise ValueError("Source file illegally claims app integration")
    rows = doc.get("candidates")
    if (not isinstance(rows, list) or len(rows) > TARGET_PER_LANE or
        len(rows) != doc.get("candidate_count")):
        raise ValueError("Source exceeds bounded page candidate limit")
    used = set()
    for row in rows:
        ident = row.get("source_id")
        if (not isinstance(ident, str) or
            not re.fullmatch(r"commons:[1-9][0-9]*", ident) or
            row.get("status") != SOURCE_ONLY or
            row.get("commercial_release_approved") is not False or
            row.get("museum_object_crosschecked") is not False or
            row.get("artwork_copyright_checked") is not False or
            row.get("image_pixels_verified") is not False or
            ident in used):
            raise ValueError("Unlicensed museum source or duplicate declared accepted")
        used.add(ident)
    return {
        "museum_key": key, "region": region(key), "source": doc,
        "app_visible_artworks_added": 0, "source_only": True
    }


def run_shard(number, output, *, fetch=collect):
    keys = shard_members(number)
    findings = {}
    # Concurrent requests only for independent museum categories. No
    # mutable Commons source/category global is shared across workers.
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {pool.submit(inspect_source, key, fetch=fetch): key
                   for key in keys}
        for fut in as_completed(futures):
            key = futures[fut]
            try:
                result = fut.result()
            except Exception as exc:
                result = {
                    "museum_key": key, "region": region(key), "source_only": True,
                    "app_visible_artworks_added": 0,
                    "error_type": type(exc).__name__,
                    "source_error_status": "HOLD_SOURCE_ACCESS_OR_SCHEMA",
                    "source": None,
                }
            findings[key] = result
            n = result["source"]["candidate_count"] if result["source"] else 0
            print("FASTTRACK3_MASSIVE_SOURCE", number, key,
                  "HOLD_CANDIDATES", n, "INTEGRATED", 0, flush=True)
    pack = {"schema": "artdrift.fasttrack3.massive.shard.v1",
            "shard": number, "museum_keys": keys, "records": [
                findings[key] for key in keys
            ], "app_visible_artworks_added": 0,
            "source_only": True}
    out = Path(output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(pack, ensure_ascii=False, indent=2)+"\n")
    return pack


def consolidate(directory, output):
    directory, output = Path(directory), Path(output)
    docs = [json.loads((directory / f"research_shard_{shard}.json").read_text())
            for shard in range(SHARDS)]
    rows = {}
    allids = set()
    overlap = set()
    count = 0
    region_hist = Counter()
    statuses = Counter()
    for shard, doc in enumerate(docs):
        if (doc.get("schema") != "artdrift.fasttrack3.massive.shard.v1" or
            doc.get("shard") != shard or
            doc.get("museum_keys") != shard_members(shard) or
            doc.get("app_visible_artworks_added") != 0 or
            doc.get("source_only") is not True):
            raise ValueError("Untrusted or incorrectly grouped source batch")
        for entry in doc["records"]:
            key = entry["museum_key"]
            if (key not in LANES or key in rows or
                entry.get("region") != region(key) or
                entry.get("app_visible_artworks_added") != 0 or
                entry.get("source_only") is not True):
                raise ValueError("Untrusted source museum or attempted publication")
            src = entry.get("source")
            if src is None:
                rows[key] = {"museum_key": key,
                             "museum": MUSEUM_CATEGORIES[key][0],
                             "region": region(key), "source_hypotheses": 0,
                             "status": "HOLD_SOURCE_ACCESS_OR_SCHEMA",
                             "source_response_pages": 0, "candidate_sample": []}
                statuses["HOLD_SOURCE_ACCESS_OR_SCHEMA"] += 1
                continue
            if (src.get("schema") != "artdrift.multi_museum.discovery.v1" or
                src.get("provider") != "wikimedia_commons" or
                src.get("museum_key") != key or
                src.get("app_visible_artworks_added") != 0 or
                src.get("licensed_images_downloaded") != 0):
                raise ValueError("Source artifact claims unauthorized app admission")
            candidates = src.get("candidates")
            if (not isinstance(candidates, list) or len(candidates) > TARGET_PER_LANE or
                len(candidates) != src.get("candidate_count")):
                raise ValueError("Unbounded source candidate list")
            local = set()
            for item in candidates:
                ident = item.get("source_id")
                if (not isinstance(ident, str) or
                    not re.fullmatch(r"commons:[1-9][0-9]*", ident) or
                    item.get("status") != SOURCE_ONLY or
                    item.get("commercial_release_approved") is not False or
                    item.get("artwork_copyright_checked") is not False or
                    item.get("museum_object_crosschecked") is not False or
                    item.get("image_pixels_verified") is not False or
                    ident in local):
                    raise ValueError("Unverified Commons image cannot pass gate")
                local.add(ident)
                if ident in allids:
                    overlap.add(ident)
                allids.add(ident)
            count += len(candidates)
            region_hist[region(key)] += len(candidates)
            statuses["HOLD_OBJECT_ARTIST_RIGHTS_IMAGE_PIXELS"] += len(candidates)
            rows[key] = {
                "museum_key": key, "museum": src["museum_name_claim"],
                "region": region(key), "source_hypotheses": len(candidates),
                "status": "HOLD_MUSEUM_OBJECT_ARTIST_IMAGE_LICENSE",
                "source_response_pages": len(src.get("source_evidence") or []),
                "candidate_sample": [{
                    "source_id": c["source_id"], "commons_file": c["file_title"],
                    "commons_page": c["commons_page"],
                    "status": c["status"],
                } for c in candidates[:6]]
            }
    if set(rows) != set(LANES):
        raise ValueError("Missing or repeated source museum lanes")
    report = {
        "schema": "artdrift.fasttrack3.massive.source_only.v1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "museum_lanes": len(rows), "shards": SHARDS,
        "max_candidate_ids": len(rows) * TARGET_PER_LANE,
        "source_file_hypotheses_before_global_dedup": count,
        "distinct_commons_file_hypotheses": len(allids),
        "cross_museum_duplicate_file_ids": len(overlap),
        "samples_of_duplicate_source_ids": sorted(overlap)[:12],
        "region_counts": dict(sorted(region_hist.items())),
        "hold_reasons": dict(sorted(statuses.items())),
        "artworks_added_to_app": 0, "new_museums_integrated": 0,
        "images_downloaded_to_app": 0,
        "source_only": True,
        "requires_for_admission": [
            "verified official museum native accession and object ownership",
            "independent original painting copyright status",
            "item-level lawful commercial photographic reproduction license",
            "decoded real authorized WebP binary and SHA-256",
            "Flutter and exact-head Android/Web source CI"
        ],
        "museum_source_lanes": [rows[k] for k in LANES],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print("FASTTRACK3_MASSIVE_RESEARCH_LANES", len(rows),
          "HOLD_FILE_CANDIDATES", count,
          "UNIQUE", len(allids), "INTEGRATED", 0, flush=True)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--shard", type=int)
    p.add_argument("--out", type=Path)
    p.add_argument("--consolidate", type=Path)
    p.add_argument("--summary", type=Path, default=Path(SUMMARY))
    args = p.parse_args()
    if args.consolidate:
        consolidate(args.consolidate, args.summary)
    elif args.shard is not None and args.out:
        run_shard(args.shard, args.out)
    else:
        p.error("Must pass --shard N --out FILE or --consolidate DIR")
