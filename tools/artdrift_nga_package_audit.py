#!/usr/bin/env python3
"""Verify the *built* ArtDrift NGA assets against original source checksums.

No downloading, approvals or remote calls. Read-only and fail-closed.
Accept either an Android APK (ZIP) or a compiled Flutter Web directory.
"""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

CATALOG = "assets/museums/catalog_fasttrack_modern_nga_20261202.json"
EDITORIAL = "assets/gallery/editorial_nga_modern_6lang.json"
PROOF = "docs/evidence/ARTDRIFT_FT43_NGA_MODERN_20261202.json"
HOLD_NATIVE_IDS = frozenset({"46631", "46615", "46616", "76206", "52350", "195681", "57652"})
HOLD_FILENAMES = frozenset("ngamodern_" + str(18_000_000_000 + int(native)) + ".webp" for native in HOLD_NATIVE_IDS)
EXPECTED_TOTAL = 150
EXPECTED_RELEASED = 143


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def source_manifest(root):
    root = Path(root)
    rows = json.loads((root / CATALOG).read_text(encoding="utf-8"))
    manifest = json.loads((root / PROOF).read_text(encoding="utf-8"))
    editorial = json.loads((root / EDITORIAL).read_text(encoding="utf-8"))
    assert len(rows) == len(manifest["image_evidence"]) == EXPECTED_TOTAL
    assert len(editorial["records"]) == EXPECTED_RELEASED
    proof = {item["source_identity"]: item for item in manifest["image_evidence"]}
    assert len(proof) == EXPECTED_TOTAL
    expected = {}
    held = []
    for row in rows:
        native = row["museum_native_id"]
        key = row["source_identity"]
        assert key == "ngamodern:" + native and key in proof
        if native in HOLD_NATIVE_IDS:
            assert row["bootstrap_asset"] == ""
            assert row["commercially_approved"] is False
            assert row["worldwide_distribution_reviewed"] is False
            held.append(key)
            continue
        assert row["commercially_approved"] is True
        assert row["worldwide_distribution_reviewed"] is True
        path = row["bootstrap_asset"]
        assert path.startswith("assets/museums/thumbs/ngamodern_")
        assert path.endswith(".webp") and path not in expected
        expected[path] = proof[key]["thumbnail_sha256"]
    assert set(held) == {"ngamodern:" + native for native in HOLD_NATIVE_IDS}
    assert len(expected) == EXPECTED_RELEASED
    assert {rec["sourceKey"] for rec in editorial["records"]} == {
        row["source_identity"] for row in rows if row["commercially_approved"] is True}
    return expected, sha256((root / CATALOG).read_bytes()), sha256(
        (root / EDITORIAL).read_bytes())


def check_apk(root, apk):
    expected, catalog_hash, editorial_hash = source_manifest(root)
    apk = Path(apk)
    assert apk.is_file(), f"APK missing: {apk}"
    with ZipFile(apk) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)), "Duplicate zip member paths"
        assert not any(name.endswith("/" + held) or name == held
                       for name in names for held in HOLD_FILENAMES), "NGA HOLD bundled"
        prefix = "assets/flutter_assets/"
        actual = {name[len(prefix):] for name in names
                  if name.startswith(prefix + "assets/museums/thumbs/ngamodern_")
                  and name.endswith(".webp")}
        assert actual == set(expected), (
            f"APK NGA files missing={sorted(set(expected)-actual)} "
            f"extra={sorted(actual-set(expected))}")
        for path, digest in expected.items():
            data = archive.read(prefix + path)
            assert sha256(data) == digest, f"APK bitmap checksum drift: {path}"
            assert data[:4] == b"RIFF" and data[8:12] == b"WEBP"
        assert sha256(archive.read(prefix + CATALOG)) == catalog_hash
        assert sha256(archive.read(prefix + EDITORIAL)) == editorial_hash
    return {"package": str(apk), "package_sha256": sha256(apk.read_bytes()),
            "format": "apk", "source_verified_nGA_webps": EXPECTED_RELEASED,
            "held_webps_in_package": 0, "source_catalog_sha256": catalog_hash,
            "editorial_sha256": editorial_hash, "rights_gate": "BINARY_HOLD_EXCLUDED"}


def check_web(root, website):
    expected, catalog_hash, editorial_hash = source_manifest(root)
    target = Path(website) / "assets"
    assert target.is_dir(), f"Web assets folder missing: {target}"
    assert not any(f.name in HOLD_FILENAMES for f in target.rglob("*.webp")), (
        "NGA HOLD bundled into Web")
    actual = {f.relative_to(target).as_posix() for f in
              (target / "assets/museums/thumbs").glob("ngamodern_*.webp")}
    assert actual == set(expected), (
        f"Web NGA files missing={sorted(set(expected)-actual)} "
        f"extra={sorted(actual-set(expected))}")
    for path, digest in expected.items():
        data = (target / path).read_bytes()
        assert sha256(data) == digest, f"Web bitmap checksum drift: {path}"
        assert data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    assert sha256((target / CATALOG).read_bytes()) == catalog_hash
    assert sha256((target / EDITORIAL).read_bytes()) == editorial_hash
    return {"package": str(website), "format": "web",
            "source_verified_nGA_webps": EXPECTED_RELEASED,
            "held_webps_in_package": 0, "source_catalog_sha256": catalog_hash,
            "editorial_sha256": editorial_hash, "rights_gate": "BINARY_HOLD_EXCLUDED"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("."))
    destination = parser.add_mutually_exclusive_group(required=True)
    destination.add_argument("--apk", type=Path)
    destination.add_argument("--web", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    data = check_apk(args.root, args.apk) if args.apk else (
        check_web(args.root, args.web))
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print("NGA_BUILT_BINARY_RIGHTS_GATE_PASS", json.dumps(data, sort_keys=True))


if __name__ == "__main__":
    main()
