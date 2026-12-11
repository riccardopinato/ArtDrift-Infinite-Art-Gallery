#!/usr/bin/env python3
"""Fast Track IA 4.0: reuse the immutable 20-museum source research artifacts.

This is a lossless, deterministic source-HOLD ledger, not museum-object
verification or media admission. No network calls, catalog changes or images.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from artdrift_fasttrack3_massive_research import (
    LANES, SHARDS, SOURCE_ONLY, region, shard_members,
)

SOURCE_RUN_ID = 46635345428
SOURCE_HEAD_SHA = "a1acaafb6528ced5aad796b64f81a42bde2cd279"
HOLD = "HOLD_MUSEUM_OBJECT_ID_ARTIST_RIGHTS_AND_IMAGE_VALIDATION"
SOURCE_PREFIX = "commons:"
MAX_BATCH = 100


def _must(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _public_url(url: object, host: str, prefix: str) -> bool:
    if not isinstance(url, str):
        return False
    try:
        p = urlsplit(url)
        return (p.scheme == "https" and p.hostname == host
                and p.username is None and p.password is None
                and p.port in (None, 443) and p.path.startswith(prefix)
                and p.fragment == "")
    except ValueError:
        return False


def compile_ledger(shards: Path, summary: dict) -> dict:
    """Fail closed on mismatched shard identity, rights or prior count evidence."""
    _must(summary.get("schema") == "artdrift.fasttrack3.massive.source_only.v1",
          "Unsupported source-summary schema")
    _must(summary.get("source_only") is True
          and summary.get("artworks_added_to_app") == 0
          and summary.get("images_downloaded_to_app") == 0
          and summary.get("new_museums_integrated") == 0,
          "Source summary cannot claim artwork admission")
    records: dict[str, dict] = {}
    per_museum: dict[str, list[str]] = {}
    input_hashes = {}
    by_region = Counter()
    seen_museums = set()
    claim_count = 0

    for number in range(SHARDS):
        path = shards / f"research_shard_{number}.json"
        raw = path.read_bytes()
        input_hashes[path.name] = hashlib.sha256(raw).hexdigest()
        doc = json.loads(raw)
        _must(doc.get("schema") == "artdrift.fasttrack3.massive.shard.v1"
              and doc.get("shard") == number
              and doc.get("museum_keys") == shard_members(number)
              and doc.get("source_only") is True
              and doc.get("app_visible_artworks_added") == 0,
              "Invalid source shard or shard order")
        for entry in doc.get("records", []):
            key = entry.get("museum_key")
            _must(key in LANES and key in shard_members(number)
                  and key not in seen_museums and entry.get("source_only") is True
                  and entry.get("region") == region(key)
                  and entry.get("app_visible_artworks_added") == 0,
                  "Duplicate, missing or untrusted museum source")
            seen_museums.add(key)
            source = entry.get("source")
            _must(isinstance(source, dict)
                  and source.get("schema") == "artdrift.multi_museum.discovery.v1"
                  and source.get("museum_key") == key
                  and source.get("provider") == "wikimedia_commons"
                  and source.get("app_visible_artworks_added") == 0
                  and source.get("licensed_images_downloaded") == 0,
                  "Untrusted Commons source or unverified museum lane")
            candidates = source.get("candidates")
            _must(isinstance(candidates, list)
                  and len(candidates) <= 100
                  and len(candidates) == source.get("candidate_count"),
                  "Missing or unbounded museum candidates")
            local_ids: set[str] = set()
            per_museum[key] = []
            for item in candidates:
                ident = item.get("source_id")
                _must(isinstance(ident, str)
                      and re.fullmatch(r"commons:[1-9][0-9]*", ident) is not None
                      and ident not in local_ids,
                      "Invalid or duplicate source ID within museum")
                local_ids.add(ident)
                _must(item.get("status") == SOURCE_ONLY
                      and item.get("commercial_release_approved") is False
                      and item.get("museum_object_crosschecked") is False
                      and item.get("artwork_copyright_checked") is False
                      and item.get("image_pixels_verified") is False,
                      "Unverified image was incorrectly marked admissible")
                _must(isinstance(item.get("file_title"), str)
                      and item["file_title"].startswith("File:")
                      and _public_url(item.get("commons_page"),
                                      "commons.wikimedia.org", "/wiki/File:")
                      and _public_url(item.get("image_url_candidate"),
                                      "upload.wikimedia.org", "/wikipedia/commons/"),
                      "Invalid Commons source file or untrusted source URL")
                claim_count += 1
                by_region[region(key)] += 1
                if ident not in records:
                    records[ident] = {
                        "source_id": ident,
                        "file_title": item["file_title"],
                        "commons_page": item["commons_page"],
                        "image_url_candidate": item["image_url_candidate"],
                        "commons_file_license_claim": item.get("commons_file_license", ""),
                        "museum_category_claims": [],
                        "rights_status": HOLD,
                        "museum_object_crosschecked": False,
                        "artwork_copyright_checked": False,
                        "image_pixels_verified": False,
                        "commercial_release_approved": False,
                        "app_catalog_overlap_status": "NOT_CHECKED",
                    }
                row = records[ident]
                _must(row["file_title"] == item["file_title"]
                      and row["commons_page"] == item["commons_page"],
                      "Conflicting Commons identity across museum categories")
                row["museum_category_claims"].append({
                    "museum_key": key, "region": region(key),
                    "museum_name_claim": source.get("museum_name_claim", ""),
                    "category": item.get("museum_category_evidence", ""),
                })
                per_museum[key].append(ident)

    _must(seen_museums == set(LANES), "Not all 20 source lanes are represented")
    duplicate_ids = sum(len(r["museum_category_claims"]) > 1 for r in records.values())
    _must(claim_count == summary.get("source_file_hypotheses_before_global_dedup")
          and len(records) == summary.get("distinct_commons_file_hypotheses")
          and duplicate_ids == summary.get("cross_museum_duplicate_file_ids")
          and dict(by_region) == summary.get("region_counts"),
          "Immutable source counts differ from the prior verified report")

    # Round-robin across source museums. The global seen-set prevents overlap.
    # This orders *research review*, never grants rights or app publication.
    queues = {k: sorted(ids, key=lambda x: int(x.split(":")[1]))
              for k, ids in per_museum.items()}
    offsets = {k: 0 for k in LANES}
    ordered, used = [], set()
    while len(used) < len(records):
        progress = False
        for key in LANES:
            q = queues[key]
            while offsets[key] < len(q) and q[offsets[key]] in used:
                offsets[key] += 1
            if offsets[key] < len(q):
                ident = q[offsets[key]]
                offsets[key] += 1
                used.add(ident)
                ordered.append(ident)
                progress = True
        _must(progress, "Round-robin candidate reconciliation stalled")

    batches = [
        {"batch": n // MAX_BATCH + 1, "source_ids": ordered[n:n + MAX_BATCH],
         "status": "HOLD_UNTIL_INDIVIDUAL_SOURCE_AND_IMAGE_QA"}
        for n in range(0, len(ordered), MAX_BATCH)
    ]
    return {
        "schema": "artdrift.fasttrack4.immutable_source_ledger.v1",
        "source_run_id": SOURCE_RUN_ID,
        "source_head_sha": SOURCE_HEAD_SHA,
        "source_only": True, "app_artworks_integrated": 0,
        "new_museums_integrated": 0, "source_candidates": claim_count,
        "distinct_source_ids": len(records),
        "cross_museum_duplicate_source_ids": duplicate_ids,
        "museum_lanes": len(seen_museums),
        "shard_sha256": dict(sorted(input_hashes.items())),
        "region_counts": dict(sorted(by_region.items())),
        "admission_requirements": [
            "official museum-native object identity and ownership",
            "underlying artwork copyright",
            "individual photograph commercial-reuse permission",
            "real decoded WebP bitmap, dimension checks, SHA-256",
            "Flutter and exact-head CI after import",
        ],
        "candidates": [records[k] for k in sorted(records, key=lambda k: int(k.split(":")[1]))],
        "review_batches": batches,
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--shards", required=True, type=Path)
    p.add_argument("--reference", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    summary = json.loads(args.reference.read_text(encoding="utf-8"))
    report = compile_ledger(args.shards, summary)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2,
                                   sort_keys=True) + "\n", encoding="utf-8")
    print("FASTTRACK4_SOURCE_LEDGER", report["source_candidates"],
          "UNIQUE", report["distinct_source_ids"],
          "BATCHES", len(report["review_batches"]), "INTEGRATED", 0)


if __name__ == "__main__":
    main()
