#!/usr/bin/env python3
"""Fast Track IA 4.0: deterministic source-only 52-object official-review queue.

Group 100 live Commons file candidates by 52 distinct Wikidata painting hints.
A different Commons file for the SAME QID is one *review task*, not another
certified artwork. Official museum native accession, ownership, artwork and
photograph rights, WebP image and app dedup remain individually unverified.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re

WIKIDATA_SCHEMA = "artdrift.fasttrack4.wave1.wikidata_crosswalk_hold.v1"
COMMONS_SCHEMA = "artdrift.fasttrack4.wave1.live_source_report.v1"
OUTPUT_SCHEMA = "artdrift.fasttrack4.wave1.official_review_queue.v1"
HOLD = "HOLD_OFFICIAL_MUSEUM_ID_ART_RIGHTS_AND_PHOTOGRAPH_LICENSE"
N_SHARDS = 4
QID = re.compile(r"Q[1-9][0-9]*")


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def build_queue(wikidata: dict, commons: dict) -> dict:
    require(wikidata.get("schema") == WIKIDATA_SCHEMA
            and wikidata.get("source_only") is True
            and wikidata.get("source_file_count") == 100
            and wikidata.get("app_artworks_added") == 0
            and wikidata.get("museum_additions") == 0,
            "Untrusted Wikidata evidence")
    require(commons.get("schema") == COMMONS_SCHEMA
            and commons.get("source_only") is True
            and commons.get("records_audited") == 100
            and commons.get("artworks_added") == 0,
            "Untrusted Commons audit")
    commons_map = {r["source_id"]: r for r in commons["records"]}
    require(len(commons_map) == 100 and len(wikidata["records"]) == 100,
            "Incomplete Commons/Wikidata batch")
    grouped = defaultdict(list)
    for row in wikidata["records"]:
        source_id = row.get("source_id")
        require(source_id in commons_map
                and row.get("source_only") is True
                and row.get("app_artwork_admitted") is False
                and row.get("official_museum_accession_verified") is False
                and row.get("commercial_image_rights_verified") is False,
                "Invalid source ID or rights gate bypass")
        found = row.get("depicts_wikidata_hypotheses")
        require(isinstance(found, list), "Missing depicts provenance")
        for claim in found:
            if not (claim.get("has_painting_instance_claim") is True
                    and claim.get("has_inventory_hint") is True
                    and claim.get("has_collection_hint") is True):
                continue
            qid = claim.get("wikidata_item")
            require(isinstance(qid, str) and QID.fullmatch(qid),
                    "Malformed Wikidata painting identity")
            require(row.get("file_triage") ==
                    "HOLD_RASTER_PD_CLAIM_NEEDS_OFFICIAL_OBJECT_AND_IMAGE_RIGHTS",
                    "Claim is not a potential raster painting")
            grouped[qid].append((source_id, claim))
    records = []
    for qid, leads in sorted(grouped.items()):
        source_ids = sorted({ident for ident, _ in leads})
        first = leads[0][1]
        # Distinct photo files for one claimed Wikidata work form one review.
        require(all(
            x.get("wikidata_inventory_number_claims") ==
                first.get("wikidata_inventory_number_claims")
            and x.get("wikidata_collection_claims") ==
                first.get("wikidata_collection_claims") for _, x in leads
        ), "Contradictory cross-file inventory/collection claims")
        museum_categories = sorted({
            m.get("museum_key", "")
            for sid in source_ids
            for m in commons_map[sid].get("museum_category_claims", [])
        })
        records.append({
            "wikidata_item": qid,
            "title_hint": first.get("wikidata_title_hint"),
            "source_ids": source_ids,
            "commons_file_titles": [
                commons_map[sid]["file_title"] for sid in source_ids
            ],
            "museum_category_hints": museum_categories,
            "inventory_number_hints": first["wikidata_inventory_number_claims"],
            "wikidata_collection_hints": first["wikidata_collection_claims"],
            "wikidata_artist_hints": first["wikidata_artist_claims"],
            "official_object_record_url": None,
            "official_museum_native_id_verified": False,
            "official_museum_ownership_verified": False,
            "artwork_copyright_verified": False,
            "individual_photo_commercial_rights_verified": False,
            "decoded_webp_sha256": None,
            "app_object_identity_deduplicated": False,
            "admission_status": HOLD,
            "source_only": True,
        })
    # Keep one unique work review per shard; balance four independent lanes.
    shards = [{
        "shard": index, "work_count": len(records[index::N_SHARDS]),
        "source_only": True, "wikidata_items": [
            r["wikidata_item"] for r in records[index::N_SHARDS]
        ],
    } for index in range(N_SHARDS)]
    requires = sum(len(r["source_ids"]) for r in records)
    repeated = sum(len(r["source_ids"]) > 1 for r in records)
    return {
        "schema": OUTPUT_SCHEMA, "source_only": True,
        "wave_1_source_files": 100,
        "potential_painting_file_mentions": requires,
        "distinct_painting_review_tasks": len(records),
        "cross_file_repeated_painting_qids": repeated,
        "remaining_source_files_not_painting_qualified": 100 - requires,
        "new_app_artworks_added": 0, "new_museums_added": 0,
        "review_shards": shards, "review_items": records,
        "note": "Painting and accession metadata originate from Wikidata, not official museum collections. One review task is NOT one accepted artwork. Zero media downloaded; all records HOLD.",
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--wikidata", required=True, type=Path)
    p.add_argument("--commons", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    report = build_queue(
        json.loads(args.wikidata.read_text(encoding="utf-8")),
        json.loads(args.commons.read_text(encoding="utf-8")),
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False,
                                   sort_keys=True, indent=2) + "\n",
                        encoding="utf-8")
    print("FASTTRACK4_OFFICIAL_REVIEW_QUEUE", report["distinct_painting_review_tasks"],
          "SOURCE_FILE_MENTIONS", report["potential_painting_file_mentions"],
          "APP_ARTWORKS", 0)


if __name__ == "__main__":
    main()
