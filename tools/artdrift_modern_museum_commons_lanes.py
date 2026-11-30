#!/usr/bin/env python3
"""Prioritize twentieth-century painting leads from Commons, source-only.

A museum-category hit and a Commons file copyright tag NEVER prove collection
ownership, creation year, underlying-artwork copyright, or commercial clearance.
No app catalogue/asset writes are performed.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from artdrift_multimuseum_commons_discovery import MUSEUM_CATEGORIES, collect

# Museum names not currently represented in the 18-museum PR #135 inventory.
# First category is a focused query hypothesis, not proof of the artwork date.
MODERN_NEW_MUSEUM_LANES = {
    "detroit_art": "Category:20th-century paintings in the Detroit Institute of Arts",
    "auckland_gallery": "Category:20th-century paintings in the Auckland Art Gallery",
    "artgallery_ontario": "Category:20th-century paintings in the Art Gallery of Ontario",
    "national_gallery_victoria": "Category:20th-century paintings in the National Gallery of Victoria",
    "gallery_south_australia": "Category:20th-century paintings in the Art Gallery of South Australia",
    "kunst_museum_basel": "Category:20th-century paintings in the Kunstmuseum Basel",
    "mfa_boston": "Category:20th-century paintings in the Museum of Fine Arts, Boston",
    "yalemuseum_newhaven": "Category:20th-century paintings in the Yale University Art Gallery",
}
# Extend source-only discovery across all 50 preconfigured institutions.
# The additional category name is a search hypothesis; period stays unverified.
for _key in MUSEUM_CATEGORIES:
    if _key not in MODERN_NEW_MUSEUM_LANES:
        MODERN_NEW_MUSEUM_LANES[_key] = (
            "Category:20th-century paintings in " + MUSEUM_CATEGORIES[_key][0]
        )
assert set(MODERN_NEW_MUSEUM_LANES) == set(MUSEUM_CATEGORIES)

def acquire_leads(museum: str, *, target: int = 100, request=None):
    if museum not in MODERN_NEW_MUSEUM_LANES:
        raise ValueError("Unapproved museum lane")
    if target < 1 or target > 100:
        raise ValueError("Unbounded source batch")
    # Temporarily override only this research lane's Commons category config.
    # Preserve the existing source-only parser's strict URL / license checks.
    old = MUSEUM_CATEGORIES[museum]
    focus = MODERN_NEW_MUSEUM_LANES[museum]
    try:
        MUSEUM_CATEGORIES[museum] = (old[0], (focus,) + old[1])
        kwargs = {"target": target, "max_pages": 2}
        if request is not None:
            kwargs["request"] = request
        result = collect(museum, **kwargs)
    finally:
        MUSEUM_CATEGORIES[museum] = old

    for item in result["candidates"]:
        focused = item["museum_category_evidence"] == focus
        item["modern_period_classification"] = "UNVERIFIED_20TH_CENTURY_CATEGORY" if focused else "UNVERIFIED_DATE"
        item["creation_year_verified"] = False
        item["current_museum_collection_verified"] = False
        item["underlying_artwork_rights_verified"] = False
        item["commercial_release_approved"] = False
        item["status"] = "HOLD_OBJECT_DATE_ARTIST_RIGHTS_IMAGE_PIXELS"
    result["schema"] = "artdrift.modern_museum_source_only.v1"
    result["source_category_modern_hypothesis"] = focus
    result["modern_period_verified_artwork_count"] = 0
    result["museum_object_ids_verified"] = 0
    result["image_assets_integrated"] = 0
    result["app_visible_artworks_added"] = 0
    result["priority"] = "new institution + early twentieth century; no automatic certification"
    result["generated_utc"] = datetime.now(timezone.utc).isoformat()
    result["candidates"].sort(key=lambda obj: (
        obj["modern_period_classification"] != "UNVERIFIED_20TH_CENTURY_CATEGORY",
        obj["source_id"]))
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--museum", required=True, choices=sorted(MODERN_NEW_MUSEUM_LANES))
    parser.add_argument("--target", type=int, default=100)
    parser.add_argument("--out", type=Path, required=True)
    opt = parser.parse_args()
    result = acquire_leads(opt.museum, target=opt.target)
    opt.out.parent.mkdir(parents=True, exist_ok=True)
    opt.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print("MODERN_MUSEUM_COMMONS_LEADS", opt.museum,
          "source_files", result["candidate_count"],
          "image_assets_integrated", 0)

if __name__ == "__main__":
    main()
