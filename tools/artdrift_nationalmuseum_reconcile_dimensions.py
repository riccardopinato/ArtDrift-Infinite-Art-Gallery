#!/usr/bin/env python3
"""Correct bundled Nationalmuseum wave-3 preview dimensions from verified WebP bytes.

The Commons/official source-image dimensions are NOT necessarily the 32KB
WebP dimensions. Change only catalogue thumbnail width/height after reading
and hashing every published bitmap. No network, license changes or artwork
admissions are performed.
"""
from __future__ import annotations

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path

from PIL import Image

PACK3 = "assets/museums/catalog_fasttrack_nationalmuseum_20261130_003.json"
PROOF3 = "docs/evidence/ARTDRIFT_NATIONALMUSEUM_WAVE3_SOURCE_IMAGE_RIGHTS_20261130.json"
PACKS12 = (
    "assets/museums/catalog_fasttrack_nationalmuseum_20261130_001.json",
    "assets/museums/catalog_fasttrack_nationalmuseum_20261130_002.json",
)
PDM = "https://creativecommons.org/publicdomain/mark/1.0/"


def reconcile(root: Path, *, check_only: bool = False) -> int:
    root = Path(root)
    destination = root / PACK3
    rows = json.loads(destination.read_text(encoding="utf-8"))
    audit = json.loads((root / PROOF3).read_text(encoding="utf-8"))
    if not isinstance(rows, list) or len(rows) != 99:
        raise ValueError("Expected 99 previously source-verified wave-3 artworks")
    hashes = audit.get("image_sha256_by_id")
    if (not isinstance(hashes, dict) or len(hashes) != 99 or
        audit.get("new_source_artwork_records") != 99 or
        len(audit.get("verified_source_keys") or []) != 99):
        raise ValueError("Incomplete wave-3 published image source audit")
    older = [item["museum_native_id"] for file in PACKS12
             for item in json.loads((root / file).read_text(encoding="utf-8"))]
    if len(older) != 129 or len(set(older)) != 129:
        raise ValueError("Prior two museum waves contain duplicates or changed counts")
    all_ids = set(older)
    expected_ids = set()
    proposed = []
    changes = 0

    # Validate the ENTIRE staged pack before changing any catalogue bytes.
    for row in rows:
        native = row.get("museum_native_id")
        identifier = row.get("id")
        if (not isinstance(native, str) or not native.isdecimal() or
            identifier != 10_000_000_000 + int(native) or
            native in all_ids or
            row.get("source_identity") != "nationalmuseum:" + native or
            row.get("museum_source") != "nationalmuseum" or
            row.get("museum_name") != "Nationalmuseum, Stockholm" or
            row.get("is_public_domain") is not True or
            row.get("rights_license") != "Public Domain" or
            row.get("image_license_url") != PDM):
            raise ValueError("Invalid museum source ID, duplicate or image license")
        all_ids.add(native)
        expected_ids.add(str(identifier))
        asset = f"assets/museums/thumbs/nationalmuseum_{identifier}.webp"
        if row.get("bootstrap_asset") != asset:
            raise ValueError("Source asset path mismatch")
        data = (root / asset).read_bytes()
        if (not 250 <= len(data) <= 32000 or data[:4] != b"RIFF" or
            data[8:12] != b"WEBP" or
            hashlib.sha256(data).hexdigest() != hashes.get(str(identifier))):
            raise ValueError("Source WebP SHA256 or byte budget mismatch")
        with Image.open(BytesIO(data)) as image:
            image.load()
            if image.format != "WEBP":
                raise ValueError("Bundled bitmap is not valid decoded WEBP")
            width, height = image.size
        prior = row.get("thumbnail")
        if (not isinstance(prior, dict) or
            not isinstance(prior.get("width"), int) or
            not isinstance(prior.get("height"), int) or
            prior["width"] <= 0 or prior["height"] <= 0 or
            width < 90 or height < 90 or width > 480 or height > 480 or
            abs(width / height - prior["width"] / prior["height"]) > 0.02):
            raise ValueError("Source preview geometry mismatch")
        proposed.append((row, width, height))
        if (prior["width"], prior["height"]) != (width, height):
            changes += 1
    if expected_ids != set(hashes):
        raise ValueError("WebP source proofs are incomplete or have extra IDs")
    if len(all_ids) != 228:
        raise ValueError("Three-wave native-ID deduplication failed")
    if check_only and changes:
        raise ValueError(f"{changes} incorrect source-vs-WebP thumbnail dimensions")
    if changes:
        for row, width, height in proposed:
            row["thumbnail"] = {"width": width, "height": height}
        destination.write_text(
            json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print("NATIONALMUSEUM_WAVE3_SOURCE_IMAGE_HASHES_VERIFIED", len(rows),
          "DIMENSIONS_CORRECTED", changes, "ACTUAL_WEBP_PIXELS", True, flush=True)
    return changes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    reconcile(args.root, check_only=args.check_only)
