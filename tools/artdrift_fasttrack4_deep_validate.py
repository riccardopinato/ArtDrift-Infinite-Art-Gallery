#!/usr/bin/env python3
"""Second independent source gate for three true museum acquisition lanes.

Inputs are *actual*, immutable Actions source candidate artifacts. This job
never writes Flutter assets or declares an unverified image publishable.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from html import unescape
import json
from pathlib import Path
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

from artdrift_fasttrack4_deep_collect import get_json, fetch, YALE, GETTY


def official_belvedere_credit(record):
    """Only direct museum object URLs from the Commons CC0 credit field."""
    evidence = record.get("license_evidence", {})
    credit = unescape(str(evidence.get("Credit", {}).get("value", "")))
    urls = re.findall(
        r"https://digital\.belvedere\.at/objects/[0-9]+(?:/[a-zA-Z0-9_\-%]+)*",
        credit,
    )
    if not urls:
        return None
    candidate = urls[0].rstrip(')";,<')
    parsed = urlsplit(candidate)
    if (parsed.scheme != "https" or parsed.hostname != "digital.belvedere.at"
            or parsed.username or parsed.password or parsed.query or parsed.fragment):
        return None
    return candidate


def inspect_belvedere(record):
    url = official_belvedere_credit(record)
    if not url:
        return {"source_id": record["source_id"], "status": "HOLD_NO_OFFICIAL_OBJECT_CREDIT"}
    try:
        # Distinguish the existing old sammlung HTTP403 from its digital host.
        request = Request(url, headers={
            "User-Agent": "ArtDrift-MuseumSourceEvidence/2026-11-30",
            "Accept": "text/html",
        })
        with urlopen(request, timeout=16) as response:
            if response.status != 200:
                raise ValueError("HTTP " + str(response.status))
            # Do not silently cross to a third-party host through a redirect.
            final = urlsplit(response.geturl())
            if final.hostname != "digital.belvedere.at" or final.scheme != "https":
                raise ValueError("Nonofficial redirect")
            html = response.read(400_001).decode("utf-8", "replace")
            if len(html) > 400_000:
                raise ValueError("HTML response too large")
            has_cc0 = "creativecommons.org/publicdomain/zero/1.0/" in html
            # A matching museum object URL and CC0 in HTML are necessary but
            # still not an independent rights guarantee for a Commons file.
            return {"source_id": record["source_id"], "official_record": url,
                    "site_cc0_token_present": has_cc0,
                    "status": "HOLD_MEDIA_AND_METADATA_MATCH",
                    "official_page_reachable": True}
    except Exception as exc:
        return {"source_id": record["source_id"], "official_record": url,
                "status": "HOLD_OFFICIAL_OBJECT_UNREACHABLE",
                "error": type(exc).__name__ + ": " + str(exc)[:160]}


def inspect_yale_record(record):
    source_id = record["source_id"]
    params = urlencode({"verb": "GetRecord", "metadataPrefix": "lido",
                        "identifier": source_id})
    try:
        xml, evidence = fetch(YALE + "?" + params, "yale", timeout=38)
        root = ET.fromstring(xml)
        names = [e.tag.rsplit("}", 1)[-1] for e in root.iter()]
        lname = lambda x: x.tag.rsplit("}", 1)[-1]
        if "error" in names and "lido" not in names:
            return {"source_id": source_id, "status": "HOLD_OAI_PROVIDER_ERROR",
                    "error_text": " ".join((e.text or "")[:160] for e in root.iter()
                                           if lname(e) == "error")[:300]}
        terms = [
            (e.text or "").strip() for e in root.iter()
            if lname(e) in ("term", "appellationValue", "linkResource") and e.text
        ]
        image_refs = [t for t in terms if t.startswith("https://")
                      and any(host in t for host in (
                          "britishart.yale.edu", "yale.edu", "iiif"))]
        painting = any(re.search(r"\bpainting\b", t, re.I) for t in terms)
        return {
            "source_id": source_id,
            "oai_response_sha256": evidence["sha256"],
            "lido_object_type_painting": painting,
            "metadata_terms_sample": terms[:22],
            "possible_image_ref_count": len(image_refs),
            "image_refs_sample": image_refs[:3],
            "status": "HOLD_IMAGE_LICENSE_AND_OBJECT_CROSSCHECK",
        }
    except Exception as exc:
        return {"source_id": source_id, "status": "HOLD_OAI_OBJECT_UNAVAILABLE",
                "error": type(exc).__name__ + ": " + str(exc)[:160]}


def getty_activity_shape():
    """Capture the real ActivityStream schema, not guessed object links."""
    url = GETTY + "/activity-stream/page/1"
    try:
        data, ev = get_json(url, "getty")
        sample = json.dumps(data, ensure_ascii=False)
        keyset = sorted(data.keys()) if isinstance(data, dict) else []
        # Reveals only public institutional object URLs and a tiny schema excerpt.
        candidates = sorted(set(re.findall(
            r"https?://data\.getty\.edu/museum/collection/object/[0-9a-fA-F-]+",
            sample)))
        return {"status": "RESPONSE", "shape_keys": keyset,
                "response_sha256": ev["sha256"],
                "source_object_links_in_raw_json": candidates[:30],
                "source_object_count": len(candidates),
                "schema_excerpt": sample[:3200]}
    except Exception as exc:
        return {"status": "HOLD_ACCESS",
                "error": type(exc).__name__ + ": " + str(exc)[:250]}


def inspect(provider, candidate_json, out):
    source = json.loads(candidate_json.read_text(encoding="utf-8"))
    if source.get("provider") != provider or source.get("visible_artworks_integrated") != 0:
        raise ValueError("Source evidence provenance missing/mismatch")
    candidates = source.get("candidates")
    if not isinstance(candidates, list) or len(candidates) > 100:
        raise ValueError("Invalid source candidate file")
    ids = [row["source_id"] for row in candidates]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate museum source IDs")
    if provider == "getty":
        rows, evidence = [], {"activity_stream": getty_activity_shape()}
    else:
        func = inspect_belvedere if provider == "belvedere" else inspect_yale_record
        limit = 100 if provider == "belvedere" else 30
        rows = []
        with ThreadPoolExecutor(max_workers=5 if provider == "belvedere" else 3) as pool:
            jobs = {pool.submit(func, x): x for x in candidates[:limit]}
            for job in as_completed(jobs):
                rows.append(job.result())
        rows.sort(key=lambda x: x["source_id"])
        evidence = {"total_candidate_ids": len(candidates),
                    "detail_requests_attempted": len(rows),
                    "source_record_access_counts": dict(Counter(x["status"] for x in rows))}
    out.mkdir(parents=True, exist_ok=True)
    data = {"schema": "artdrift.fasttrack4.detail_validation.v1",
            "provider": provider,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
            "upstream_candidate_count": len(candidates),
            "publishing_allowed": False,
            "artworks_added_to_app": 0,
            "publication_gate": "HOLD_PUBLISH",
            "source_evidence": evidence,
            "rows": rows}
    (out / (provider + "_detail_validation.json")).write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("FASTTRACK4_DETAIL", provider, "input", len(candidates),
          "verified_for_publication", 0, "rows_tested", len(rows), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=("getty", "yale", "belvedere"), required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    inspect(args.provider, args.input, args.out)


if __name__ == "__main__":
    main()
