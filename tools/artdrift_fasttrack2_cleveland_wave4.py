#!/usr/bin/env python3
"""Fast Track 2.0 wave 4: next 100 distinct official Cleveland CC0 paintings.

Imports the exact CC0/quality validators from the certified 3x100 pipeline.
Explicitly excludes the original catalog AND all 300 already admitted works.
Only prints records after 100 provenance-valid unique works are found.
"""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path

import artdrift_fasttrack2_cleveland as core

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets/museums/catalog_fasttrack_cleveland_20261129_004.json"
LEDGER = ROOT / "data/fasttrack2/cleveland_20261129_wave4_manifest.json"
TARGET = 100
# New queries, plus deeper pages; each API call is bounded to 220 records.
SEARCH_TERMS = (
    "water", "river", "lake", "forest", "tree", "trees",
    "sunset", "sunrise", "cloud", "sky", "rain", "snow",
    "spring", "summer", "winter", "autumn", "fall",
    "garden", "bouquet", "fruit", "vase", "flower",
    "girl", "woman", "child", "children", "family",
    "city", "street", "bridge", "building", "architecture",
    "church", "temple", "monastery", "mountains",
    "boat", "ship", "shore", "beach", "coast",
    "birds", "horse", "dog", "cat", "animals",
    "village", "farm", "countryside", "flowers",
    "riverbank", "waterfall", "abstract", "modern",
    "cubism", "expressionism", "color", "blue",
    "yellow", "red", "green", "gold", "light",
    "sea", "portrait", "painting", "Japan", "India", "China",
)
DEEP_SKIPS = (8250, 8500, 8750, 9000, 9250, 9500, 9750, 10000,
              10500, 11000, 11500, 12000)
LANES = tuple(
    (f"wave4_{i:02d}_{word.lower()}", word, 0)
    for i, word in enumerate(SEARCH_TERMS)
) + tuple(
    (f"wave4_general_{skip}", "", skip)
    for skip in DEEP_SKIPS
)

def full_catalog_ids():
    old = core.existing_ids(ROOT, include_fasttrack=True)
    # This explicitly includes all 300 existing first-wave IDs.
    original_count = len(old)
    if original_count < 4700:
        raise ValueError(f"Existing base+300 identity set unexpectedly small: {original_count}")
    return old

def generate(emit):
    prior = full_catalog_ids()
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        futures = {executor.submit(core.fetch_lane, lane): i
                   for i, lane in enumerate(LANES)}
        rows = [None] * len(LANES)
        for future in concurrent.futures.as_completed(futures):
            i = futures[future]
            rows[i] = future.result()
            print("FASTTRACK4_SOURCE_LANE", rows[i][0], len(rows[i][1]),
                  flush=True)
    output, stats = core.select(rows, prior, TARGET)
    fresh = output[0]
    if len(fresh) != 100 or any(output[1:]):
        raise AssertionError("Wave 4 did not produce exactly 100 new records")
    ids = {("cleveland", r["id"]) for r in fresh}
    if ids & prior:
        raise AssertionError("Wave 4 duplicates an existing imported painting")
    if len(ids) != 100:
        raise AssertionError("Wave 4 repeats source IDs")
    checksum = hashlib.sha256(
        ",".join(str(r["id"]) for r in fresh).encode("ascii")
    ).hexdigest()
    manifest = {
        "schema_version": 1,
        "wave": 4,
        "records": 100,
        "rights_policy": core.OPEN_ACCESS_POLICY,
        "source_api": core.API,
        "only_CC0_images": True,
        "all_painting_type": True,
        "prior_imported_records_preserved": 300,
        "prior_catalog_id_count": len(prior),
        "record_ids_sha256": checksum,
        "stats": stats,
        "cloud_writes": False,
        "moma_images_published": 0,
        "visual_qa_required": True,
    }
    source = json.dumps(fresh, separators=(",", ":"), ensure_ascii=True)
    receipt = json.dumps(manifest, separators=(",", ":"), ensure_ascii=True)
    if emit:
        for index, start in enumerate(range(0, len(source), 8000)):
            print(f"ARTDRIFT_FT2_WAVE4:{index:05}:{source[start:start+8000]}",
                  flush=True)
        print("ARTDRIFT_FT2_WAVE4_MANIFEST:" + receipt, flush=True)
    else:
        OUT.write_text(source + "\n", encoding="utf-8")
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        LEDGER.write_text(receipt + "\n", encoding="utf-8")
    print("FASTTRACK4_BATCH_READY", len(fresh),
          "prior", len(prior), "artists", stats["artist_count"],
          "sha256", checksum, flush=True)

def verify():
    prior = full_catalog_ids()
    catalog = json.loads(OUT.read_text(encoding="utf-8"))
    receipt = json.loads(LEDGER.read_text(encoding="utf-8"))
    if not isinstance(catalog, list) or len(catalog) != TARGET:
        raise ValueError("Invalid Wave4 pack length")
    seen = set()
    for entry in catalog:
        if entry.get("museum_source") != "cleveland" or \
           entry.get("rights_license") != "CC0" or \
           entry.get("artwork_type_title") != "Painting":
            raise ValueError("Invalid rights/source")
        native = int(entry["museum_native_id"])
        if entry["id"] != 20000000 + native:
            raise ValueError("Invalid source identity")
        if entry["rights_evidence_url"] != core.API + str(native):
            raise ValueError("Invalid provenance")
        if not core.valid_https(entry["remote_preview_url"],
                                {"openaccess-cdn.clevelandart.org"}, ".jpg"):
            raise ValueError("Unsafe preview")
        if not core.valid_https(entry["remote_full_url"],
                                {"openaccess-cdn.clevelandart.org"}, ".jpg"):
            raise ValueError("Unsafe HD")
        key = ("cleveland", entry["id"])
        if key in seen or key in prior:
            raise ValueError("Duplicate baseline or within Wave4")
        seen.add(key)
    digest = hashlib.sha256(
        ",".join(str(r["id"]) for r in catalog).encode("ascii")
    ).hexdigest()
    if digest != receipt["record_ids_sha256"] or \
       receipt["records"] != 100 or \
       receipt["cloud_writes"] or receipt["moma_images_published"] != 0:
        raise ValueError("Manifest integrity/segregation failed")
    print("FASTTRACK4_VERIFIED", len(seen), receipt["stats"]["artist_count"],
          digest, flush=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--collect", action="store_true")
    parser.add_argument("--emit", action="store_true")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.collect:
        generate(args.emit)
    elif args.verify:
        verify()
    else:
        parser.error("--collect or --verify required")

if __name__ == "__main__":
    main()
