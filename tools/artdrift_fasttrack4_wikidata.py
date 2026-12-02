#!/usr/bin/env python3
"""Fast Track 4.0 wave 1: Wikidata crosswalk hypotheses, not official approval.

The Commons P180 depicts claim often references an original painting, but may
instead reference a person/place. Wikidata P31/P195/P217 provide review leads;
they cannot attest to official museum custody or image redistribution rights.
No app, museum pack, bitmap or commercial rights updates are permitted.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import html
import json
from pathlib import Path
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

API = "https://www.wikidata.org/w/api.php"
UA = "ArtDrift-Wikidata-Crosswalk/4.0 (+https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery)"
INPUT_SCHEMA = "artdrift.fasttrack4.wave1.live_source_report.v1"
SHARD_SCHEMA = "artdrift.fasttrack4.wave1.wikidata_shard.v1"
FINAL_SCHEMA = "artdrift.fasttrack4.wave1.wikidata_crosswalk_hold.v1"
PAINTING_ITEM = "Q3305213"
QID = re.compile(r"Q[1-9][0-9]*")
MAX_BYTES = 8_000_000
PROPS = ("P31", "P195", "P217", "P170")


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def fetch_wikidata(args: dict) -> tuple[dict, str]:
    params = {"action": "wbgetentities", "format": "json",
              "props": "claims|labels", "languages": "en", **args}
    req = Request(API + "?" + urlencode(params),
                  headers={"User-Agent": UA, "Accept": "application/json"})
    with urlopen(req, timeout=30) as resp:
        landing = urlsplit(resp.geturl())
        require(resp.status == 200 and landing.scheme == "https"
                and landing.hostname == "www.wikidata.org"
                and landing.path == "/w/api.php"
                and landing.port in (None, 443) and landing.username is None
                and landing.password is None,
                "Untrusted Wikidata response origin")
        raw = resp.read(MAX_BYTES + 1)
    require(0 < len(raw) <= MAX_BYTES, "Unbounded Wikidata response")
    data = json.loads(raw)
    require(isinstance(data, dict) and "error" not in data,
            "Wikidata query error")
    return data, hashlib.sha256(raw).hexdigest()


def claim_values(entity: object, prop: str) -> list[str]:
    if not isinstance(entity, dict):
        return []
    claims = entity.get("claims") or {}
    statements = claims.get(prop) or [] if isinstance(claims, dict) else []
    values = []
    for statement in statements[:12] if isinstance(statements, list) else []:
        if not isinstance(statement, dict) or statement.get("rank") == "deprecated":
            continue
        snak = statement.get("mainsnak") or {}
        if snak.get("snaktype") != "value":
            continue
        raw = (snak.get("datavalue") or {}).get("value")
        if isinstance(raw, dict):
            raw = raw.get("id")
        if not isinstance(raw, str):
            continue
        value = html.unescape(re.sub(r"<[^>]*>", "", raw)).strip()[:100]
        if prop in ("P31", "P195", "P170") and not QID.fullmatch(value):
            continue
        if prop == "P217" and not value:
            continue
        if value not in values:
            values.append(value)
    return values


def validate_input(data: dict) -> list[dict]:
    require(data.get("schema") == INPUT_SCHEMA and data.get("source_only") is True
            and data.get("records_audited") == 100
            and data.get("artworks_added") == 0
            and data.get("museums_added") == 0,
            "Source-only live metadata not immutable")
    rows = data.get("records")
    require(isinstance(rows, list) and len(rows) == 100,
            "Wave1 live source rows missing")
    ids = set()
    for r in rows:
        ident = r.get("source_id")
        require(isinstance(ident, str) and re.fullmatch(r"commons:[1-9][0-9]*", ident)
                and ident not in ids
                and r.get("admission_status") ==
                    "HOLD_OFFICIAL_MUSEUM_ACCESSION_ARTIST_RIGHTS_AND_IMAGE_PIXELS"
                and r.get("app_artwork_admitted") is False
                and r.get("commercial_reuse_approved") is False,
                "Missing/duplicate source file or unverified rights promoted")
        ids.add(ident)
        hints = (r.get("mediainfo_hints") or {}).get("P180") or []
        require(isinstance(hints, list)
                and all(isinstance(q, str) and QID.fullmatch(q) for q in hints)
                and len(hints) <= 12, "Untrusted Commons depicts claim")
    return rows


def run_shard(data: dict, shard: int, *, get=fetch_wikidata) -> dict:
    require(type(shard) is int and 0 <= shard < 4, "Unknown shard")
    rows = validate_input(data)[shard::4]
    require(len(rows) == 25, "Shard must contain exactly 25 records")
    qids = sorted({q for row in rows
                   for q in (row["mediainfo_hints"].get("P180") or [])})
    entities, digest, failure = {}, None, False
    if qids:
        try:
            response, digest = get({"ids": "|".join(qids)})
            entities = response.get("entities") or {}
            require(isinstance(entities, dict), "Malformed Wikidata entities")
        except (ValueError, KeyError, TypeError, OSError, json.JSONDecodeError):
            failure = True
            digest = None
    results = []
    for row in rows:
        found = []
        for qid in row["mediainfo_hints"].get("P180") or []:
            entity = entities.get(qid)
            if not isinstance(entity, dict) or entity.get("missing") is not None:
                found.append({
                    "wikidata_item": qid,
                    "lookup_status": "HOLD_WIKIDATA_LOOKUP_FAILED" if failure
                                    else "HOLD_WIKIDATA_ITEM_MISSING",
                    "wikidata_title_hint": None,
                    "wikidata_instance_of": [],
                    "wikidata_collection_claims": [],
                    "wikidata_inventory_number_claims": [],
                    "wikidata_artist_claims": [],
                    "has_painting_instance_claim": False,
                    "has_inventory_hint": False,
                    "has_collection_hint": False,
                })
                continue
            label = ((entity.get("labels") or {}).get("en") or {}).get("value", "")
            claims = {p: claim_values(entity, p) for p in PROPS}
            found.append({
                "wikidata_item": qid,
                "lookup_status": "WIKIDATA_NON_OFFICIAL_CLAIMS_OBSERVED",
                "wikidata_title_hint": str(label).strip()[:160],
                "wikidata_instance_of": claims["P31"],
                "wikidata_collection_claims": claims["P195"],
                "wikidata_inventory_number_claims": claims["P217"],
                "wikidata_artist_claims": claims["P170"],
                "has_painting_instance_claim": PAINTING_ITEM in claims["P31"],
                "has_inventory_hint": bool(claims["P217"]),
                "has_collection_hint": bool(claims["P195"]),
            })
        results.append({
            "source_id": row["source_id"],
            "file_triage": row["file_triage"],
            "depicts_wikidata_hypotheses": found,
            "source_only": True, "official_museum_accession_verified": False,
            "underlying_artwork_rights_verified": False,
            "commercial_image_rights_verified": False,
            "app_artwork_admitted": False,
            "status": "HOLD_OFFICIAL_MUSEUM_ACCESSION_ART_RIGHTS_AND_IMAGE_PIXELS",
        })
    return {
        "schema": SHARD_SCHEMA, "shard": shard, "source_only": True,
        "reviewed_file_count": 25, "queried_wikidata_ids": len(qids),
        "response_sha256": digest, "lookup_failed": failure,
        "app_artworks_added": 0, "records": results,
    }


def consolidate(folder: Path, input_data: dict) -> dict:
    input_rows = validate_input(input_data)
    expected = [{r["source_id"] for r in input_rows[i::4]} for i in range(4)]
    seen, groups, lead_counts = set(), defaultdict(list), Counter()
    rows, responses = [], []
    for index in range(4):
        item = json.loads((folder / f"wikidata_shard_{index}.json").read_text())
        require(item.get("schema") == SHARD_SCHEMA and item.get("shard") == index
                and item.get("source_only") is True
                and item.get("reviewed_file_count") == 25
                and item.get("app_artworks_added") == 0,
                "Invalid Wikidata source-only shard")
        collection = item.get("records")
        require(isinstance(collection, list) and len(collection) == 25
                and {r["source_id"] for r in collection} == expected[index],
                "Wikidata shard missing source IDs")
        for row in collection:
            require(row.get("status") == "HOLD_OFFICIAL_MUSEUM_ACCESSION_ART_RIGHTS_AND_IMAGE_PIXELS"
                    and row.get("source_only") is True
                    and row.get("official_museum_accession_verified") is False
                    and row.get("underlying_artwork_rights_verified") is False
                    and row.get("commercial_image_rights_verified") is False
                    and row.get("app_artwork_admitted") is False
                    and row["source_id"] not in seen,
                    "Unverified Wikidata claims incorrectly admitted")
            seen.add(row["source_id"])
            for candidate in row["depicts_wikidata_hypotheses"]:
                qid = candidate["wikidata_item"]
                groups[qid].append(row["source_id"])
                if candidate["lookup_status"] == "WIKIDATA_NON_OFFICIAL_CLAIMS_OBSERVED":
                    lead_counts["wikidata_entity_claims_observed"] += 1
                if candidate["has_painting_instance_claim"]:
                    lead_counts["painting_type_claims"] += 1
                if candidate["has_inventory_hint"]:
                    lead_counts["inventory_hint_count"] += 1
                if candidate["has_collection_hint"]:
                    lead_counts["collection_hint_count"] += 1
            rows.append(row)
        responses.append({"shard": index, "response_sha256": item.get("response_sha256"),
                          "queried_wikidata_ids": item.get("queried_wikidata_ids"),
                          "lookup_failed": item.get("lookup_failed")})
    require(len(seen) == 100, "Missing full source cohort")
    return {
        "schema": FINAL_SCHEMA, "source_only": True,
        "source_file_count": 100, "app_artworks_added": 0,
        "museum_additions": 0,
        "wikidata_crosswalk_lead_counts": dict(sorted(lead_counts.items())),
        "potential_repeated_depicted_items": [
            {"wikidata_item": q, "source_ids": sorted(set(ids)),
             "status": "HOLD_SAME_DEPICTED_ITEM_NOT_CONFIRMED_DUPLICATE"}
            for q, ids in sorted(groups.items()) if len(set(ids)) > 1
        ],
        "source_query_digests": responses, "records": rows,
        "note": "Wikidata P31/P195/P217 claims are independently reviewable hints, NOT authoritative museum accession/copyright/photo-licence evidence. Every candidate remains HOLD.",
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", required=True, type=Path)
    p.add_argument("--shard", type=int)
    p.add_argument("--consolidate", type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    src = json.loads(args.source.read_text(encoding="utf-8"))
    report = (consolidate(args.consolidate, src) if args.consolidate is not None
              else run_shard(src, args.shard))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, sort_keys=True, indent=2,
                                   ensure_ascii=False) + "\n", encoding="utf-8")
    print("FASTTRACK4_WIKIDATA_CROSSWALK",
          report.get("source_file_count", report.get("reviewed_file_count")),
          "APP_ADMISSIONS", 0,
          "COUNTS", report.get("wikidata_crosswalk_lead_counts", {}))


if __name__ == "__main__":
    main()
