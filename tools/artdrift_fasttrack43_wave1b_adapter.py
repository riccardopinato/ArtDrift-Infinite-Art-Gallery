#!/usr/bin/env python3
"""Art Drift / Fast Track IA 4.3: source-only 100-Walters consumer plus 52-HOLD index.

Uses the SHA-pinned App-Factory-Core normalizer and 4.3 executor, not a local
fork of the engine. This adapter emits only isolated evidence and structural
drafts. It does not publish artworks, images, translations or catalog changes.
"""
from __future__ import annotations

import argparse
import copy
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

BASE_ORIGIN_SHA = "1c5d178992db99df59715461cae994cdd30b15df"
BASE_EDITORIAL_GIT_BLOB = "fe7037badf562d90a2ee03fd902ea9db58c8eb33"
CORE_SHA = "44bdca48b0c27ee4692780ff666102dac2221b2b"
QUEUE_SCHEMA = "artdrift.fasttrack4.wave1.official_review_queue.v1"
POLICY_SCHEMA = "artdrift.fasttrack4.wave1b.provider_media_policy.v1"
RESEARCH_SCHEMA = "artdrift.fasttrack4.wave1b.first_party_research.v1"
HOLD_POLICY = {
    "MUSEUM_MEDIA_NONCOMMERCIAL_ONLY": 20,
    "MUSEUM_MEDIA_PERMISSION_REVIEW": 24,
    "INDIVIDUAL_OPEN_CONTENT_CHECK": 4,
    "CONDITIONAL_PUBLIC_DOMAIN_REUSE_CHECK": 4,
}
HEX40 = re.compile(r"[a-f0-9]{40}\Z")


def require(ok: bool, error: str) -> None:
    if not ok:
        raise ValueError(error)


def encoded(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def sha(value) -> str:
    return hashlib.sha256(encoded(value)).hexdigest()


def rights_snapshot(queue: dict, policy: dict, research: dict) -> dict:
    require(queue.get("schema") == QUEUE_SCHEMA
            and queue.get("source_only") is True
            and queue.get("distinct_painting_review_tasks") == 52
            and queue.get("new_app_artworks_added") == 0
            and queue.get("new_museums_added") == 0,
            "UNTRUSTED_52_SOURCE_QUEUE")
    qrows = queue.get("review_items")
    require(isinstance(qrows, list) and len(qrows) == 52
            and len({r.get("wikidata_item") for r in qrows}) == 52
            and all(r.get("source_only") is True
                    and r.get("official_museum_native_id_verified") is False
                    and r.get("individual_photo_commercial_rights_verified") is False
                    and r.get("decoded_webp_sha256") is None for r in qrows),
            "SOURCE_HOLD_PROMOTION_NOT_AUTHORIZED")
    require(policy.get("schema") == POLICY_SCHEMA
            and policy.get("source_only") is True
            and policy.get("per_image_clearance_automatic") is False
            and policy.get("source_only_policy_count") == 16,
            "UNTRUSTED_MUSEUM_MEDIA_POLICY")
    museums = {r["museum"]: r for r in policy["policy_records"]}
    require(len(museums) == 16, "DUPLICATE_MUSEUM_POLICY")
    require(research.get("schema") == RESEARCH_SCHEMA
            and research.get("source_only") is True
            and research.get("starting_candidate_count") == 52
            and research.get("priority_review_count") == 5
            and research.get("individually_verified_photo_licenses") == 0
            and research.get("real_images_imported") == 0
            and research.get("new_museums_integrated") == 0,
            "UNTRUSTED_OFFICIAL_RESEARCH")
    evidence = {r["wikidata_item"]: r for r in research["records"]}
    require(len(evidence) == 5, "PRIORITY_REVIEW_OVERLAP")
    out = []
    for item in sorted(qrows, key=lambda x: x["wikidata_item"]):
        qid = item["wikidata_item"]
        category = item["museum_category_hints"]
        require(isinstance(category, list) and len(category) == 1
                and category[0] in museums, "UNKNOWN_MUSEUM_POLICY")
        museum = museums[category[0]]
        check = evidence.get(qid)
        if check:
            require(check["source_ids"] == item["source_ids"]
                    and check["provisional_accession"] in item["inventory_number_hints"]
                    and check["individual_photo_license_verified"] is False
                    and check["publication_approved"] is False
                    and check["app_artwork_deduplicated"] is False,
                    "PRIORITY_REVIEW_IMAGE_NOT_CLEARED")
        out.append({
            "wikidataItem": qid,
            "museum": category[0],
            "dependencySha256": sha({"source": item, "policy": museum,
                                     "firstPartyResearch": check}),
            "museumMediaPolicyStatus": museum["state"],
            "reviewStatus": "HOLD_NO_INDIVIDUAL_MEDIA_RIGHTS_OR_APP_DEDUP",
            "individualRightsCleared": False,
            "admittedToRuntime": False,
        })
    counts = dict(sorted(Counter(x["museumMediaPolicyStatus"] for x in out).items()))
    require(counts == dict(sorted(HOLD_POLICY.items())), "SOURCE_POLICY_COUNTS_DRIFTED")
    require(set(evidence).issubset({x["wikidataItem"] for x in out}),
            "RESEARCH_ID_NOT_IN_QUEUE")
    return {
        "schema": "artdrift.fasttrack43.wave1b.rights_hold_index.v1",
        "sourceOnly": True, "candidateCount": 52,
        "distinctMuseumCount": len(museums),
        "individualImagesCertified": 0, "appArtworksPublished": 0,
        "policyCounts": counts, "records": out,
        "indexSha256": sha(out),
    }


def walters_normalized(data: dict, *, source_commit: str, variant: str) -> list:
    require(source_commit == BASE_ORIGIN_SHA and HEX40.fullmatch(source_commit),
            "EDITORIAL_BASELINE_COMMIT_MISMATCH")
    require(variant in ("baseline", "one-italian-demo-edit"),
            "INVALID_VARIANT")
    # Central Core module is supplied via read-only, SHA-checked PYTHONPATH
    # in the consumer workflow. Do not copy/adapt its implementation here.
    from fasttrack43_real_source_pilot import normalized_art_walters
    rows = normalized_art_walters(data, source_commit=source_commit)
    require(len(rows) == 100
            and all(r["status"] == "RESEARCH_ONLY"
                    and r["approvedForRuntime"] is False
                    and r["rights"]["imageRightsCertifiedByCore"] is False
                    for r in rows), "MUTATED_EDITORIAL_PUBLICATION_BOUNDARY")
    if variant == "one-italian-demo-edit":
        rows = copy.deepcopy(rows)
        rows[0]["locales"]["it"]["short"] += " [Test tecnico di cache; non editoriale]."
    return rows


def prepare(art_path: Path, queue_path: Path, policy_path: Path,
            research_path: Path, *, source_commit: str,
            variant: str) -> tuple[list, dict, dict]:
    art_bytes = Path(art_path).read_bytes()
    queue = json.loads(Path(queue_path).read_text(encoding="utf-8"))
    policy = json.loads(Path(policy_path).read_text(encoding="utf-8"))
    research = json.loads(Path(research_path).read_text(encoding="utf-8"))
    rights = rights_snapshot(queue, policy, research)
    normalized = walters_normalized(
        json.loads(art_bytes), source_commit=source_commit, variant=variant)
    return normalized, rights, {
        "schema": "artdrift.fasttrack43.real_consumer_pilot.v1",
        "mode": "PINNED_CORE_43_WITH_REAL_ARTDRIFT_SOURCE",
        "factoryCoreCommit": CORE_SHA,
        "artDriftSourceCommit": source_commit,
        "artDriftEditorialFileSha256": hashlib.sha256(art_bytes).hexdigest(),
        "editorialSourceCount": len(normalized),
        "editorialLocaleSlots": 6 * len(normalized),
        "rightsReviewCandidateCount": rights["candidateCount"],
        "rightsHoldIndexSha256": rights["indexSha256"],
        "syntheticItalianEdit": variant == "one-italian-demo-edit",
        "runtimePublished": False,
        "photoRightsCertified": False,
        "domainEditorialQaCertified": False,
        "realQwenInference": False,
        "sharedDriftCoreChanged": False,
        "consumerAssetsModified": False,
    }


def write_json(path: Path, value) -> None:
    from fasttrack4_engine import canonical
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(canonical(value) + b"\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--art-source", type=Path, required=True)
    parser.add_argument("--wave1-queue", type=Path, required=True)
    parser.add_argument("--museum-policy", type=Path, required=True)
    parser.add_argument("--official-research", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--variant", choices=("baseline","one-italian-demo-edit"),
                        default="baseline")
    parser.add_argument("--records-out", type=Path, required=True)
    parser.add_argument("--rights-out", type=Path, required=True)
    parser.add_argument("--report-out", type=Path, required=True)
    args = parser.parse_args()
    rows, rights, report = prepare(
        args.art_source, args.wave1_queue, args.museum_policy,
        args.official_research, source_commit=args.source_commit,
        variant=args.variant)
    write_json(args.records_out, rows)
    write_json(args.rights_out, rights)
    write_json(args.report_out, report)
    print("ARTDRIFT_FASTTRACK43_REAL_SOURCE",
          report["editorialSourceCount"], report["editorialLocaleSlots"],
          "RIGHTS_HOLD", rights["candidateCount"],
          "CORE", report["factoryCoreCommit"])

if __name__ == "__main__":
    main()
