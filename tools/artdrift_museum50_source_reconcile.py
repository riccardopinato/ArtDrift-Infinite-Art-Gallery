#!/usr/bin/env python3
"""Reconcile 50 independent museum Commons category source artifacts.

NO claim that Commons category membership proves museum ownership. No actual
app artwork becomes displayable by this report. Source items remain on HOLD.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path

from artdrift_multimuseum_commons_discovery import MUSEUM_CATEGORIES


def reconcile(root: Path, *, require_all: bool = True):
    files = sorted(root.rglob("*_hold_candidates.json"))
    seen = set()
    totals = Counter()
    groups = {}
    by_file = defaultdict(set)
    for file in files:
        row = json.loads(file.read_text())
        name = row.get("museum_key")
        if row.get("schema") != "artdrift.multi_museum.discovery.v1" or (
                name not in MUSEUM_CATEGORIES or name in seen):
            raise ValueError(f"Unknown, duplicate or invalid museum artifact: {file}")
        seen.add(name)
        records = row.get("candidates")
        if not isinstance(records, list) or len(records) > 100 or (
                len(records) != row.get("candidate_count")):
            raise ValueError("Invalid museum candidate count")
        if row.get("app_visible_artworks_added") != 0 or (
                row.get("licensed_images_downloaded") != 0):
            raise ValueError("Source evidence falsely claims imported media")
        unique = set()
        for item in records:
            source_id = item.get("source_id", "")
            if not isinstance(source_id, str) or not source_id.startswith("commons:") or (
                    not source_id[8:].isdigit() or source_id in unique):
                raise ValueError("Missing or repeated source-native file ID")
            unique.add(source_id)
            if (not item.get("status", "").startswith("HOLD_") or
                    item.get("image_pixels_verified") is not False or
                    item.get("museum_object_crosschecked") is not False or
                    item.get("commercial_release_approved") is not False):
                raise ValueError("Attempt to publish unverified source painting")
            by_file[source_id].add(name)
        groups[name] = {
            "museum_name_claim": row["museum_name_claim"],
            "file_candidates": len(records),
            "source_evidence_responses": len(row.get("source_evidence") or []),
            "status": "HOLD_MUSEUM_AND_IMAGE_RIGHTS" if records else "NO_SOURCE_FILE_CANDIDATES",
        }
        totals["source_candidates"] += len(records)
        if records:
            totals["institutions_with_candidates"] += 1
    if require_all and seen != set(MUSEUM_CATEGORIES):
        raise ValueError("Missing museum source-lane artifacts: " +
                         ", ".join(sorted(set(MUSEUM_CATEGORIES)-seen)))
    shared = {key: sorted(museums) for key, museums in sorted(by_file.items())
              if len(museums) > 1}
    return {
        "schema": "artdrift.50museums.source_only.v1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "museum_lanes": len(seen),
        "institutional_source_category_queries": len(seen),
        "museum_categories_with_file_candidates": totals["institutions_with_candidates"],
        "total_source_file_candidates_before_cross_museum_dedup": totals["source_candidates"],
        "globally_unique_commons_file_ids": len(by_file),
        "same_file_in_multiple_museum_categories": len(shared),
        "ambiguous_file_examples": dict(list(shared.items())[:25]),
        "source_categories": dict(sorted(groups.items())),
        "actual_museum_source_object_ids_verified": 0,
        "app_visible_artworks_integrated": 0,
        "images_downloaded_into_app": 0,
        "all_candidates_status": "HOLD_OFFICIAL_MUSEUM_ID_ARTIST_RIGHTS_IMAGE_PIXELS",
        "note": "Category membership is NOT official museum evidence; even an exact "
                "open Commons file license does not certify the underlying artwork "
                "rights or copyright in each distribution territory.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    opts = parser.parse_args()
    result = reconcile(opts.source_root)
    opts.out.parent.mkdir(parents=True, exist_ok=True)
    opts.out.write_text(json.dumps(result, indent=2, ensure_ascii=False)+"\n")
    print("MUSEUM50_SOURCE_EVIDENCE", "museums", result["museum_lanes"],
          "source_files", result["total_source_file_candidates_before_cross_museum_dedup"],
          "unique", result["globally_unique_commons_file_ids"],
          "positive_museums", result["museum_categories_with_file_candidates"],
          "APP_ACTUALLY_IMPORTED", 0)


if __name__ == "__main__":
    main()
