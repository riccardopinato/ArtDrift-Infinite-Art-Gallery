#!/usr/bin/env python3
"""Wave 1-B: deterministic first-party museum evidence gate over 52 HOLD works.

The five reviewed candidates are source evidence, never automatic approval.
A museum-wide reuse policy and a third-party Commons license claim cannot
authorize an individual photograph. No Flutter catalog writes take place.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

RESEARCH_SCHEMA = "artdrift.fasttrack4.wave1b.first_party_research.v1"
QUEUE_SCHEMA = "artdrift.fasttrack4.wave1.official_review_queue.v1"
REPORT_SCHEMA = "artdrift.fasttrack4.wave1b.review_gate.v1"
EXPECTED = 52
PRIORITY = 5
FIRST_PARTY_HOSTS = {
    "yalemuseum_newhaven": "artgallery.yale.edu",
    "national_gallery_ireland": "onlinecollection.nationalgallery.ie",
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def official_url(url: object, museum_key: str) -> bool:
    if not isinstance(url, str):
        return False
    try:
        parts = urlsplit(url)
        return (parts.scheme == "https"
                and parts.hostname == FIRST_PARTY_HOSTS[museum_key]
                and parts.username is None and parts.password is None
                and parts.port in (None, 443) and not parts.fragment)
    except (ValueError, KeyError):
        return False


def review(queue: dict, evidence: dict) -> dict:
    require(queue.get("schema") == QUEUE_SCHEMA
            and queue.get("source_only") is True
            and queue.get("distinct_painting_review_tasks") == EXPECTED
            and queue.get("new_app_artworks_added") == 0
            and queue.get("new_museums_added") == 0,
            "Source-only queue provenance mismatch")
    items = queue.get("review_items")
    require(isinstance(items, list) and len(items) == EXPECTED,
            "Invalid source queue size")
    qids = {r["wikidata_item"] for r in items}
    require(len(qids) == EXPECTED and all(
        r.get("source_only") is True
        and r.get("official_museum_native_id_verified") is False
        and r.get("individual_photo_commercial_rights_verified") is False
        and r.get("decoded_webp_sha256") is None for r in items),
        "Source queue is not an immutable HOLD queue")
    require(evidence.get("schema") == RESEARCH_SCHEMA
            and evidence.get("source_only") is True
            and evidence.get("starting_candidate_count") == EXPECTED
            and evidence.get("priority_review_count") == PRIORITY
            and evidence.get("real_images_imported") == 0
            and evidence.get("new_museums_integrated") == 0,
            "Wave 1-B evidence has invalid scope")
    rows = evidence.get("records")
    require(isinstance(rows, list) and len(rows) == PRIORITY,
            "Expected exactly five investigated priority candidates")
    by_qid = {r["wikidata_item"]: r for r in rows}
    require(len(by_qid) == PRIORITY and set(by_qid).issubset(qids),
            "Duplicate or unknown investigated candidate")
    canonical = {r["wikidata_item"]: r for r in items}
    states = []
    for qid, row in sorted(by_qid.items()):
        source = canonical[qid]
        museum = row.get("museum_key")
        require(museum in FIRST_PARTY_HOSTS
                and museum in source["museum_category_hints"]
                and row.get("provisional_accession") in
                    source["inventory_number_hints"]
                and row.get("source_ids") == source["source_ids"]
                and " ".join(row.get("title_hint", "").split()).casefold()
                    == " ".join(source["title_hint"].split()).casefold(),
                "Evidence is not linked to the exact museum object hypothesis")
        confirmed = row.get("official_object_record_verified") is True
        if confirmed:
            require(official_url(row.get("official_object_record_url"), museum),
                    "Unproven official object identity")
            if museum == "national_gallery_ireland":
                require(row.get("official_record_inventory_observed") is True
                        and row.get("official_record_title_observed") is True
                        and re.fullmatch(r"[a-f0-9]{64}", str(
                            row.get("official_object_response_sha256", "")))
                        and row.get("official_evidence_workflow_run"),
                        "Missing first-party Irish object response evidence")
            else:
                require(row.get("official_artist_observed")
                        and row.get("official_artwork_copyright_statement")
                        and re.fullmatch(r"[a-f0-9]{64}", str(
                            row.get("official_manifest_sha256", ""))),
                        "Missing official Yale image/object evidence")
        require(row.get("individual_photo_license_verified") is False
                and row.get("original_image_sha256") is None
                and row.get("decoded_webp_sha256") is None
                and row.get("app_artwork_deduplicated") is False
                and row.get("publication_approved") is False,
                "Photograph rights or real image pixels cannot be forged")
        require(bool(row.get("hold_reason")), "Missing individual HOLD explanation")
        states.append({"wikidata_item": qid,
                       "official_object_record_verified": confirmed,
                       "individual_photo_license_verified": False,
                       "admission_status": "HOLD_PHOTO_RIGHTS_PIXELS_AND_APP_DEDUP",
                       "hold_reason": row["hold_reason"]})
    research_staged = [r for r in rows if r.get("research_staged_webp_sha256")]
    for item in research_staged:
        require(re.fullmatch(r"[a-f0-9]{64}", item["research_staged_webp_sha256"])
                and re.fullmatch(r"[a-f0-9]{64}", item["research_staged_jpeg_sha256"])
                and item.get("research_staged_source_run_id")
                and item.get("research_staged_webp_bytes", 0) > 200
                and item.get("individual_photo_license_verified") is False
                and item.get("publication_approved") is False,
                "Research pixel evidence must not imply image reuse rights")
    count = sum(x["official_object_record_verified"] for x in states)
    require(count == evidence.get("verified_museum_native_object_records")
            and evidence.get("individually_verified_photo_licenses") == 0
            and evidence.get("remaining_research_count") == EXPECTED - PRIORITY,
            "Stale counts or unsupported source promotion")
    return {"schema": REPORT_SCHEMA, "wave1_candidates": EXPECTED,
            "priority_records_reviewed": PRIORITY,
            "first_party_object_records_confirmed": count,
            "individual_photo_rights_confirmed": 0,
            "candidate_images_import_ready": 0,
            "new_app_artworks": 0, "new_app_museums": 0,
            "unreviewed_candidates": EXPECTED - PRIORITY,
            "reviewed_hold_count": PRIORITY,
            "research_webps_staged_rights_hold": len(research_staged),
            "source_only": True, "publication_authorized": False,
            "review_records": states}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    queue = json.loads(args.queue.read_text(encoding="utf-8"))
    evidence = json.loads(args.evidence.read_text(encoding="utf-8"))
    result = review(queue, evidence)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True,
                                   ensure_ascii=False) + "\n", encoding="utf-8")
    print("FASTTRACK4_WAVE1B", "REVIEWED", result["priority_records_reviewed"],
          "OFFICIAL", result["first_party_object_records_confirmed"],
          "IMAGE_RIGHTS", result["individual_photo_rights_confirmed"],
          "IMPORTED", result["new_app_artworks"])


if __name__ == "__main__":
    main()
