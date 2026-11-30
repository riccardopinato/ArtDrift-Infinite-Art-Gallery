#!/usr/bin/env python3
"""Promotion gate from Qwen review artifacts into Flutter editorial JSON.

Never publishes from the model's REVIEW_PENDING state alone.
Requires an individually recorded decision attesting source-factual and
six-language editorial review. This tool does not authenticate a reviewer.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path

import artdrift_qwen_pilot as pilot

APP_ASSET = pilot.ROOT / "assets/gallery/editorial_approved.json"


def checked_approval(decision):
    required = ("source_key", "decision", "reviewer", "reviewed_at",
                "review_evidence", "source_fact_checked",
                "six_locale_translation_checked")
    if not isinstance(decision, dict) or set(decision) != set(required):
        raise ValueError("Decision requires exactly the seven review fields")
    if decision["decision"] not in ("APPROVE", "HOLD", "REJECT"):
        raise ValueError("Invalid manual review decision")
    if not isinstance(decision["source_key"], str):
        raise ValueError("Invalid source key")
    if not isinstance(decision["reviewer"], str) or not decision["reviewer"].strip():
        raise ValueError("A named reviewer is required")
    if (not isinstance(decision["review_evidence"], str) or
        not (decision["review_evidence"].startswith("https://") or
             decision["review_evidence"].startswith("docs/"))):
        raise ValueError("Durable review evidence link/path required")
    try:
        when = datetime.fromisoformat(decision["reviewed_at"])
        if when.tzinfo is None:
            raise ValueError("Review time must be timezone aware")
    except (ValueError, TypeError) as exc:
        raise ValueError("Invalid reviewed_at ISO timestamp") from exc
    for field in ("source_fact_checked", "six_locale_translation_checked"):
        if type(decision[field]) is not bool:
            raise ValueError("Invalid reviewed boolean " + field)
    if decision["decision"] == "APPROVE" and not (
        decision["source_fact_checked"] and
        decision["six_locale_translation_checked"]):
        raise ValueError("Approval cannot precede both reviews")
    return decision


def promote(manifest, repaired_dir, decisions, semantic_report):
    qa = pilot.read_json(semantic_report)
    if (qa.get("mode") != "OFFLINE" or qa.get("recordCount") != 100 or
        qa.get("comparisonCount") != 500 or
        qa.get("certification") != "NOT_CERTIFIED" or
        qa.get("semanticModelActuallyUsed") is not False):
        raise ValueError("Missing or incompatible central offline QA record")
    log = pilot.read_json(decisions)
    if not isinstance(log, list) or not log:
        raise ValueError("No human/independent editorial decisions: never auto-publish")
    source_index = {item["source_key"]: item for item in manifest["artworks"]}
    seen = set()
    exported = []
    for raw in log:
        d = checked_approval(raw)
        key = d["source_key"]
        if key not in source_index or key in seen:
            raise ValueError("Unknown or duplicate editorial decision " + key)
        seen.add(key)
        if d["decision"] != "APPROVE":
            continue
        item = source_index[key]
        path = pilot.record_path(repaired_dir, item)
        if not path.is_file():
            raise ValueError("Missing produced draft for manually approved item")
        record = pilot.read_json(path)
        prompt_hash = hashlib.sha256(
            pilot.prompt_for(item).encode("utf-8")).hexdigest()
        if (record.get("source_key") != key or
            record.get("schema_version") != pilot.SCHEMA or
            record.get("source_fingerprint") != pilot.source_fingerprint(item) or
            record.get("prompt_sha256") != prompt_hash or
            record.get("status") != "REVIEW_PENDING" or
            pilot.validate_draft(item, record.get("draft"))):
            raise ValueError("Model/source integrity or basic lint failed " + key)
        exported.append({
            "sourceKey": key, "status": "APPROVED",
            "sourceFingerprint": pilot.source_fingerprint(item),
            "sourceFactChecked": True,
            "translationReviewed": True,
            "editorialReviewApproved": True,
            "reviewedBy": d["reviewer"],
            "reviewEvidence": d["review_evidence"],
            "locales": record["draft"]["locales"],
        })
    if not exported:
        raise ValueError("No source-checked six-locale records explicitly approved")
    return {
        "schemaVersion": 1, "reviewMode": "CURATED_MANUAL",
        "records": sorted(exported, key=lambda x: x["sourceKey"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repaired", type=Path, required=True)
    parser.add_argument("--decisions", type=Path, required=True)
    parser.add_argument("--semantic-report", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=APP_ASSET)
    args = parser.parse_args()
    manifest, _ = pilot.inspect_manifest()
    candidate = promote(manifest, args.repaired, args.decisions,
                        args.semantic_report)
    pilot.atomic_json(args.out, candidate)
    print("APPROVED_EDITORIAL_ASSET_WRITTEN", args.out,
          "source_reviewed", len(candidate["records"]),
          "not_a_rights_or_museum_certification")


if __name__ == "__main__":
    main()
