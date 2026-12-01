#!/usr/bin/env python3
"""Integrate only independently decoded Smithsonian images from a staged audit.

Source+bytes SHA256, artist copyright, original catalog IDs and dedicated
provider semantics are independently checked before any app file is replaced.
Never overwrite an existing pinned WebP image from the preexisting gallery.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
from collections import Counter

TARGET = Path("assets/museums/catalog_fasttrack_smithsonian_paintings_20261130_001.json")
COUNTS = Path("test/support/fasttrack_counts.dart")
AUDIT = Path("docs/evidence/ARTDRIFT_SMITHSONIAN_PAINTINGS_IMAGE_RIGHTS_20261130.json")
BASE_CATALOGS = (
    "assets/museums/catalog.json",
    "assets/museums/catalog_global.json",
    "assets/museums/catalog_fasttrack_cleveland_20261129_001.json",
    "assets/museums/catalog_fasttrack_cleveland_20261129_002.json",
    "assets/museums/catalog_fasttrack_cleveland_20261129_003.json",
    "assets/museums/catalog_fasttrack_walters_20261130_001.json",
    "assets/museums/catalog_fasttrack_yale_20261130_001.json",
)

def key(row):
    return (row.get("museum_source"), str(row.get("id")))

def catalog_keys(root: Path):
    seen, pinned = set(), set()
    for rel in BASE_CATALOGS:
        path = root / rel
        content = json.loads(path.read_text())
        if not isinstance(content, list):
            raise ValueError("Existing museum catalog schema drift: " + rel)
        for row in content:
            if not isinstance(row, dict):
                continue
            k = key(row)
            seen.add(k)
            if row.get("bootstrap_asset"):
                pinned.add(k)
    return seen, pinned

def insert_counts(source: str, *, net_new: int, new_pinned: int) -> str:
    fields = (
        ("fastTrackSmithsonianNetNewCount", net_new),
        ("fastTrackSmithsonianNewPinnedCount", new_pinned),
    )
    for name, value in fields:
        source, n = re.subn(
            rf"const int {re.escape(name)} = [0-9]+;",
            f"const int {name} = {value};", source)
        if n != 1:
            raise ValueError("Expected EXACTLY one certified count fixture: " + name)
    return source

def integrate(root: Path, staged: Path) -> dict:
    audit = json.loads((staged / "smithsonian_image_review.json").read_text())
    rows = json.loads((staged / "smithsonian_verified_paintings.json").read_text())
    if not isinstance(rows, list) or not isinstance(audit, dict):
        raise ValueError("Invalid source evidence")
    if len(rows) != audit.get("verified_images") or len(rows) > 100:
        raise ValueError("Mismatched source-audited painting count")
    reviewed = {x["app_id"]: x for x in audit.get("records", [])
                if x.get("status") == "SOURCE_IMAGE_VALIDATED"}
    if len(reviewed) != len(rows):
        raise ValueError("Signed image audit does not match candidates")
    base_keys, pinned_keys = catalog_keys(root)
    approved, hashes, rejected_previous = [], {}, []
    for row in rows:
        k = key(row)
        if row.get("artwork_type_title") != "Painting" or (
                row.get("rights_license") != "CC0" or
                row.get("rights_evidence_url") != "https://www.si.edu/openaccess" or
                row.get("is_public_domain") is not True):
            raise ValueError("Source had no explicit independently reviewed CC0")
        if k[0] != "smithsonian" or (
                row.get("source_identity") != "smithsonian:" + str(row["id"])):
            raise ValueError("Unstable museum source identity")
        att = reviewed.get(row["id"])
        if not att or att["source_id"] != row["museum_native_id"]:
            raise ValueError("Source item ID and image audit do not match")
        thumb_path = staged / "thumbs" / ("smithsonian_" + str(row["id"]) + ".webp")
        payload = thumb_path.read_bytes()
        if (len(payload) > 32000 or payload[:4] != b"RIFF" or
                payload[8:12] != b"WEBP" or
                hashlib.sha256(payload).hexdigest() != att.get("webp_sha256")):
            raise ValueError("Missing or mutated true WebP image")
        if row.get("bootstrap_asset") != (
                "assets/museums/thumbs/smithsonian_" + str(row["id"]) + ".webp"):
            raise ValueError("Unrecognized local image path")
        if k in pinned_keys:
            rejected_previous.append(row["id"])
            continue  # preserve previous locally bundled artwork exactly
        if k in hashes:
            raise ValueError("Duplicate museum source ID")
        # Existing remote-only ID upgrades must retain the old 4500-item
        # color-score identity. Net-new IDs have NO historical pixel score.
        row["pixel_manifest_additive"] = k not in base_keys
        approved.append(row)
        # Re-running the museum source pipeline must not silently rewrite
        # any of the 27 originally verified bundled images or approvals.
        previously=root/row["bootstrap_asset"]
        if previously.is_file() and previously.read_bytes()!=payload:
            raise ValueError("Existing verified Smithsonian image changed")
        hashes[k] = payload
    approved.sort(key=lambda x: x["id"])
    net_new = sum(key(r) not in base_keys for r in approved)
    pinned_added = len(approved)
    if not approved:
        return {"source_candidates": len(rows), "admitted": 0,
                "net_new": 0, "new_pinned": 0,
                "held_prior_pinned": len(rejected_previous),
                "museums": {}, "integration_status": "HOLD_NO_NEW_IMAGES"}
    target = root / TARGET
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(approved, ensure_ascii=False, indent=2) + "\n")
    for record in approved:
        dst = root / record["bootstrap_asset"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(hashes[key(record)])
    counter_path = root / COUNTS
    counter_path.write_text(insert_counts(counter_path.read_text(),
        net_new=net_new, new_pinned=pinned_added))
    report = {
        "schema": "artdrift.smithsonian.integrated_image.v1",
        "source_paintings_verifiably_decoded": len(rows),
        "app_visible_images_admitted": len(approved),
        "new_unique_catalog_ids": net_new,
        "previous_catalog_images_preserved": len(pinned_keys),
        "existing_pinned_ids_skipped": rejected_previous,
        "new_offline_pinned_images": pinned_added,
        "source_policy": "https://www.si.edu/openaccess",
        "source_image_review": audit,
        "museum_counts": dict(sorted(Counter(
            r["museum_name"] for r in approved).items())),
        "exact_source_keys": [r["source_identity"] for r in approved],
    }
    outfile = root / AUDIT
    outfile.parent.mkdir(parents=True, exist_ok=True)
    outfile.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print("SMITHSONIAN_APP_GENUINE_IMAGES", len(approved),
          "NEW_IDS", net_new, "MUSEUMS", len(report["museum_counts"]),
          "NEW_PINNED", pinned_added, flush=True)
    return report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--staged", type=Path, required=True)
    args = parser.parse_args()
    integrate(args.root, args.staged)

if __name__ == "__main__":
    main()
