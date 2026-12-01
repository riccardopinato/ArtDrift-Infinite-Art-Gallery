#!/usr/bin/env python3
"""Fast Track 4.0 wave 1: four bounded live Commons source triage lanes.

Commons fileinfo and MediaInfo statements are independent source hypotheses,
NEVER proof of the museum's official accession, ownership, artwork copyright,
right to commercially reuse image pixels, or an app-admissible painting.
Only 2 GETs per 25-source shard (plus no image downloads). No app writes.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import html
import json
from pathlib import Path
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

API = "https://commons.wikimedia.org/w/api.php"
UA = "ArtDrift-Source-Triage/4.0 (+https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery)"
SOURCE_SCHEMA = "artdrift.fasttrack4.wave1.crosswalk_hold.v1"
SHARD_SCHEMA = "artdrift.fasttrack4.wave1.live_source_shard.v1"
REPORT_SCHEMA = "artdrift.fasttrack4.wave1.live_source_report.v1"
HOLD = "HOLD_OFFICIAL_MUSEUM_ACCESSION_ARTIST_RIGHTS_AND_IMAGE_PIXELS"
MAX_RESP_BYTES = 7_000_000
IMAGE_MIMES = {"image/jpeg", "image/png", "image/webp", "image/tiff"}
PD_CLAIMS = {"public domain", "cc0", "cc0 1.0"}
SDC_PROPERTIES = ("P180", "P195", "P217")
NUM_SHARDS = 4
RECORDS_PER_SHARD = 25


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def request_json(params: dict) -> tuple[dict, str]:
    """Only Commons HTTPS MediaWiki API; bounded, no arbitrary redirects."""
    args = {"format": "json", "formatversion": "2", **params}
    url = API + "?" + urlencode(args)
    request = Request(url, headers={"Accept": "application/json",
                                    "User-Agent": UA})
    with urlopen(request, timeout=30) as resp:
        landing = urlsplit(resp.geturl())
        require(resp.status == 200 and landing.scheme == "https"
                and landing.hostname == "commons.wikimedia.org"
                and landing.path == "/w/api.php"
                and landing.port in (None, 443) and landing.username is None
                and landing.password is None,
                "Untrusted Commons response host/status")
        raw = resp.read(MAX_RESP_BYTES + 1)
    require(0 < len(raw) <= MAX_RESP_BYTES, "Unbounded Commons source response")
    doc = json.loads(raw)
    require(isinstance(doc, dict) and "error" not in doc,
            "Source API error or unexpected schema")
    return doc, hashlib.sha256(raw).hexdigest()


def plain(value: object, cap: int = 120) -> str:
    return html.unescape(re.sub(r"<[^>]*>", "", str(value or ""))).strip()[:cap]


def rights_field(ext: object, field: str) -> str:
    if not isinstance(ext, dict):
        return ""
    value = ext.get(field)
    return plain(value.get("value", "") if isinstance(value, dict) else "")


def structured_hint(entity: object, prop: str) -> list[str]:
    """Unverified MediaInfo source claims, never official collection proofs."""
    if not isinstance(entity, dict):
        return []
    claims = entity.get("statements") or entity.get("claims") or {}
    statements = claims.get(prop, []) if isinstance(claims, dict) else []
    values = []
    for statement in statements[:12] if isinstance(statements, list) else []:
        if not isinstance(statement, dict) or statement.get("rank") == "deprecated":
            continue
        snak = statement.get("mainsnak") or {}
        if snak.get("snaktype") != "value":
            continue
        value = (snak.get("datavalue") or {}).get("value")
        if isinstance(value, dict):
            value = value.get("id")
        if not isinstance(value, str):
            continue
        value = plain(value, 96)
        if prop in ("P180", "P195") and not re.fullmatch(r"Q[1-9][0-9]*", value):
            continue
        if prop == "P217" and not value:
            continue
        if value not in values:
            values.append(value)
    return values


def initial_rows(manifest: dict, shard: int) -> list[dict]:
    require(manifest.get("schema") == SOURCE_SCHEMA
            and manifest.get("source_only") is True
            and manifest.get("catalog_artworks_added") == 0
            and manifest.get("new_museums_added") == 0
            and manifest.get("commercial_release_approved") is False,
            "Untrusted source-only wave 1 manifest")
    shards = manifest.get("shards")
    require(isinstance(shards, list) and len(shards) == NUM_SHARDS
            and 0 <= shard < NUM_SHARDS, "Invalid source shard count")
    ids = set()
    for i, section in enumerate(shards):
        require(isinstance(section, dict) and section.get("shard") == i
                and section.get("source_only") is True
                and section.get("review_item_count") == RECORDS_PER_SHARD
                and len(section.get("records", [])) == RECORDS_PER_SHARD,
                "Untrusted source shard identity")
        for item in section["records"]:
            ident = item.get("source_id")
            require(isinstance(ident, str) and re.fullmatch(r"commons:[1-9][0-9]*", ident)
                    and ident not in ids
                    and item.get("source_only") is True
                    and item.get("verified_photo_commercial_rights") is False
                    and item.get("official_museum_native_accession") is None
                    and item.get("approved_image_webp_sha256") is None,
                    "Duplicate, tampered or falsely admitted source candidate")
            ids.add(ident)
    require(len(ids) == NUM_SHARDS * RECORDS_PER_SHARD,
            "Wave 1 source record mismatch")
    return shards[shard]["records"]


def classify(mime: str, width: object, height: object,
             license_text: str, copyrighted: str) -> str:
    if mime not in IMAGE_MIMES:
        return "HOLD_NON_RASTER_OR_UNSUPPORTED_MEDIA"
    if not isinstance(width, int) or not isinstance(height, int) or (
            width < 180 or height < 180 or width * height > 60_000_000):
        return "HOLD_FILE_GEOMETRY"
    if license_text.casefold() not in PD_CLAIMS or (
            copyrighted.casefold() not in ("false", "0", "")):
        return "HOLD_LIVE_FILE_LEVEL_LICENSE"
    return "HOLD_RASTER_PD_CLAIM_NEEDS_OFFICIAL_OBJECT_AND_IMAGE_RIGHTS"


def audit_shard(manifest: dict, shard: int, *, get=request_json) -> dict:
    entries = initial_rows(manifest, shard)
    pageids = [r["source_id"].split(":")[1] for r in entries]
    payload = [{
        "source_id": row["source_id"],
        "commons_page": row["commons_page"],
        "file_title": row["file_title"],
        "museum_category_claims": row["museum_category_claims"],
        "file_live_lookup": "HOLD_SOURCE_QUERY_UNAVAILABLE",
        "file_triage": "HOLD_SOURCE_QUERY_UNAVAILABLE",
        "live_mime": None, "live_width": None, "live_height": None,
        "live_file_sha1": None, "live_file_license_claim": None,
        "live_copyrighted_claim": None,
        "mediainfo_lookup": "HOLD_SDC_QUERY_UNAVAILABLE",
        "mediainfo_hints": {prop: [] for prop in SDC_PROPERTIES},
        "app_artwork_admitted": False, "commercial_reuse_approved": False,
        "admission_status": HOLD,
    } for row in entries]
    file_digest = None
    sdc_digest = None
    try:
        doc, file_digest = get({
            "action": "query", "prop": "imageinfo",
            "pageids": "|".join(pageids),
            "iiprop": "mime|size|sha1|extmetadata",
            "iiextmetadatafilter": "LicenseShortName|Copyrighted",
            "iilimit": "1",
        })
        page_dict = {x.get("pageid"): x for x in
                     ((doc.get("query") or {}).get("pages") or [])
                     if isinstance(x, dict) and type(x.get("pageid")) is int}
        for item in payload:
            pid = int(item["source_id"].split(":")[1])
            page = page_dict.get(pid)
            if not isinstance(page, dict) or not isinstance(page.get("imageinfo"), list) or not page["imageinfo"]:
                item["file_live_lookup"] = "HOLD_FILE_MISSING_OR_NOT_FILE"
                item["file_triage"] = "HOLD_FILE_MISSING_OR_NOT_FILE"
                continue
            if plain(page.get("title"), 350).replace("_", " ").casefold() != item["file_title"].replace("_", " ").casefold():
                item["file_live_lookup"] = "HOLD_FILE_RENAMED"
                item["file_triage"] = "HOLD_FILE_RENAMED"
                continue
            info = page["imageinfo"][0]
            ext = info.get("extmetadata")
            mime = plain(info.get("mime"))
            lic = rights_field(ext, "LicenseShortName")
            copyrighted = rights_field(ext, "Copyrighted")
            item.update(file_live_lookup="SOURCE_FILE_INFO_OBSERVED",
                        live_mime=mime, live_width=info.get("width"),
                        live_height=info.get("height"),
                        live_file_sha1=plain(info.get("sha1"), 50),
                        live_file_license_claim=lic,
                        live_copyrighted_claim=copyrighted,
                        file_triage=classify(mime, info.get("width"),
                                             info.get("height"), lic, copyrighted))
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
        file_digest = None

    try:
        sdc, sdc_digest = get({
            "action": "wbgetentities",
            "ids": "|".join("M" + x for x in pageids),
            "props": "claims",
        })
        entities = sdc.get("entities") or {}
        require(isinstance(entities, dict), "Invalid MediaInfo response")
        for item in payload:
            ent = entities.get("M" + item["source_id"].split(":")[1])
            if not isinstance(ent, dict) or ent.get("missing") is not None:
                item["mediainfo_lookup"] = "HOLD_SDC_NOT_PRESENT"
                continue
            item["mediainfo_lookup"] = "SOURCE_MEDIAINFO_HINTS_OBSERVED"
            item["mediainfo_hints"] = {
                prop: structured_hint(ent, prop) for prop in SDC_PROPERTIES
            }
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
        sdc_digest = None
    # Deliberately never promote any Commons file, regardless of metadata.
    return {
        "schema": SHARD_SCHEMA, "shard": shard, "source_only": True,
        "review_count": RECORDS_PER_SHARD,
        "app_artworks_added": 0, "new_museums_added": 0,
        "commons_file_query_sha256": file_digest,
        "commons_mediainfo_query_sha256": sdc_digest,
        "records": payload,
    }


def consolidate(folder: Path, manifest: dict) -> dict:
    expected = {i: {x["source_id"] for x in initial_rows(manifest, i)}
                for i in range(NUM_SHARDS)}
    rows, kinds, statuses = [], Counter(), Counter()
    seen = set()
    digests = []
    for shard in range(NUM_SHARDS):
        path = folder / f"source_shard_{shard}.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        require(doc.get("schema") == SHARD_SCHEMA and doc.get("shard") == shard
                and doc.get("source_only") is True and doc.get("app_artworks_added") == 0
                and doc.get("new_museums_added") == 0 and doc.get("review_count") == 25,
                "Source lookup shard tampered with admission or totals")
        content = doc.get("records")
        require(isinstance(content, list) and len(content) == 25
                and {x["source_id"] for x in content} == expected[shard],
                "Missing, duplicate or untrusted source file ID")
        for x in content:
            require(x.get("admission_status") == HOLD
                    and x.get("app_artwork_admitted") is False
                    and x.get("commercial_reuse_approved") is False
                    and x["source_id"] not in seen,
                    "Unverified Commons source incorrectly admitted")
            seen.add(x["source_id"])
            kinds[x["file_triage"]] += 1
            statuses[x["file_live_lookup"]] += 1
            rows.append(x)
        digests.append({
            "shard": shard,
            "commons_file_query_sha256": doc.get("commons_file_query_sha256"),
            "commons_mediainfo_query_sha256": doc.get("commons_mediainfo_query_sha256"),
        })
    require(len(seen) == 100, "Incomplete wave1 audit")
    return {
        "schema": REPORT_SCHEMA, "source_only": True,
        "records_audited": 100, "artworks_added": 0, "museums_added": 0,
        "file_triage_counts": dict(sorted(kinds.items())),
        "live_lookup_counts": dict(sorted(statuses.items())),
        "source_response_digests": digests,
        "records": rows,
        "note": "All candidates still require official object/accession checks, legal image reuse, real WebP image and app dedup. Commons SDC hints do not authorize import.",
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", required=True, type=Path)
    p.add_argument("--shard", type=int)
    p.add_argument("--out", type=Path)
    p.add_argument("--consolidate", type=Path)
    args = p.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    if args.consolidate is not None:
        report = consolidate(args.consolidate, manifest)
        destination = args.out or args.consolidate / "source_report.json"
    else:
        require(args.shard is not None and args.out is not None,
                "Must supply shard+out or consolidate")
        report = audit_shard(manifest, args.shard)
        destination = args.out
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, ensure_ascii=False,
                                      sort_keys=True, indent=2) + "\n",
                           encoding="utf-8")
    print("FASTTRACK4_LIVE_SOURCE_AUDIT",
          report.get("records_audited", report.get("review_count")),
          "APP_ADMISSIONS", 0,
          "COUNTS", report.get("file_triage_counts", {}))


if __name__ == "__main__":
    main()
