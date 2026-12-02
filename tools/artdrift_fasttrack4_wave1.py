#!/usr/bin/env python3
"""Fast Track IA 4.0 wave 1: deterministic 100-item source-only crosswalk queue.

Reuses the already paid-for Commons discovery evidence. This does not fetch
sources, claim museum custody, clear artwork/photo rights, create images, or
modify an app catalog. Every review item remains individually blocked until
official museum identity, object copyright and image reuse can be verified.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

LEDGER_SCHEMA = "artdrift.fasttrack4.immutable_source_ledger.v1"
OVERLAP_SCHEMA = "artdrift.fasttrack4.exact_commons_overlap.v1"
OUTPUT_SCHEMA = "artdrift.fasttrack4.wave1.crosswalk_hold.v1"
EXPECTED_WAVE1 = 100
SHARDS = 4
HOLD = "HOLD_MUSEUM_OBJECT_ID_ARTIST_RIGHTS_AND_IMAGE_VALIDATION"
BLOCKERS = [
    "HOLD_OFFICIAL_MUSEUM_NATIVE_ACCESSION_AND_OWNERSHIP",
    "HOLD_UNDERLYING_ARTWORK_COPYRIGHT",
    "HOLD_COMMERCIAL_PHOTOGRAPH_REUSE_RIGHTS",
    "HOLD_PHYSICAL_WEBP_PIXEL_DIMENSIONS_AND_SHA256",
    "HOLD_APP_OBJECT_IDENTITY_AND_FULL_CATALOG_DEDUP",
]


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def commons_url(raw: object) -> bool:
    if not isinstance(raw, str):
        return False
    try:
        p = urlsplit(raw)
        return (p.scheme == "https" and p.hostname == "commons.wikimedia.org"
                and p.username is None and p.password is None
                and p.port in (None, 443) and p.path.startswith("/wiki/File:")
                and not p.fragment)
    except ValueError:
        return False


def wave1(ledger: dict, overlap: dict) -> dict:
    require(ledger.get("schema") == LEDGER_SCHEMA and ledger.get("source_only") is True
            and ledger.get("app_artworks_integrated") == 0
            and ledger.get("new_museums_integrated") == 0,
            "Untrusted Fast Track 4.0 immutable source ledger")
    require(overlap.get("schema") == OVERLAP_SCHEMA
            and overlap.get("source_only") is True
            and overlap.get("app_artworks_integrated") == 0
            and overlap.get("new_museums_integrated") == 0
            and overlap.get("candidate_ids_reconciled") == ledger.get("distinct_source_ids")
            and overlap.get("source_run_id") == ledger.get("source_run_id"),
            "Stale or incompatible current-app exact-file-overlap evidence")
    candidates = ledger.get("candidates")
    require(isinstance(candidates, list)
            and len(candidates) == ledger.get("distinct_source_ids"),
            "Missing immutable candidate identities")
    catalog = {}
    for item in candidates:
        require(isinstance(item, dict), "Non-object source candidate")
        ident = item.get("source_id")
        require(isinstance(ident, str) and re.fullmatch(r"commons:[1-9][0-9]*", ident) is not None
                and ident not in catalog
                and item.get("rights_status") == HOLD
                and item.get("commercial_release_approved") is False
                and item.get("museum_object_crosschecked") is False
                and item.get("artwork_copyright_checked") is False
                and item.get("image_pixels_verified") is False
                and commons_url(item.get("commons_page"))
                and isinstance(item.get("file_title"), str)
                and item["file_title"].startswith("File:"),
                "Invalid identity, unsafe source URL or promoted rights status")
        claims = item.get("museum_category_claims")
        require(isinstance(claims, list) and len(claims) > 0
                and all(isinstance(x, dict)
                        and isinstance(x.get("museum_key"), str)
                        and isinstance(x.get("region"), str)
                        and isinstance(x.get("museum_name_claim"), str)
                        and isinstance(x.get("category"), str) for x in claims),
                "Missing museum category research clues")
        catalog[ident] = item
    batches = overlap.get("remaining_source_review_batches")
    require(isinstance(batches, list) and len(batches) > 0
            and all(isinstance(b, dict) and isinstance(b.get("source_ids"), list)
                    and len(b["source_ids"]) <= EXPECTED_WAVE1 for b in batches),
            "No bounded source-only review batches")
    ordered = [ident for batch in batches for ident in batch["source_ids"]]
    require(len(ordered) == len(set(ordered))
            and set(ordered).issubset(catalog)
            and len(ordered) == overlap.get("candidate_files_without_exact_match")
            and len(catalog) == len(ordered) + overlap.get("exact_commons_file_overlap_count"),
            "Incomplete, overlapping or incorrect source-only review queue")
    ids = ordered[:EXPECTED_WAVE1]
    require(len(ids) == EXPECTED_WAVE1, "First source wave must contain exactly 100 IDs")
    records = []
    for ident in ids:
        item = catalog[ident]
        records.append({
            "source_id": ident,
            "file_title": item["file_title"],
            "commons_page": item["commons_page"],
            "museum_category_claims": [{
                "museum_key": x["museum_key"], "region": x["region"],
                "museum_name_claim": x["museum_name_claim"],
                "category": x["category"],
            } for x in item["museum_category_claims"]],
            "source_only": True,
            "official_museum_native_accession": None,
            "verified_object_ownership": False,
            "verified_photo_commercial_rights": False,
            "approved_image_webp_sha256": None,
            "app_catalog_object_deduplicated": False,
            "admission_status": HOLD,
            "blockers": list(BLOCKERS),
        })
    shards = [{
        "shard": n, "review_item_count": len(records[n::SHARDS]),
        "source_only": True,
        "records": records[n::SHARDS]
    } for n in range(SHARDS)]
    require(all(s["review_item_count"] == 25 for s in shards),
            "Review lanes must contain 25 disjoint source candidates each")
    return {
        "schema": OUTPUT_SCHEMA,
        "source_run_id": ledger["source_run_id"],
        "source_only": True,
        "catalog_artworks_added": 0, "new_museums_added": 0,
        "commercial_release_approved": False,
        "review_wave": 1,
        "review_item_count": EXPECTED_WAVE1,
        "shard_count": SHARDS,
        "shards": shards,
        "note": "Category and Commons PD metadata are discovery clues, NOT official accession, ownership, lawful image distribution or valid artwork publication.",
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ledger", required=True, type=Path)
    p.add_argument("--overlap", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    result = wave1(
        json.loads(args.ledger.read_text(encoding="utf-8")),
        json.loads(args.overlap.read_text(encoding="utf-8")),
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False,
                                   sort_keys=True) + "\n", encoding="utf-8")
    print("FASTTRACK4_WAVE1_SOURCE_ONLY", result["review_item_count"],
          "INDEPENDENT_LANES", result["shard_count"], "APP_ADMISSIONS", 0)


if __name__ == "__main__":
    main()
