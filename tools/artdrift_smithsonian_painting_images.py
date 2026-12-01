#!/usr/bin/env python3
"""Source-bound, official-image-first Smithsonian painting import candidate.

Never elevate other Smithsonian types (prints/textiles/photos) to paintings.
Only CC0, explicit public-domain row, original Smithsonian IDS image and an
artist whose parsed death year precedes the 2026 life+70 boundary are eligible.
A decoded WebP and SHA256 provenance record are mandatory before inclusion.
All output is staged (not installed into the Android/Web app by this script).
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import html
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen

from PIL import Image

Image.MAX_IMAGE_PIXELS = 24_000_000
UA = "ArtDrift-Smithsonian-ImageAudit/1.0"
SOURCE = Path("assets/museums/catalog_new_museums.json")
POLICY = "https://www.si.edu/openaccess"
MUSEUMS = {
    "Hirshhorn Museum and Sculpture Garden",
    "Smithsonian National Museum of African Art",
    "Smithsonian National Museum of African American History and Culture",
}
LOCALES = ("it", "en", "fr", "es", "de", "pt")
WORDS = {
    "it": ('«{title}» è un dipinto conservato presso {museum}.',
           'L’autore riportato è «{artist}»; la datazione registrata è «{date}».'),
    "en": ('“{title}” is a painting held by {museum}.',
           'The credited artist is “{artist}”; the recorded date is “{date}”.'),
    "fr": ('« {title} » est une peinture conservée par {museum}.',
           'L’artiste indiqué est « {artist} » ; la datation enregistrée est « {date} ».'),
    "es": ('«{title}» es una pintura conservada en {museum}.',
           'El artista acreditado es «{artist}»; la fecha registrada es «{date}».'),
    "de": ('„{title}“ ist ein Gemälde in der Sammlung von {museum}.',
           'Als Künstler ist „{artist}“ angegeben; die Datierung lautet „{date}“.'),
    "pt": ('“{title}” é uma pintura conservada no {museum}.',
           'O artista creditado é “{artist}”; a data registada é “{date}”.'),
}

def plain(value: object, max_len: int = 450) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", "", html.unescape(
        str(value or "")))).strip()[:max_len]

def artist_death(artist: str) -> int | None:
    spans = re.findall(r"(?<!\d)(1[6789]\d{2})\s*[-–—]\s*(1[789]\d{2}|20\d{2})(?!\d)", artist)
    if len(spans) != 1:
        return None
    birth, death = map(int, spans[0])
    if not (birth <= death <= 1955):
        return None
    return death

def source_pre1800_anonymous_icon(row: dict) -> bool:
    """Three museum-catalogued historical Ethiopian icons; no death-year guess.

    The official source explicitly dates these works centuries before modern
    copyright while identifying the religious tradition instead of a painter.
    Still requires item-level CC0 media and museum public-domain flags.
    """
    return (row.get("museum_name") ==
            "Smithsonian National Museum of African Art" and
            plain(row.get("artist_title")) == "Ethiopian Orthodox" and
            plain(row.get("date_display")) in {
                "Late18th century", "15th-16th century",
                "Mid-late 17th century"
            } and row.get("artwork_type_title") == "Painting" and
            row.get("is_public_domain") is True and
            row.get("rights_license") == "CC0")


def safe_ids_image(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        p = urlsplit(value)
        q = parse_qs(p.query, strict_parsing=True)
        return (p.scheme == "https" and p.hostname == "ids.si.edu" and
            p.port in (None, 443) and p.username is None and
            p.password is None and not p.fragment and
            p.path == "/ids/deliveryService" and
            set(q) == {"id", "max"} and len(q["id"]) == 1 and
            len(q["max"]) == 1 and q["max"][0] == "320" and
            bool(re.fullmatch(r"[a-zA-Z0-9._-]{5,125}", q["id"][0])))
    except (ValueError, KeyError):
        return False

def painting_candidate(row: dict) -> tuple[dict | None, str]:
    if not isinstance(row, dict):
        return None, "NON_OBJECT"
    if row.get("artwork_type_title") != "Painting":
        return None, "NON_PAINTING"
    if row.get("museum_source") != "smithsonian" or (
            row.get("museum_name") not in MUSEUMS):
        return None, "MUSEUM_SOURCE_MISMATCH"
    if row.get("rights_license") != "CC0" or (
            row.get("rights_evidence_url") != POLICY or
            row.get("is_public_domain") is not True):
        return None, "SOURCE_IMAGE_RIGHTS_NOT_CC0"
    if artist_death(plain(row.get("artist_title"))) is None and not (
            source_pre1800_anonymous_icon(row)):
        return None, "UNDERLYING_ARTIST_RIGHTS_UNCLEAR"
    if not safe_ids_image(row.get("remote_preview_url")):
        return None, "UNTRUSTED_IMAGE_HOST"
    if (not isinstance(row.get("id"), int) or
            not 6_000_000_000 <= row["id"] < 7_000_000_000):
        return None, "NON_NATIVE_ID"
    native = plain(row.get("museum_native_id"), 180)
    if not re.fullmatch(r"[a-z0-9]+:[A-Za-z0-9_.-]+", native):
        return None, "UNTRUSTED_NATIVE_ID"
    if not plain(row.get("title")) or not plain(row.get("date_display")):
        return None, "MISSING_ARTWORK_FACTS"
    candidate = dict(row)
    candidate["title"] = plain(row["title"])
    candidate["artist_title"] = plain(row["artist_title"])
    candidate["date_display"] = plain(row["date_display"])
    candidate["source_identity"] = "smithsonian:" + str(row["id"])
    candidate["bootstrap_asset"] = (
        "assets/museums/thumbs/smithsonian_" + str(row["id"]) + ".webp")
    candidate["image_license_url"] = (
        "https://creativecommons.org/publicdomain/zero/1.0/")
    return candidate, "SOURCE_RIGHTS_CANDIDATE"

def source_image(url: str) -> bytes:
    if not safe_ids_image(url):
        raise ValueError("Untrusted Smithsonian image URL")
    req = Request(url, headers={"User-Agent": UA, "Accept": "image/jpeg,image/png"})
    with urlopen(req, timeout=20) as res:
        if res.status != 200:
            raise OSError("HTTP " + str(res.status))
        # IDS may internally redirect to a CDN; do not silently admit
        # unapproved image hosts or arbitrary upload services.
        redirect = urlsplit(res.geturl())
        if redirect.scheme != "https" or redirect.hostname != "ids.si.edu":
            raise ValueError("Unapproved image redirect")
        content = res.read(7_500_001)
    if len(content) > 7_500_000:
        raise ValueError("Image too large")
    return content

def convert_image(data: bytes):
    with Image.open(BytesIO(data)) as original:
        original.load()
        w, h = original.size
        if w < 200 or h < 190 or not .3 <= w / h <= 3.2:
            raise ValueError("Invalid source image geometry")
        img = original.convert("RGB")
        img.thumbnail((480, 480), Image.Resampling.LANCZOS)
        encoded = None
        for quality in (76, 67, 58, 48, 38):
            dest = BytesIO()
            img.save(dest, format="WEBP", quality=quality, method=5)
            if dest.tell() <= 32_000:
                encoded = dest.getvalue()
                break
        if encoded is None or not encoded.startswith(b"RIFF") or (
                encoded[8:12] != b"WEBP"):
            raise ValueError("No valid bounded WebP")
    return encoded, (w, h)

def audit_one(row: dict, get=source_image):
    record, outcome = painting_candidate(row)
    source_id = plain(row.get("museum_native_id"))
    if record is None:
        return None, None, {"source_id": source_id, "status": "HOLD_" + outcome}
    try:
        payload = get(record["remote_preview_url"])
        webp, dimensions = convert_image(payload)
        record["thumbnail"] = {"width": dimensions[0],
                               "height": dimensions[1]}
        return record, webp, {
            "source_id": source_id, "app_id": record["id"],
            "museum": record["museum_name"], "status": "SOURCE_IMAGE_VALIDATED",
            "source_row_sha256": hashlib.sha256(json.dumps(row,
                sort_keys=True, ensure_ascii=False).encode()).hexdigest(),
            "official_image_url": record["remote_preview_url"],
            "source_image_sha256": hashlib.sha256(payload).hexdigest(),
            "webp_sha256": hashlib.sha256(webp).hexdigest(),
            "webp_bytes": len(webp),
            "image_width": dimensions[0], "image_height": dimensions[1],
            "object_cc0_evidence": POLICY,
            "source_artist_death": artist_death(record["artist_title"]),
            "source_anonymous_pre1800": source_pre1800_anonymous_icon(record),
        }
    except Exception as exc:
        return None, None, {"source_id": source_id,
            "status": "HOLD_IMAGE_ERROR",
            "error_type": type(exc).__name__}

def factual_captions(record: dict) -> dict:
    facts = {k: record[k] for k in ("title", "artist_title", "date_display",
                                  "museum_name")}
    return {locale: {
        "short": WORDS[locale][0].format(title=facts["title"],
            museum=facts["museum_name"], artist=facts["artist_title"],
            date=facts["date_display"]),
        "detail": WORDS[locale][1].format(title=facts["title"],
            museum=facts["museum_name"], artist=facts["artist_title"],
            date=facts["date_display"]),
    } for locale in LOCALES}

def build(out: Path, *, source: Path = SOURCE, workers: int = 6):
    if not (1 <= workers <= 8):
        raise ValueError("Unbounded source worker count")
    entries = json.loads(source.read_text())
    if not isinstance(entries, list):
        raise ValueError("Invalid source fixture")
    paint = [x for x in entries if isinstance(x, dict) and
             x.get("artwork_type_title") == "Painting"]
    if len(paint) > 100:
        raise ValueError("Unexpected oversize paintings pack")
    rows, logs, images = [], [], {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(audit_one, row): row for row in paint}
        for fut in as_completed(futures):
            record, webp, log = fut.result()
            logs.append(log)
            if record:
                rows.append(record)
                images[record["id"]] = webp
            print("SMITHSONIAN_IMAGE_RIGHTS", log["source_id"],
                  log["status"], flush=True)
    rows.sort(key=lambda x: x["id"])
    keys = [(x["museum_source"], x["id"]) for x in rows]
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate real Smithsonian ID")
    out.mkdir(parents=True, exist_ok=True)
    (out / "thumbs").mkdir(exist_ok=True)
    for record in rows:
        (out / "thumbs" / ("smithsonian_" + str(record["id"]) + ".webp")).write_bytes(
            images[record["id"]])
    (out / "smithsonian_verified_paintings.json").write_text(json.dumps(
        rows, ensure_ascii=False, indent=2) + "\n")
    # These are machine-factual caption drafts: not an unauthorized claim
    # to have individually approved editorial translations.
    drafts = [{"source_identity": x["source_identity"],
               "source_facts": {"title": x["title"],
                 "artist": x["artist_title"], "date": x["date_display"],
                 "museum": x["museum_name"]},
               "status": "DRAFT_SOURCE_BOUND", "locales": factual_captions(x)}
              for x in rows]
    (out / "smithsonian_six_locale_drafts.json").write_text(json.dumps(
        drafts, ensure_ascii=False, indent=2) + "\n")
    counts = dict(Counter(x["status"] for x in logs))
    report = {"schema": "artdrift.smithsonian.iiif_image_gate.v1",
              "reviewed_utc": datetime.now(timezone.utc).isoformat(),
              "candidate_paintings": len(paint), "verified_images": len(rows),
              "museum_counts": dict(Counter(x["museum_name"] for x in rows)),
              "six_locale_factual_drafts": 6 * len(rows),
              "source_statuses": counts, "records": logs,
              "app_publication": "HOLD_APP_ASSET_INTEGRATION"}
    (out / "smithsonian_image_review.json").write_text(json.dumps(
        report, ensure_ascii=False, indent=2) + "\n")
    print("SMITHSONIAN_VERIFIED_PAINTINGS", len(rows),
          "MUSEUMS", len(report["museum_counts"]),
          "SOURCE_HOLDS", counts, flush=True)
    return report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    build(args.out, source=args.source, workers=args.workers)

if __name__ == "__main__":
    main()
