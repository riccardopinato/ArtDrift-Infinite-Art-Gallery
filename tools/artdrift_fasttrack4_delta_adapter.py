#!/usr/bin/env python3
"""Art Drift-only source/locales delta pilot; never touches shared Drift Core.

Consumes the existing 100 Walters editorial drafts only. Existing approved
runtime catalog and image-rights gate are never modified or inferred from copy.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
LANGS = ("en", "it", "es", "fr", "de", "pt")
CORE = ROOT / "build/fasttrack4_core/capability/fasttrack4"
SOURCE = ROOT / "assets/gallery/editorial_walters_6lang.json"
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\Z")


def adapt(row: dict) -> dict:
    key = row.get("sourceKey")
    if not isinstance(key, str) or ":" not in key:
        raise ValueError("Unknown museum identity")
    source, native = key.split(":", 1)
    if not ID.fullmatch(source) or not ID.fullmatch(native):
        raise ValueError("Unsafe museum/native ID")
    fingerprint = row.get("sourceFingerprint")
    if not isinstance(fingerprint, str) or len(fingerprint) != 64:
        raise ValueError("Missing source fingerprint")
    locales = row.get("locales")
    if not isinstance(locales, dict):
        raise ValueError("Missing six-locale source draft")
    return {
        "id": source + "_" + native,
        "status": "REVIEWED" if row.get("editorialReviewApproved") else "DRAFT",
        "approvedForRuntime": False,
        "canonical": {
            "sourceKey": key, "facts": row.get("sourceFacts"),
            "sourceFactChecked": row.get("sourceFactChecked"),
            "reviewMethod": row.get("reviewMethod"),
            "reviewedBy": row.get("reviewedBy"),
            "reviewEvidence": row.get("reviewEvidence"),
            "editorialReviewApproved": row.get("editorialReviewApproved"),
            "translationReviewed": row.get("translationReviewed")
        },
        "sources": [{"ref": row.get("reviewEvidence") or "assets/gallery/editorial_walters_6lang.json"}],
        "rights": {"imageRightsCertifiedByAdapter": False,
                   "imageLicenseAndOriginalSourceRemainMandatory": True,
                   "consumer": "ArtDriftOnly"},
        "sourceRevision": fingerprint,
        "locales": {lang: locales.get(lang) for lang in LANGS}
    }


def records(root: Path = ROOT) -> list[dict]:
    data = json.loads((root / "assets/gallery/editorial_walters_6lang.json").read_text(
        encoding="utf-8"))
    if data.get("schemaVersion") != 1 or not isinstance(data.get("records"), list):
        raise ValueError("Unsupported Walters editorial source")
    return [adapt(row) for row in data["records"]]


def run(root: Path = ROOT, engine_dir: Path = CORE,
        previous: Path | None = None, out: Path | None = None) -> dict:
    sys.path.insert(0, str(engine_dir))
    from fasttrack4_engine import inventory, plan, stage, canonical
    current = inventory(records(root))
    older = json.loads(previous.read_text(encoding="utf-8"))["inventory"] if previous else None
    diff = plan(older, current)
    destination = out or root / "build/fasttrack4_art"
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "report.json").write_bytes(canonical({
        "app": "ArtDrift", "mode": "SOURCE_ONLY_NO_PUBLISH",
        "inventory": current, "plan": diff,
        "imageRightsCertified": False,
        "galleryDriftAffected": False,
        "sharedDriftCoreModified": False,
        "artworkCatalogModified": False,
        "qwenInferencePerformed": False
    }) + b"\n")
    stage(diff, destination / "cohorts")
    print("ARTDRIFT_FASTTRACK4", json.dumps({
        "validArtwork": current["valid"], "held": current["heldCount"],
        "affectedLocales": len(diff["affected"]), "reused": diff["reused"],
        "imageRightsCertified": False, "runtimeChanged": False
    }, sort_keys=True))
    return {"inventory": current, "plan": diff}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--engine-dir", type=Path, default=CORE)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    run(args.root.resolve(), args.engine_dir.resolve(), args.previous, args.out)


if __name__ == "__main__":
    main()
