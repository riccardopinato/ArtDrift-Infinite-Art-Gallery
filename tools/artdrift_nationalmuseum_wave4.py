#!/usr/bin/env python3
"""Fast Track 3.0 MASSIVO: Nationalmuseum fourth independent 100-image wave.

Reuses the primary museum-contributed LIDO CC0 record and independently
Public Domain-marked Commons photograph gate. Deduplicates all 228 previously
published Stockholm museum-native IDs, hashes actual WebP bytes, imports only
after current per-file image rights and decoded pixel checks. Idempotent
on previously published images. Never claims a new museum or uncertified art.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

from PIL import Image

from artdrift_nationalmuseum_acquire import build
from artdrift_nationalmuseum_integrate import EXISTING, import_verified

PACKS = tuple(
    f"assets/museums/catalog_fasttrack_nationalmuseum_20261130_00{i}.json"
    for i in (1, 2, 3)
)
PACK4 = "assets/museums/catalog_fasttrack_nationalmuseum_20261201_004.json"
AUDIT4 = "docs/evidence/ARTDRIFT_NATIONALMUSEUM_WAVE4_SOURCE_IMAGE_RIGHTS_20261201.json"
HOLD4 = "docs/evidence/ARTDRIFT_NATIONALMUSEUM_WAVE4_SOURCE_HOLD_20261201.json"
PDM = "https://creativecommons.org/publicdomain/mark/1.0/"


def previously_published(root):
    native = set()
    for path in PACKS:
        rows = json.loads((root / path).read_text(encoding="utf-8"))
        if not isinstance(rows, list) or not rows:
            raise ValueError("Missing or empty previously published museum wave: " + path)
        for row in rows:
            key = row.get("museum_native_id")
            if (not isinstance(key, str) or not key.isdecimal() or
                row.get("museum_source") != "nationalmuseum" or
                row.get("source_identity") != "nationalmuseum:" + key or
                row.get("id") != 10_000_000_000 + int(key) or key in native):
                raise ValueError("Source-native duplicate or changed identity in a previous wave")
            native.add(key)
    if len(native) != 228:
        raise ValueError("Expected 228 unique previously verified museum identities")
    return native


def update_counts(content, amount):
    for key in ("fastTrackNationalmuseumWave4NetNewCount",
                "fastTrackNationalmuseumWave4PinnedCount"):
        content, n = re.subn(
            rf"const int {re.escape(key)} = [0-9]+;",
            f"const int {key} = {amount};", content,
        )
        if n != 1:
            raise ValueError("Wave4 count marker missing or duplicated: " + key)
    return content


def verify_existing(root, excluded):
    if not (root / AUDIT4).is_file():
        return False
    rows = json.loads((root / PACK4).read_text(encoding="utf-8"))
    audit = json.loads((root / AUDIT4).read_text(encoding="utf-8"))
    hashes = audit.get("image_sha256_by_id") or {}
    if (not rows or not isinstance(rows, list) or len(rows) != len(hashes) or
        len(rows) > 100 or audit.get("new_source_artwork_records") != len(rows)):
        raise ValueError("Existing wave4 rights and image source evidence mismatched")
    existing = set()
    for row in rows:
        native = row.get("museum_native_id")
        if (not isinstance(native, str) or not native.isdecimal() or
            native in excluded or native in existing or
            row.get("id") != 10_000_000_000 + int(native) or
            row.get("source_identity") != "nationalmuseum:" + native or
            row.get("museum_source") != "nationalmuseum" or
            row.get("rights_license") != "Public Domain" or
            row.get("image_license_url") != PDM):
            raise ValueError("Wave4 published native identity/rights mismatch")
        existing.add(native)
        bitmap = root / row["bootstrap_asset"]
        raw = bitmap.read_bytes()
        if (not 250 <= len(raw) <= 32000 or raw[:4] != b"RIFF" or
            raw[8:12] != b"WEBP" or
            hashlib.sha256(raw).hexdigest() != hashes.get(str(row["id"]))):
            raise ValueError("Wave4 bitmap SHA256 drift")
        with Image.open(bitmap) as image:
            image.load()
            if image.format != "WEBP" or image.size != (
                row["thumbnail"]["width"], row["thumbnail"]["height"]
            ):
                raise ValueError("Wave4 actual pixels disagree with catalogue")
    if len(excluded | existing) != 228 + len(existing):
        raise ValueError("Existing fourth wave collides with first three")
    print("FASTTRACK3_WAVE4_ALREADY_VERIFIED",
          len(existing), "PREVIOUS", len(excluded), flush=True)
    return True


def execute(root: Path, staged: Path):
    root, staged = Path(root), Path(staged)
    exclude = previously_published(root)
    if verify_existing(root, exclude):
        return 0
    report = build(
        staged, target=100, max_pages=40, workers=8, excluded_ids=exclude
    )
    actual = report["verified_webp_paintings"]
    if actual == 0:
        note = {"schema": "artdrift.nationalmuseum.wave4.hold.v1",
                "new_artworks": 0, "source_only": True, "previous_works": len(exclude),
                "source_statuses": report.get("source_statuses", {}),
                "candidate_source_pages": len(report.get("commons_pages", [])),
                "reason": "No decoded source-image public-domain new artwork",
                "source_image_audit": "build/nationalmuseum/wave4/nationalmuseum_source_image_audit.json"}
        dest = root / HOLD4
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(note, indent=2) + "\n", encoding="utf-8")
        print("FASTTRACK3_WAVE4_SOURCE_HOLD_NO_NEW_IMAGES",flush=True)
        return 0
    result = import_verified(
        root, staged, output_source=PACK4, output_audit=AUDIT4,
        existing_files=EXISTING + list(PACKS),
        count_updater=update_counts, new_museums=0
    )
    added = result["integrated"]
    if not 1 <= added <= 100:
        raise ValueError("Unbounded source-verified new museum bitmap count")
    assert len(json.loads((root / PACK4).read_text())) == added
    verify_existing(root, exclude)
    print("FASTTRACK3_WAVE4_REAL_IMAGE_BACKED_PAINTINGS", added, flush=True)
    return added


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path("."))
    p.add_argument("--out", type=Path, default=Path("build/nationalmuseum/wave4"))
    args = p.parse_args()
    execute(args.root, args.out)
