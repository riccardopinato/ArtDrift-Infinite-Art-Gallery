#!/usr/bin/env python3
"""Fail-closed compact 'Opere simili' index from fully adjudicated research.

Never promotes metadata suggestions or 'same artist' into visual approval.
The output is NOT a deployed asset; caller must separately approve release.
"""
import argparse
import csv
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

MODEL_SHA256 = "bbbb4c51a55a53905af1daec995ca1aae355046f8839bb8c9f5ce9271394bc40"
SOURCE_PATTERN = re.compile(r"^[a-z][a-z0-9_]*:[0-9]+$")
CANDIDATE_COLUMNS = (
    "source_key", "target_key", "rank", "cosine",
    "source_title", "target_title", "source_artist", "target_artist",
    "same_artist", "shared_title_tokens", "metadata_support",
    "visual_review", "reviewer", "review_evidence",
    "model_redistribution", "image_rights_gate", "decision",
)
SUPPORTED_VISUAL_REVIEWS = {"STRONG", "ACCEPTABLE", "REJECT"}
SUPPORTED_DECISIONS = {"APPROVE", "REJECT"}


def load_csv(path: Path):
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if tuple(reader.fieldnames or ()) != CANDIDATE_COLUMNS:
            raise ValueError("Unexpected 216-pair review schema")
        rows = list(reader)
    if len(rows) != 216:
        raise ValueError("Exactly 216 candidate pair rows are required")
    identities = [(r["source_key"], r["target_key"]) for r in rows]
    if len(set(identities)) != len(identities):
        raise ValueError("Duplicate candidate pair")
    if len({r["source_key"] for r in rows}) != 72:
        raise ValueError("Expected 72 distinct source paintings")
    groups = {}
    for row in rows:
        src, dst = row["source_key"], row["target_key"]
        if not SOURCE_PATTERN.fullmatch(src) or not SOURCE_PATTERN.fullmatch(dst) or src == dst:
            raise ValueError("Invalid source/target identities")
        if row["rank"] not in ("1", "2", "3"):
            raise ValueError("Invalid candidate rank")
        try:
            score = float(row["cosine"])
        except (ValueError, TypeError) as err:
            raise ValueError("Invalid cosine") from err
        if not math.isfinite(score) or not -1.0 <= score <= 1.0:
            raise ValueError("Invalid cosine range")
        groups.setdefault(src, []).append(int(row["rank"]))
    if any(sorted(ranks) != [1, 2, 3] for ranks in groups.values()):
        raise ValueError("Each source must have three unique ranks")
    return rows


def verify_rights_and_model(model_clearance, artwork_clearance, reviewed_pairs):
    if (model_clearance.get("model_id") != "TAI-036"
            or model_clearance.get("model_sha256") != MODEL_SHA256
            or model_clearance.get("redistribution_approved") is not True
            or not model_clearance.get("license_evidence_url")
            or not model_clearance.get("reviewer")
            or not model_clearance.get("review_reference")):
        raise ValueError("Original model/derived-index distribution rights HOLD")
    if (artwork_clearance.get("schema_version") != 1
            or not isinstance(artwork_clearance.get("artworks"), dict)):
        raise ValueError("Missing versioned artwork rights ledger")
    rights = artwork_clearance["artworks"]
    relevant = {key for row in reviewed_pairs if row["decision"] == "APPROVE"
                for key in (row["source_key"], row["target_key"])}
    for key in relevant:
        record = rights.get(key)
        if not isinstance(record, dict) or not all(
                record.get(field) is True for field in (
                    "commercially_approved", "provenance_verified",
                    "worldwide_distribution_reviewed", "derived_index_approved")):
            raise ValueError(f"Image and derived-feature rights HOLD: {key}")
        if (not record.get("rights_evidence_url")
                or not record.get("rights_reviewer")
                or not record.get("rights_review_reference")):
            raise ValueError(f"Missing per-image documentary rights: {key}")


def build_index(screen_rows, reviewed_rows, model_clearance, artwork_clearance):
    screen = {(x["source_key"], x["target_key"]): x for x in screen_rows}
    if set(screen) != {(x["source_key"], x["target_key"]) for x in reviewed_rows}:
        raise ValueError("Review and research identity sets diverge")
    result = {}
    approved = []
    for row in reviewed_rows:
        key = (row["source_key"], row["target_key"])
        initial = screen[key]
        # All machine-generated evidence must be immutable during human review.
        for field in CANDIDATE_COLUMNS[:11]:
            if row[field] != initial[field]:
                raise ValueError(f"Research row changed during review: {key}")
        if row["decision"] not in SUPPORTED_DECISIONS:
            raise ValueError("Every one of 216 pairs must have a review decision")
        if row["visual_review"] not in SUPPORTED_VISUAL_REVIEWS:
            raise ValueError("Every pair needs a human visual-quality rating")
        if not row["reviewer"] or not row["review_evidence"]:
            raise ValueError("Missing independent review provenance")
        if row["decision"] == "APPROVE":
            if row["visual_review"] == "REJECT":
                raise ValueError("Rejected visual similarity cannot be approved")
            approved.append(row)
        elif row["visual_review"] != "REJECT":
            raise ValueError("Rejected pair requires explicit negative review")
    if not approved:
        raise ValueError("No explicitly approved visual matches — no index")
    verify_rights_and_model(model_clearance, artwork_clearance, reviewed_rows)
    for row in approved:
        if row["model_redistribution"] != "CLEARED" or row["image_rights_gate"] != "CLEARED":
            raise ValueError("Approved pair still has explicit rights HOLD")
        key = row["source_key"]
        score = int(round(float(row["cosine"]) * 10000))
        result.setdefault(key, []).append(
            (int(row["rank"]), row["target_key"], score))
    neighbors = {}
    for key, items in sorted(result.items()):
        entries = sorted(items)
        # 3 candidate rankings maximum: no implicit additions or inferences.
        neighbors[key] = [[target, score] for _, target, score in entries]
    return {
        "schema_version": 1,
        "type": "human_reviewed_compact_tai036_neighbors",
        "model_id": "TAI-036",
        "model_sha256": MODEL_SHA256,
        "scale": 10000,
        "reviewed_pair_count": 216,
        "approved_pair_count": len(approved),
        "neighbors": neighbors,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screen", required=True, type=Path)
    parser.add_argument("--review", required=True, type=Path)
    parser.add_argument("--model-clearance", required=True, type=Path)
    parser.add_argument("--artwork-clearance", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    inputs = (args.screen, args.review, args.model_clearance,
              args.artwork_clearance)
    if any(output == p.resolve() for p in inputs):
        raise ValueError("Never overwrite the evidence/input ledger")
    screen = load_csv(args.screen)
    reviewed = load_csv(args.review)
    model = json.loads(args.model_clearance.read_text(encoding="utf-8"))
    artwork = json.loads(args.artwork_clearance.read_text(encoding="utf-8"))
    content = build_index(screen, reviewed, model, artwork)
    content["evidence_sha256"] = {
        label: hashlib.sha256(path.read_bytes()).hexdigest()
        for label, path in zip(("screen", "review", "model_clearance",
                                "artwork_clearance"), inputs)
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(output.name + ".tmp")
    temporary.write_text(json.dumps(content, ensure_ascii=False,
                                    sort_keys=True, separators=(",", ":")) + "\n",
                         encoding="utf-8")
    temporary.replace(output)
    print(f"TAI036_AUTHORIZED_COMPACT_INDEX: "
          f"{content['approved_pair_count']} human-reviewed pairs "
          f"across {len(content['neighbors'])} source paintings")


if __name__ == "__main__":
    main()
