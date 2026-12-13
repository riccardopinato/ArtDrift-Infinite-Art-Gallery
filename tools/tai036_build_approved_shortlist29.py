#!/usr/bin/env python3
"""Build a licensed compact index from 29 high-res-reviewed candidates only.

Unlike the 216-all-pairs experimental builder, this explicitly reviews the
selected 29 pairs; none of 187 remaining candidates is silently approved.
Fails closed until original 843px AIC verification, model license and image
derivative-rights documentary ledgers actually exist.
"""
import argparse
import hashlib
import json
from pathlib import Path

from tools.tai036_build_approved_neighbors import (
    MODEL_SHA256, load_csv, verify_rights_and_model,
)


def build_shortlist_index(shortlist, screen_rows, reviews, highres, aic,
                          model_clearance, artwork_clearance):
    if (shortlist.get("type") != "research_shortlist_only_NOT_AUTHORIZED"
            or shortlist.get("release_enabled") is not False
            or shortlist.get("selected_directional_count") != 29):
        raise ValueError("Invalid 29-candidate research shortlist")
    candidate_links = {
        (source, target)
        for source, targets in shortlist["neighbors"].items()
        for target in targets
    }
    if len(candidate_links) != 29:
        raise ValueError("Expected 29 distinct source-directed pairs")
    original_scores = {
        (row["source_key"], row["target_key"]): row
        for row in screen_rows
    }
    if not candidate_links.issubset(original_scores):
        raise ValueError("Shortlist not traceable to original 216 model results")
    if len(reviews) != 29 or {
            (row.get("source"), row.get("target"))
            for row in reviews} != candidate_links:
        raise ValueError("Exactly 29 independently reviewed pairs required")
    if (highres.get("type") != "TAI036_29_highres_official_source_research"
            or highres.get("images_verified") != 29
            or highres.get("relationships_verified") != 29
            or highres.get("model_sha256") != MODEL_SHA256
            or highres.get("release_ready") is not False
            or highres.get("model_and_derived_rights_approved") is not False):
        raise ValueError("No complete lawful 29-image highres source validation")
    if (aic.get("official_records_verified") != 29
            or aic.get("commercial_derived_index_legal_clearance") is not False
            or not isinstance(aic.get("records"), dict)
            or len(aic["records"]) != 29
            or any(
                record.get("official_api_record_confirmed") is not True
                or record.get("official_is_public_domain") is not True
                for record in aic["records"].values()
            )):
        raise ValueError("AIC rights provenance incomplete")
    high_pairs = {
        (r["source_key"], r["target_key"]): r
        for r in highres.get("comparisons", [])
    }
    if set(high_pairs) != candidate_links:
        raise ValueError("Highres source pairs changed")
    allowed = []
    for row in reviews:
        key = (row["source"], row["target"])
        source = original_scores[key]
        original_src = highres["source_proofs"].get(key[0])
        original_dst = highres["source_proofs"].get(key[1])
        if not original_src or not original_dst:
            raise ValueError("Highres data missing for reviewed pair")
        if (row.get("source_image") != original_src["official_iiif_url"]
                or row.get("target_image") != original_dst["official_iiif_url"]):
            raise ValueError("Review image URL does not match verified source")
        if (row.get("rating") not in {"STRONG", "ACCEPTABLE", "REJECT"}
                or not row.get("reviewer")
                or not row.get("evidence")
                or not str(row["evidence"]).startswith("https://")):
            raise ValueError("Missing complete human assessment or evidence")
        if row.get("status") != "NOT_INDEPENDENTLY_REVIEWED":
            raise ValueError("Unexpected source review status mutation")
        if row["rating"] != "REJECT":
            allowed.append({
                "source_key": key[0], "target_key": key[1],
                "decision": "APPROVE",
            })
    if not allowed:
        raise ValueError("No approved highres review pair")
    verify_rights_and_model(model_clearance, artwork_clearance, allowed)
    neighbors = {}
    for pair in sorted(allowed, key=lambda x: (
            x["source_key"], int(original_scores[
                (x["source_key"], x["target_key"])]["rank"]))):
        s,t=pair["source_key"],pair["target_key"]
        cosine = float(original_scores[(s,t)]["cosine"])
        neighbors.setdefault(s, []).append([t, int(round(cosine * 10000))])
    if len(neighbors) > 29 or any(len(v) > 3 for v in neighbors.values()):
        raise ValueError("Impossible reviewed-neighbor count")
    return {
        "schema_version": 1,
        "type": "human_reviewed_compact_tai036_neighbors",
        "model_id": "TAI-036",
        "model_sha256": MODEL_SHA256,
        "scale": 10000,
        "screened_pair_count": 216,
        "reviewed_pair_count": 29,
        "approved_pair_count": len(allowed),
        "neighbors": neighbors,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("shortlist", "screen", "review", "highres", "aic",
                 "model_clearance", "artwork_clearance", "output"):
        parser.add_argument("--" + name.replace("_", "-"),
                            required=True, type=Path)
    args = parser.parse_args()
    inputs = {
        "shortlist": args.shortlist, "screen": args.screen,
        "review": args.review, "highres": args.highres, "aic": args.aic,
        "model_clearance": args.model_clearance,
        "artwork_clearance": args.artwork_clearance,
    }
    if args.output.resolve() in {path.resolve() for path in inputs.values()}:
        raise ValueError("Output cannot overwrite source evidence")
    shortlist = json.loads(args.shortlist.read_text(encoding="utf-8"))
    rows = load_csv(args.screen)
    reviews = json.loads(args.review.read_text(encoding="utf-8"))
    highres = json.loads(args.highres.read_text(encoding="utf-8"))
    aic = json.loads(args.aic.read_text(encoding="utf-8"))
    model = json.loads(args.model_clearance.read_text(encoding="utf-8"))
    artwork = json.loads(args.artwork_clearance.read_text(encoding="utf-8"))
    index = build_shortlist_index(
        shortlist, rows, reviews, highres, aic, model, artwork)
    index["evidence_sha256"] = {
        key: hashlib.sha256(path.read_bytes()).hexdigest()
        for key, path in inputs.items()
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temp = args.output.with_name(args.output.name + ".tmp")
    temp.write_text(json.dumps(index, sort_keys=True,
                               separators=(",", ":")) + "\n",
                    encoding="utf-8")
    temp.replace(args.output)
    print("TAI036_29_APPROVED_COMPACT_INDEX_BUILT",
          index["approved_pair_count"], len(index["neighbors"]))


if __name__ == "__main__":
    main()
