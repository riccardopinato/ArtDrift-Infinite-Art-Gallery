#!/usr/bin/env python3
"""Wave 1-B rights-first source-policy triage for all 52 review hypotheses.

Museum policy is not individual image rights. A noncommercial museum download
does not preclude a separate, independently licensed third-party photograph.
This is ONLY an admission-priority report and never modifies app catalogues.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
from urllib.parse import urlsplit

QUEUE_SCHEMA = "artdrift.fasttrack4.wave1.official_review_queue.v1"
POLICY_SCHEMA = "artdrift.fasttrack4.wave1b.provider_media_policy.v1"
OUTPUT_SCHEMA = "artdrift.fasttrack4.wave1b.policy_triage.v1"
STATES = {
    "MUSEUM_MEDIA_NONCOMMERCIAL_ONLY",
    "MUSEUM_MEDIA_PERMISSION_REVIEW",
    "INDIVIDUAL_OPEN_CONTENT_CHECK",
    "CONDITIONAL_PUBLIC_DOMAIN_REUSE_CHECK",
    "POLICY_NOT_RESEARCHED",
}
EXPECTED = {
    "MUSEUM_MEDIA_NONCOMMERCIAL_ONLY": 20,
    "MUSEUM_MEDIA_PERMISSION_REVIEW": 9,
    "INDIVIDUAL_OPEN_CONTENT_CHECK": 4,
    "CONDITIONAL_PUBLIC_DOMAIN_REUSE_CHECK": 4,
    "POLICY_NOT_RESEARCHED": 15,
}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def first_party(url):
    if not isinstance(url, str):
        return False
    try:
        p = urlsplit(url)
        return p.scheme == "https" and bool(p.hostname) and p.username is None and p.password is None and p.port in (None, 443) and not p.fragment
    except ValueError:
        return False

def triage(queue, policy):
    require(queue.get("schema") == QUEUE_SCHEMA
            and queue.get("source_only") is True
            and queue.get("distinct_painting_review_tasks") == 52
            and queue.get("new_app_artworks_added") == 0,
            "Untrusted original 52-item queue")
    items = queue.get("review_items")
    require(isinstance(items, list) and len(items) == 52
            and len({r.get("wikidata_item") for r in items}) == 52
            and all(r.get("source_only") is True and
                    r.get("individual_photo_commercial_rights_verified") is False
                    and r.get("decoded_webp_sha256") is None for r in items),
            "Source queue was modified or auto-approved")
    require(policy.get("schema") == POLICY_SCHEMA
            and policy.get("source_only") is True
            and policy.get("commercial_app_intended") is True
            and policy.get("per_image_clearance_automatic") is False,
            "Policy cannot authorize images by itself")
    records = policy.get("policy_records")
    require(isinstance(records, list) and len(records) == policy.get("source_only_policy_count") == 10,
            "Exactly ten independently researched museum policies expected")
    lookup = {p["museum"]: p for p in records}
    require(len(lookup) == 10, "Duplicate museum policy")
    require(set(lookup).issubset({m for r in items for m in r["museum_category_hints"]}),
            "Policy does not apply to a work in the review queue")
    for p in records:
        require(p["state"] in STATES - {"POLICY_NOT_RESEARCHED"}
                and first_party(p["source_url"])
                and len(p["scope"]) > 8 and len(p["reason"]) > 30,
                "Invalid rights evidence or provider status")
    result = []
    for r in items:
        museum = r["museum_category_hints"]
        require(isinstance(museum, list) and len(museum) == 1,
                "Ambiguous single-museum policy mapping")
        p = lookup.get(museum[0])
        state = p["state"] if p else "POLICY_NOT_RESEARCHED"
        result.append({
            "wikidata_item": r["wikidata_item"],
            "museum": museum[0],
            "source_ids": r["source_ids"],
            "museum_media_policy_status": state,
            "museum_media_policy_url": p["source_url"] if p else None,
            "rights_reason": p["reason"] if p else "Museum-specific image rights policy not yet researched.",
            "independently_licensed_alternative_photo_may_be_reviewed": True,
            "photo_rights_confirmed_for_this_work": False,
            "admission_status": "HOLD_UNTIL_INDIVIDUAL_MEDIA_ARTWORK_RIGHTS_AND_PIXELS",
        })
    counts = dict(sorted(Counter(r["museum_media_policy_status"] for r in result).items()))
    require(counts == EXPECTED, "Unexpected source-only policy population")
    return {
        "schema": OUTPUT_SCHEMA, "source_only": True, "reviewed": 52,
        "distinct_museums": len(set(r["museum"] for r in result)),
        "published_artworks_added": 0, "new_museums_added": 0,
        "per_image_reuse_approved": 0, "policy_bucket_counts": counts,
        "records": result,
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, required=True)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report = triage(json.loads(args.queue.read_text(encoding="utf-8")),
                    json.loads(args.policy.read_text(encoding="utf-8")))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True,
                                   ensure_ascii=False) + "\n", encoding="utf-8")
    print("FASTTRACK4_WAVE1B_RIGHTS_POLICY", json.dumps(report["policy_bucket_counts"],
          sort_keys=True), "IMPORTED", report["published_artworks_added"])

if __name__ == "__main__":
    main()
