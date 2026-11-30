#!/usr/bin/env python3
"""Fast Track 4: official Getty/Yale records + Commons Belvedere candidates.

This is SOURCE DISCOVERY, not import. Up to 100 independently keyed objects
per provider, each quarantined in HOLD_PENDING_IMAGE_RIGHTS_OR_DELIVERY.
Capped HTTPS GETs only; no auth bypass, login, APIs requiring payment,
automated publication or speculative licensing. Separate provider artifacts
enable later exact-source image decoding and the six-locale editorial pass.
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
import time
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

UA = "ArtDrift-Museum-FastTrack/2026-11-30 (public sources; contact via GitHub)"
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
GETTY = "https://data.getty.edu/museum/collection"
YALE = "https://harvester-bl.britishart.yale.edu/oaicatmuseum/OAIHandler"
COMMONS = "https://commons.wikimedia.org/w/api.php"
MUSEUMS = {"getty", "yale", "belvedere"}
ALLOWED_HOSTS = {
    "getty": {"data.getty.edu"},
    "yale": {"harvester-bl.britishart.yale.edu"},
    "belvedere": {"commons.wikimedia.org"},
}
MAX_BYTES = 5_000_000


def fetch(url, provider, *, timeout=24):
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS[provider]
            or parsed.username or parsed.password or parsed.fragment):
        raise ValueError("Invalid/nonapproved HTTPS upstream " + url[:120])
    request = Request(url, headers={"User-Agent": UA, "Accept": "application/json, application/xml, text/xml;q=0.8"})
    with urlopen(request, timeout=timeout) as response:
        if response.status != 200:
            raise OSError("HTTP " + str(response.status))
        raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("Upstream payload exceeded byte cap")
        effective = urlsplit(response.geturl())
        if effective.scheme != "https" or effective.hostname not in ALLOWED_HOSTS[provider]:
            raise ValueError("Unsafe redirect to nonapproved host")
        return raw, {"url": url, "effective": response.geturl(),
                     "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                     "http_status": response.status}


def get_json(url, provider):
    raw, evidence = fetch(url, provider)
    return json.loads(raw), evidence


def source_link_ids(value, *, depth=0):
    """Conservative source-native object IDs from structured ActivityStream."""
    if depth > 7:
        return set()
    found = set()
    if isinstance(value, dict):
        for k, v in value.items():
            if k in {"id", "object", "target"} and isinstance(v, str):
                if re.fullmatch(r"https://data\.getty\.edu/museum/collection/object/[0-9a-f-]{36}", v):
                    found.add(v)
            if isinstance(v, (list, dict)):
                found.update(source_link_ids(v, depth=depth + 1))
            elif k in {"object", "target"} and isinstance(v, str):
                if re.fullmatch(r"https://data\.getty\.edu/museum/collection/object/[0-9a-f-]{36}", v):
                    found.add(v)
    elif isinstance(value, list):
        for child in value:
            found.update(source_link_ids(child, depth=depth + 1))
    return found


def rights_of_visuals(obj):
    """Getty source CC0 is distinct from the *full linked VisualItem* rights."""
    if obj.get("type") != "VisualItem":
        return []
    licenses = [
        c.get("id") for v in obj.get("subject_to", [])
        if isinstance(v, dict) for c in v.get("classified_as", [])
        if isinstance(c, dict)
    ]
    accepted = {CC0, "http://creativecommons.org/publicdomain/zero/1.0/"}
    if not any(x in accepted for x in licenses):
        return []
    return [{"id": obj.get("id"), "rights": CC0}]


def getty_visual_item_urls(obj):
    """The Getty object carries linked VisualItem stubs; fetch each separately."""
    urls = []
    for media in obj.get("shows", []):
        if not isinstance(media, dict) or media.get("type") != "VisualItem":
            continue
        url = media.get("id")
        if (isinstance(url, str) and re.fullmatch(
            r"https://data\.getty\.edu/media/image/[0-9a-f-]{36}", url)
            and url not in urls):
            urls.append(url)
    return urls[:4]


def getty_thumb_from_visual(item):
    for digital in item.get("digitally_shown_by", []):
        if not isinstance(digital, dict):
            continue
        for access in digital.get("access_point", []):
            if not isinstance(access, dict):
                continue
            url = access.get("id", "")
            parsed = urlsplit(url)
            if (parsed.scheme == "https" and parsed.hostname == "media.getty.edu"
                and parsed.path.startswith("/iiif/image/")
                and parsed.path.endswith(".jpg")
                and not parsed.query and not parsed.fragment
                and "Thumbnail" in str(access.get("_label", ""))):
                return url
    return None


def label_painting(obj):
    labels = " ".join(
        str(x.get("_label", "")) for x in obj.get("classified_as", [])
        if isinstance(x, dict)).lower()
    return "painting" in labels


def getty_record(url):
    try:
        data, ev = get_json(url, "getty")
        if data.get("type") != "HumanMadeObject" or data.get("id") != url:
            return {"status": "HOLD_NOT_A_SOURCE_OBJECT", "id": url}
        painting = label_painting(data)
        media = []
        if painting:
            for media_url in getty_visual_item_urls(data):
                try:
                    visual, rights_ev = get_json(media_url, "getty")
                    if (visual.get("type") != "VisualItem" or
                        visual.get("id") != media_url or
                        not rights_of_visuals(visual)):
                        continue
                    thumb = getty_thumb_from_visual(visual)
                    if thumb:
                        media.append({"visual_item_url": media_url,
                                      "visual_item_sha256": rights_ev["sha256"],
                                      "rights": CC0, "thumbnail_url": thumb})
                except Exception:
                    # An unavailable VisualItem is NEVER evidence of CC0.
                    continue
        return {"source_id": url, "source_label": data.get("_label", "")[:300],
                "source_type_painting": painting,
                "cc0_visual_items": media,
                "source_sha256": ev["sha256"],
                "status": "HOLD_PENDING_IMAGE_DECODING_AND_ARTIST_METADATA",
                "image_downloaded": False, "metadata_source_url": url}
    except Exception as exc:
        return {"source_id": url, "status": "HOLD_SOURCE_ERROR",
                "error": type(exc).__name__ + ": " + str(exc)[:180]}


def getty_recent_page_numbers(root, *, pages=50):
    """Use the source's advertised last ActivityStream page, not 2020 page 1.

    Page 1 contained only Group/Person entities in the actual 2026 runner.
    Never fabricate a page number; fail closed if Getty stops advertising it.
    """
    last = root.get("last") if isinstance(root, dict) else None
    if isinstance(last, dict):
        last = last.get("id")
    if not isinstance(last, str):
        raise ValueError("Getty ActivityStream does not advertise last page")
    match = re.fullmatch(
        r"https://data\.getty\.edu/museum/collection/activity-stream/page/(\d+)",
        last,
    )
    if not match:
        raise ValueError("Unexpected Getty ActivityStream last-page URL")
    n = int(match.group(1))
    if n < 1:
        raise ValueError("Bad Getty ActivityStream page number")
    if pages <= 12:
        return list(range(n, max(0, n - pages), -1))
    # Recent pages contained mostly individual manuscript folios. Sample
    # several historical epochs of the *advertised* institutional stream
    # instead of mistakenly counting 100 folios as 100 diverse paintings.
    anchors = [n, max(1, n - 400), int(n * .9), int(n * .75),
               int(n * .60), int(n * .45), int(n * .30),
               int(n * .15), int(n * .06)]
    per_window = max(1, pages // len(anchors))
    selected, seen = [], set()
    for anchor in anchors:
        for i in range(per_window):
            page = max(1, anchor - i)
            if page not in seen:
                selected.append(page)
                seen.add(page)
    return selected[:pages]


def getty_diverse_selection(rows, target=100):
    """Prefer actual standalone paintings; cap repeat manuscript volumes."""
    standalone, manuscripts = [], []
    for row in rows:
        label = row.get("source_label", "")
        if re.search(r"\\bMs\\.|\\bfol\\.", label, re.I):
            manuscripts.append(row)
        else:
            standalone.append(row)
    result = standalone[:target]
    quota = {}
    for row in manuscripts:
        if len(result) >= target:
            break
        label = row.get("source_label", "")
        group = re.search(r"Ms\\.([^,)]{2,65})", label, re.I)
        series = group.group(1).strip().lower() if group else label[:40].lower()
        if quota.get(series, 0) >= 2:
            continue
        quota[series] = quota.get(series, 0) + 1
        result.append(row)
    return result, {"eligible_standalone": len(standalone),
                    "eligible_manuscript_folios": len(manuscripts),
                    "selected_standalone": sum(x in standalone for x in result),
                    "selected_manuscript_folios": sum(x in manuscripts for x in result),
                    "manuscript_series_quotas": quota}


def collect_getty(target=100, pages=100):
    ids, pages_ok, errors = set(), [], []
    try:
        index, index_ev = get_json(GETTY + "/activity-stream", "getty")
        page_numbers = getty_recent_page_numbers(index, pages=pages)
        index_hash = index_ev["sha256"]
    except Exception as exc:
        return [], {"root_error": type(exc).__name__ + ": " + str(exc)[:200],
                    "activity_pages_read": [], "distinct_source_object_urls": 0}
    for page in page_numbers:
        url = f"{GETTY}/activity-stream/page/{page}"
        try:
            data, ev = get_json(url, "getty")
            found = source_link_ids(data)
            ids.update(found)
            pages_ok.append({"page": page, "hash": ev["sha256"],
                             "object_ids": len(found)})
        except Exception as exc:
            errors.append({"page": page, "error": type(exc).__name__ + ": " + str(exc)[:160]})
            if len(errors) >= 5:
                break
    records = []
    selected = sorted(ids)[:max(target * 6, 100)]
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(getty_record, u): u for u in selected}
        for task in as_completed(futures):
            records.append(task.result())
    records.sort(key=lambda x: x.get("source_id", ""))
    valid = [x for x in records if x.get("source_type_painting") and x.get("cc0_visual_items")]
    selected, diversity = getty_diverse_selection(valid, target=target)
    return selected, {
        "diversity_selection": diversity,
        "root_activity_stream_sha256": index_hash,
        "activity_pages_read": pages_ok, "activity_page_errors": errors,
        "distinct_source_object_urls": len(ids),
        "object_records_attempted": len(records),
        "painting_with_explicit_cc0_visual_item": len(valid),
        "example_hold": next((x for x in records if x["status"] == "HOLD_SOURCE_ERROR"), None),
    }


def collect_yale(target=100):
    """Use lightweight OAI identifiers; metadata/image rights separately HOLD."""
    calls = []
    for prefix in ("lido", "oai_dc"):
        query = urlencode({"verb": "ListIdentifiers", "metadataPrefix": prefix})
        url = YALE + "?" + query
        try:
            raw, ev = fetch(url, "yale", timeout=45)
            root = ET.fromstring(raw)
            ns = "{http://www.openarchives.org/OAI/2.0/}"
            ids = [e.text.strip() for e in root.findall(".//"+ns+"header/"+ns+"identifier")
                   if e.text and e.text.strip()]
            token = root.find(".//"+ns+"resumptionToken")
            calls.append({"prefix": prefix, "status": "RESPONSE", "sha256": ev["sha256"],
                          "identifiers": len(ids),
                          "resumption_token_received": bool(token is not None and token.text)})
            if ids:
                return [
                    {"source_id": identifier, "metadata_prefix": prefix,
                     "artwork_type_verified": False, "image_license_verified": False,
                     "status": "HOLD_SOURCE_DETAILS_AND_IMAGE_RIGHTS"}
                    for identifier in dict.fromkeys(ids[:target])
                ], {"calls": calls}
        except Exception as exc:
            calls.append({"prefix": prefix, "status": "HOLD_ACCESS",
                          "error": type(exc).__name__ + ": " + str(exc)[:180]})
    return [], {"calls": calls}


def exact_open_license(info):
    meta = info.get("extmetadata", {})
    if not isinstance(meta, dict):
        return False
    license_value = str(meta.get("LicenseShortName", {}).get("value", "")).strip().lower()
    restricted = str(meta.get("Copyrighted", {}).get("value", "")).lower()
    return license_value in {"cc0", "public domain"} and restricted in {"false", "0", ""}


def collect_belvedere(target=100):
    """Commons candidates are not museum inventory; require official cross-check."""
    categories = (
        "Category:Paintings in the Belvedere (Vienna)",
        "Category:Paintings in the Österreichische Galerie Belvedere",
    )
    candidates, calls, seen = [], [], set()
    for category in categories:
        params = {
            "action": "query", "format": "json", "generator": "categorymembers",
            "gcmtitle": category, "gcmtype": "file", "gcmlimit": 100,
            "prop": "imageinfo", "iiprop": "url|extmetadata",
            "iiextmetadatafilter": "LicenseShortName|Copyrighted|Artist|Credit",
        }
        try:
            data, ev = get_json(COMMONS + "?" + urlencode(params), "belvedere")
            pages = data.get("query", {}).get("pages", {})
            calls.append({"category": category, "status": "RESPONSE",
                          "pages": len(pages), "sha256": ev["sha256"]})
            for page in pages.values():
                title = page.get("title", "")
                info = (page.get("imageinfo") or [{}])[0]
                url = info.get("url", "")
                if not exact_open_license(info) or not url.startswith("https://"):
                    continue
                pageid = page.get("pageid")
                if not isinstance(pageid, int) or pageid in seen:
                    continue
                seen.add(pageid)
                candidates.append({
                    "source_id": "commons:" + str(pageid),
                    "commons_page": "https://commons.wikimedia.org/?curid=" + str(pageid),
                    "image_url": url,
                    "license_evidence": info.get("extmetadata", {}),
                    "collection_claim": category,
                    "museum_object_metadata_verified": False,
                    "image_pixels_decoded": False,
                    "status": "HOLD_OFFICIAL_MUSEUM_OBJECT_AND_IMAGE_REVIEW",
                })
        except Exception as exc:
            calls.append({"category": category, "status": "HOLD_ACCESS",
                          "error": type(exc).__name__ + ": " + str(exc)[:180]})
    return candidates[:target], {"calls": calls, "commons_cc0_source_candidates": len(candidates)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=sorted(MUSEUMS), required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--target", type=int, default=100)
    args = parser.parse_args()
    if not 1 <= args.target <= 100:
        raise ValueError("Target must be <=100")
    if args.provider == "getty":
        rows, evidence = collect_getty(args.target)
    elif args.provider == "yale":
        rows, evidence = collect_yale(args.target)
    else:
        rows, evidence = collect_belvedere(args.target)
    ids = [r["source_id"] for r in rows]
    if len(ids) != len(set(ids)) or len(rows) > args.target:
        raise AssertionError("Overlapping source IDs or oversized wave")
    if any(not x["status"].startswith("HOLD_") for x in rows):
        raise AssertionError("Research-only batch cannot contain APPROVED")
    payload = {
        "schema": "artdrift.fasttrack4.deep.v1",
        "provider": args.provider, "created_utc": datetime.now(timezone.utc).isoformat(),
        "target": args.target, "source_candidates": len(rows),
        "visible_artworks_integrated": 0, "licensed_images_downloaded": 0,
        "six_locale_descriptions_generated": 0,
        "source_evidence": evidence,
        "candidates": rows,
        "conclusion": "HOLD — image rights, on-device delivery, artist/date and 6 locales remain independently gated",
    }
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / (args.provider + "_candidate_wave.json")
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    print("FASTTRACK4_DEEP", args.provider, "source_candidates", len(rows),
          "integrated", 0, "recorded", str(path), flush=True)


if __name__ == "__main__":
    main()
