#!/usr/bin/env python3
"""Consolidate parallel Commons museum discovery. Strictly research-only.

Never promotes candidates to app artwork; rights/date/museum source IDs need
independent object-level reconciliation and bitmap QA.
"""
from __future__ import annotations

import argparse
from collections import defaultdict, Counter
import json
from pathlib import Path

from artdrift_multimuseum_commons_discovery import MUSEUM_CATEGORIES

# Names in the current 18-institution actual-catalog inventory.
# This is an optimization preference, not a museum-ownership assertion.
ALREADY_REPRESENTED = {
    "ateneum_helsinki",
}

def consolidate(root: Path, require_all: bool = True) -> dict:
    by_museum = {}
    seen = defaultdict(set)
    for path in sorted(root.rglob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        if record.get("schema") != "artdrift.modern_museum_source_only.v1":
            continue
        key = record.get("museum_key")
        if key not in MUSEUM_CATEGORIES or key in by_museum:
            raise ValueError(f"Unknown or duplicate museum: {path}")
        claims = record.get("candidates")
        if not isinstance(claims, list) or len(claims) > 100 or (
            len(claims) != record.get("candidate_count")
        ):
            raise ValueError("Malformed museum claim batch")
        if record.get("app_visible_artworks_added") != 0 or (
            record.get("image_assets_integrated") != 0
        ):
            raise ValueError("Source candidates falsely claimed as published")
        ids = set()
        for item in claims:
            ident = item.get("source_id")
            if not isinstance(ident, str) or not ident.startswith("commons:") or (
                not ident[8:].isdigit() or ident in ids
            ):
                raise ValueError("Missing or repeated Commons identifier")
            if not (item.get("status", "").startswith("HOLD_") and
                    item.get("commercial_release_approved") is False and
                    item.get("creation_year_verified") is False and
                    item.get("current_museum_collection_verified") is False and
                    item.get("underlying_artwork_rights_verified") is False):
                raise ValueError("Unverified artwork was promoted")
            ids.add(ident)
            seen[ident].add(key)
        focused = sum(1 for x in claims if x.get(
            "modern_period_classification") == "UNVERIFIED_20TH_CENTURY_CATEGORY")
        by_museum[key] = {
            "museum_name_claim": record["museum_name_claim"],
            "source_candidates": len(claims),
            "twentieth_century_category_hypotheses": focused,
            "date_verified": 0,
            "objects_integrated": 0,
            "priority_new_institution": key not in ALREADY_REPRESENTED,
            "status": "HOLD_MUSEUM_DATE_ARTIST_AND_IMAGE_RIGHTS",
        }

    if require_all and set(by_museum) != set(MUSEUM_CATEGORIES):
        raise ValueError("Not all 50 museum lanes produced evidence")
    ranked = sorted(by_museum, key=lambda x: (
        not by_museum[x]["priority_new_institution"],
        -by_museum[x]["twentieth_century_category_hypotheses"],
        -by_museum[x]["source_candidates"],
        x,
    ))
    return {
        "schema": "artdrift.modern_museum_50_batch_source_only.v1",
        "museum_lanes_completed": len(by_museum),
        "file_candidates_before_dedup": sum(x["source_candidates"] for x in by_museum.values()),
        "unique_commons_files": len(seen),
        "twentieth_century_category_hypotheses_not_verified": sum(
            x["twentieth_century_category_hypotheses"] for x in by_museum.values()
        ),
        "shared_file_ids_across_museums": sum(len(x) > 1 for x in seen.values()),
        "prioritized_museum_lanes": ranked,
        "museum_results": by_museum,
        "new_app_artworks_integrated": 0,
        "new_museums_integrated": 0,
        "copyright_verified": False,
        "note": "Category and Commons license are candidates only; source identity, artist copyright and physical image QA remain mandatory.",
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    opts = parser.parse_args()
    data = consolidate(opts.root)
    opts.out.parent.mkdir(parents=True, exist_ok=True)
    opts.out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("MUSEUM_MODERN_BATCH", "candidates", data["file_candidates_before_dedup"],
          "unique", data["unique_commons_files"],
          "modern_hypotheses", data["twentieth_century_category_hypotheses_not_verified"],
          "IN_APP", 0)

if __name__ == "__main__":
    main()
