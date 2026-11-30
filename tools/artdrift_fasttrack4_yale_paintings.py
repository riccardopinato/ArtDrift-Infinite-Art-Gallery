#!/usr/bin/env python3
"""Yale Center for British Art: bounded OAI LIDO painting-only candidate wave.

This performs source-native OAI harvest, not a bulk image/license approval.
All source artworks remain HOLD until the IIIF manifest/item-specific rights,
a decoded image, curated six locales and runtime QA succeed. No paid APIs.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlencode
import xml.etree.ElementTree as ET

from artdrift_fasttrack4_deep_collect import fetch, YALE

NS = "{http://www.openarchives.org/OAI/2.0/}"
LIDO = "{http://www.lido-schema.org}"
RESTRICT_IDS = re.compile(r"^oai:tms\.ycba\.yale\.edu:[0-9]+$")
ALLOWED_IIIF = ("https://manifests.collections.yale.edu/",
                "https://images.collections.yale.edu/")


def parse_identifiers(raw):
    root = ET.fromstring(raw)
    errors = [e.text for e in root.findall(".//"+NS+"error") if e.text]
    if errors:
        raise ValueError("OAI identifiers error " + str(errors[:2]))
    values = [
        e.text.strip() for e in root.findall(".//"+NS+"header/"+NS+"identifier")
        if e.text and RESTRICT_IDS.fullmatch(e.text.strip())
    ]
    token = root.find(".//"+NS+"resumptionToken")
    return list(dict.fromkeys(values)), (token.text.strip() if token is not None and token.text else None)


def harvest_ids(limit=1000, *, offset=0, max_pages=42):
    # Offset windows traverse the provider's actual OAI pagination order.
    # Return unique identifiers in numeric order only AFTER slicing the window.
    # Never sort a partial set before selecting an offset (that could overlap cohorts).
    if not (1 <= limit <= 1000 and 0 <= offset <= 3000 and
            offset + limit <= 4000):
        raise ValueError('Invalid bounded Yale source window')
    tokens, seen, ordered, pages, key = set(), set(), [], [], None
    for index in range(max_pages):
        q = {"verb": "ListIdentifiers"}
        if key:
            q["resumptionToken"] = key
        else:
            q["metadataPrefix"] = "lido"
        xml, evidence = fetch(YALE + "?" + urlencode(q), "yale", timeout=50)
        ids, token = parse_identifiers(xml)
        new = [v for v in ids if v not in seen]
        seen.update(new)
        ordered.extend(new)
        pages.append({
            "page": index + 1, "identifiers_in_page": len(ids),
            "new_distinct_ids": len(new), "sha256": evidence["sha256"],
            "has_next_token": bool(token),
        })
        if len(ordered) >= offset + limit or not token or token in tokens:
            break
        tokens.add(token)
        key = token
    return sorted(ordered[offset:offset+limit],
                  key=lambda value: int(value.rsplit(':', 1)[-1])), pages


def lido_first(root, key):
    for e in root.iter():
        if e.tag.rsplit("}", 1)[-1] == key and e.text and e.text.strip():
            return e.text.strip()[:500]
    return ""


def lido_terms(root):
    terms = []
    for wrap in root.iter():
        if wrap.tag.rsplit("}", 1)[-1] == "objectWorkType":
            for value in wrap.iter():
                if value.tag.rsplit("}", 1)[-1] == "term" and value.text:
                    terms.append(value.text.strip().casefold())
    return terms


def inspect_oai(identifier):
    url = YALE + "?" + urlencode({
        "verb": "GetRecord", "metadataPrefix": "lido",
        "identifier": identifier,
    })
    try:
        raw, ev = fetch(url, "yale", timeout=42)
        root = ET.fromstring(raw)
        types = lido_terms(root)
        painting = any(x in ("painting", "paintings") for x in types)
        # Native Yale paintings only. 'drawing', 'print', 'watercolor' may be
        # art to research separately, not silently counted as painting.
        if not painting:
            return {"source_id": identifier, "is_painting": False,
                    "status": "HOLD_NOT_A_PAINTING"}
        title = lido_first(root, "appellationValue")
        date = lido_first(root, "displayDate")
        urls = [
            (e.text or "").strip() for e in root.iter()
            if e.tag.rsplit("}", 1)[-1] in ("linkResource", "linkObject")
            and e.text and any(e.text.strip().startswith(p) for p in ALLOWED_IIIF)
        ]
        return {
            "source_id": identifier, "is_painting": True,
            "source_title_unreviewed": title,
            "date_display_unreviewed": date,
            "lido_sha256": ev["sha256"],
            "type_terms": types[:8],
            "official_iiif_manifest": next((u for u in urls
                                           if "manifests.collections.yale.edu" in u), ""),
            "iiif_url_evidence_count": len(urls),
            "status": "HOLD_ITEM_IMAGE_RIGHTS_DATE_ARTIST_AND_LOCALE_QA",
        }
    except Exception as exc:
        return {"source_id": identifier, "is_painting": False,
                "status": "HOLD_OAI_RECORD_ERROR",
                "error": type(exc).__name__ + ": " + str(exc)[:160]}


def acquire(out, *, target=100, scan_ids=650, workers=5, offset=0):
    if not (1 <= target <= 100 and target <= scan_ids <= 1000
            and 0 <= offset <= 3000 and offset + scan_ids <= 4000
            and 1 <= workers <= 6):
        raise ValueError("Invalid bounded source acquisition parameters")
    ids, pages = harvest_ids(scan_ids, offset=offset)
    paintings, rejected, seen = [], Counter(), set()
    # Do not publish from completion-order samples. Every accepted source
    # identity is emitted in stable native-ID order.
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(inspect_oai, ident): ident for ident in ids}
        for fut in as_completed(futures):
            result = fut.result()
            if result["source_id"] in seen:
                raise ValueError("Duplicate OAI native ID")
            seen.add(result["source_id"])
            if result.get("is_painting"):
                paintings.append(result)
            else:
                rejected[result["status"]] += 1
    paintings.sort(key=lambda x: int(x["source_id"].rsplit(":", 1)[-1]))
    selected = paintings[:target]
    if any(x["status"] != "HOLD_ITEM_IMAGE_RIGHTS_DATE_ARTIST_AND_LOCALE_QA"
           for x in selected):
        raise AssertionError("A research row escaped the publication HOLD")
    payload = {
        "schema": "artdrift.ycba.painting_sources.v1",
        "provider": "yale", "fetched_utc": datetime.now(timezone.utc).isoformat(),
        "source": "official YCBA OAI-PMH LIDO GetRecord, exact native identifiers",
        "pages": pages, "source_ids_crawled": len(ids),
        "source_window_offset": offset, "source_window_size": scan_ids,
        "oai_records_queried": len(seen), "painting_records_found": len(paintings),
        "painting_candidates_selected": len(selected), "target": target,
        "rejected": dict(rejected),
        "artworks_added_to_app": 0, "images_verified": 0,
        "descriptions_approved": 0, "publication": "HOLD",
        "candidates": selected,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    print("YALE_REAL_OAI_HARVEST", len(ids), "IDs", len(paintings),
          "paintings", len(selected), "selected", "0 imported", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--target", type=int, default=100)
    parser.add_argument("--scan-ids", type=int, default=650)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--workers", type=int, default=5)
    opts = parser.parse_args()
    acquire(opts.out, target=opts.target, scan_ids=opts.scan_ids,
            workers=opts.workers, offset=opts.offset)


if __name__ == "__main__":
    main()
