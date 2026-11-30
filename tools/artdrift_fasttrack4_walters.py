#!/usr/bin/env python3
"""Walters FAST TRACK: import at most 100 genuine CC0 image-backed paintings.

Official static Walters dataset, not the retired API. Image bytes are fetched
from the museum, decoded and converted to light WebP previews. Canonical item
IDs, source SHA256, artist credits and rights are retained. Nothing is
considered imported without the matching verified image in this same commit.

This script executes in an isolated GitHub Actions PR runner. No paid APIs.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from datetime import datetime, timezone
import hashlib
from io import BytesIO, StringIO
import json
from pathlib import Path
import re
import urllib.parse
import urllib.request

from PIL import Image, UnidentifiedImageError

BASE = "https://raw.githubusercontent.com/WaltersArtMuseum/api-thewalters-org/main"
RIGHTS = "https://thewalters.org/about/policies/rights-reproductions/"
MUSEUM = "The Walters Art Museum"
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
UA = "ArtDrift/0.4 (official Walters CC0 ingestion; no paid API)"
Image.MAX_IMAGE_PIXELS = 30_000_000
IMAGE_ROOT = "https://art.thewalters.org/images/raw/"
LOCALES = ("it", "en", "fr", "es", "de", "pt")
WORDS = {
 "it": ('«{title}» è un dipinto attribuito a «{artist}».',
        'La datazione riportata dal {museum} è «{date}». La tecnica registrata è «{medium}».',
        'Il catalogo non specifica la tecnica.'),
 "en": ('“{title}” is a painting credited to “{artist}”.',
        'The {museum} records its date as “{date}”. The listed medium is “{medium}”.',
        'The catalogue does not specify the medium.'),
 "fr": ('« {title} » est une peinture attribuée à « {artist} ».',
        'Le musée {museum} indique la datation « {date} ». La technique mentionnée est « {medium} ».',
        'Le catalogue ne précise pas la technique.'),
 "es": ('«{title}» es una pintura atribuida a «{artist}».',
        'El museo {museum} registra la fecha «{date}». La técnica indicada es «{medium}».',
        'El catálogo no especifica la técnica.'),
 "de": ('„{title}“ ist ein Gemälde, das „{artist}“ zugeschrieben wird.',
        'Das Museum {museum} datiert es auf „{date}“. Als Technik ist „{medium}“ angegeben.',
        'Der Katalog gibt keine Technik an.'),
 "pt": ('“{title}” é uma pintura atribuída a “{artist}”.',
        'O museu {museum} regista a datação “{date}”. A técnica indicada é “{medium}”.',
        'O catálogo não especifica a técnica.'),
}
UNKNOWN = {
 "it": "artista non identificato", "en": "unidentified artist",
 "fr": "artiste non identifié", "es": "artista no identificado",
 "de": "nicht identifizierter Künstler", "pt": "artista não identificado",
}


def get(url, max_bytes=40_000_000, timeout=22):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "*/*",
    })
    with urllib.request.urlopen(req, timeout=timeout) as response:
        if response.status != 200:
            raise OSError("HTTP " + str(response.status))
        data = response.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise ValueError("Too many bytes from source " + url)
        return data


def official_raw_csv(filename):
    if filename not in ("art.csv", "media.csv", "creators.csv"):
        raise ValueError("Unapproved source file")
    raw = get(BASE + "/" + filename)
    # Several official CSV rows have explicit null cells. Normalize them at
    # the ingestion boundary rather than turning a single incomplete credit
    # into a full-batch failure or an invented artist.
    parsed = csv.DictReader(StringIO(raw.decode("utf-8-sig")))
    records = [{k: v if isinstance(v, str) else ""
                for k, v in record.items() if isinstance(k, str)}
               for record in parsed]
    return records, hashlib.sha256(raw).hexdigest()


def official_image(url):
    p = urllib.parse.urlsplit(url)
    return (p.scheme == "https" and p.netloc == "art.thewalters.org"
            and p.path.startswith("/images/raw/") and
            p.path.lower().endswith((".jpg", ".jpeg", ".png"))
            and not p.query and not p.fragment)


def painting(row):
    name = " ".join((row.get("ObjectName", ""), row.get("Classification", ""))).lower()
    if not re.search(r"\bpaintings?\b", name):
        return False
    year = row.get("DateEndYear", "").strip()
    if not year or not year.lstrip("-").isdigit() or int(year) > 1930:
        return False
    if not row.get("Title", "").strip() or not row.get("DateText", "").strip():
        return False
    url = urllib.parse.urlsplit(row.get("ResourceURL", ""))
    return (url.scheme == "https" and url.netloc == "purl.thewalters.org"
            and url.path.startswith("/art/"))


def artist_credit(row, authors):
    values = row.get("Creators", "").split("|")
    for value in values:
        k = value.strip()
        if k and k in authors:
            return authors[k]
    return "Unidentified artist"


def render_six_locals(row, artist):
    raw = {
        "title": row["Title"].strip(), "artist": artist,
        "date": row["DateText"].strip(),
        "museum": MUSEUM, "medium": row.get("Medium", "").strip(),
    }
    out = {}
    for locale in LOCALES:
        short, detail, no_medium = WORDS[locale]
        fields = {**raw, "artist": (UNKNOWN[locale] if artist ==
                  "Unidentified artist" else artist)}
        text = detail.format_map(fields) if fields["medium"] else (
            detail.partition(" La tecnica")[0] + " " + no_medium if locale == "it"
            else detail.partition(" The listed")[0] + " " + no_medium if locale == "en"
            else detail.partition(" La technique")[0] + " " + no_medium if locale == "fr"
            else detail.partition(" La técnica")[0] + " " + no_medium if locale == "es"
            else detail.partition(" Als Technik")[0] + " " + no_medium if locale == "de"
            else detail.partition(" A técnica")[0] + " " + no_medium)
        out[locale] = {"short": short.format_map(fields), "detail": text}
    return out


def convert_image(url):
    if not official_image(url):
        raise ValueError("Image URL not from official Walters media repository")
    data = get(url, max_bytes=12_000_000, timeout=14)
    with Image.open(BytesIO(data)) as im:
        im.load()
        w, h = im.size
        if w < 360 or h < 360 or not (0.32 <= w / h <= 3.2):
            raise ValueError(f"Image geometry unsuitable {w}x{h}")
        rgb = im.convert("RGB")
        rgb.thumbnail((480, 480), Image.Resampling.LANCZOS)
        encoded = None
        for quality in (78, 70, 60, 52, 45):
            out = BytesIO()
            rgb.save(out, format="WEBP", quality=quality, method=5)
            if out.tell() <= 32_000:
                encoded = out.getvalue()
                break
        if encoded is None:
            raise ValueError("Image exceeds mobile thumbnail byte limit")
        if not encoded.startswith(b"RIFF") or b"WEBP" not in encoded[:16]:
            raise ValueError("Invalid WebP encoder output")
    return encoded, {"width":w, "height":h,
                     "thumbnail_sha256": hashlib.sha256(encoded).hexdigest(),
                     "thumbnail_bytes": len(encoded),
                     "source_image_sha256": hashlib.sha256(data).hexdigest()}


def metadata_record(row, url, img, authors):
    native = row["ObjectID"].strip()
    if not native.isdecimal() or int(native) < 1:
        raise ValueError("Missing original Walters identifier")
    ident = 7_000_000_000 + int(native)
    credit = artist_credit(row, authors)
    return {
        "id": ident,
        "museum_source": "walters",
        "museum_native_id": native,
        "museum_name": MUSEUM,
        "source_identity": "walters:" + native,
        "title": row["Title"].strip(),
        "artist_title": credit,
        "date_display": row["DateText"].strip(),
        "artwork_type_title": "Painting",
        "medium_display": row.get("Medium", "").strip(),
        "credit_line": row.get("CreditLine", "").strip(),
        "dimensions_display": row.get("Dimensions", "").strip(),
        "is_public_domain": True,
        "rights_license": "CC0",
        "rights_evidence_url": RIGHTS,
        "image_license_url": CC0,
        "remote_preview_url": url,
        "remote_full_url": url,
        "remote_museum_url": row["ResourceURL"].strip(),
        "bootstrap_asset": f"assets/museums/thumbs/walters_{ident}.webp",
        "thumbnail": {"width": img["width"], "height": img["height"]},
        "subject_terms": [row.get("ObjectName", "").strip()] if row.get("ObjectName") else [],
    }


def select_rows(art, media, authors, known):
    ranked = defaultdict(list)
    for m in media:
        key = m.get("ObjectID", "").strip()
        url = m.get("ImageURL", "").strip()
        if key.isdecimal() and official_image(url):
            score = (
                m.get("IsPrimary", "").strip() == "1",
                m.get("MediaView", "").strip().lower() in ("front", "primary"),
                -(int(m.get("Rank", "100")) if m.get("Rank", "100").isdigit() else 100),
            )
            ranked[key].append((score, url))
    for k in ranked:
        ranked[k].sort(reverse=True)
    candidates, seen = [], set()
    for row in art:
        native = row.get("ObjectID", "").strip()
        if not painting(row) or not native.isdecimal() or native in seen:
            continue
        if f"walters:{native}" in known:
            continue
        if not ranked[native]:
            continue
        seen.add(native)
        candidates.append((row, ranked[native][0][1]))
    # Avoid a same-artist first-100 monoculture: deterministic round-robin.
    pools = defaultdict(list)
    for row, url in candidates:
        pools[artist_credit(row, authors)].append((row, url))
    names = sorted(pools)
    diverse = []
    pos = 0
    while True:
        round_items = [(pools[n][pos]) for n in names if len(pools[n]) > pos]
        if not round_items:
            break
        diverse.extend(round_items)
        pos += 1
    return diverse


def load_existing_catalog_keys(root):
    seen = set()
    for file in list((root / "assets/museums").glob("catalog*.json")) + [
        root / "assets/gallery/catalog.json"
    ]:
        try:
            content = json.loads(file.read_text())
        except (ValueError, OSError):
            continue
        if not isinstance(content, list):
            continue
        for row in content:
            if not isinstance(row, dict):
                continue
            if row.get("museum_source") == "walters" and row.get("museum_native_id"):
                seen.add("walters:" + str(row["museum_native_id"]))
    return seen


def build(root, out, *, target=100, max_fetch=340, workers=6):
    out.mkdir(parents=True, exist_ok=True)
    art, h_art = official_raw_csv("art.csv")
    media, h_media = official_raw_csv("media.csv")
    creators, h_creators = official_raw_csv("creators.csv")
    authors = {r["id"].strip(): r["name"].strip() for r in creators
               if r.get("id") and r.get("name", "").strip()}
    candidates = select_rows(
        art, media, authors, load_existing_catalog_keys(root))
    print("WALTERS_SOURCE_CANDIDATES", len(candidates), flush=True)
    sampled = candidates[:max_fetch]
    records, report_rows, rejected = [], [], Counter()
    seen = set()
    folder = out / "thumbs"
    folder.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(convert_image, url): (row, url)
                   for row, url in sampled}
        # Results are considered in completion order; stabilize output by ID.
        for future in as_completed(futures):
            row, url = futures[future]
            native = row["ObjectID"].strip()
            try:
                blob, metrics = future.result()
                if len(records) >= target:
                    continue
                record = metadata_record(row, url, metrics, authors)
                if native in seen:
                    raise ValueError("Duplicate Walters native ID")
                seen.add(native)
                dest = folder / f"walters_{record['id']}.webp"
                dest.write_bytes(blob)
                records.append(record)
                report_rows.append({
                    "id": native, "image_url": url,
                    "source_object": row["ResourceURL"],
                    "artwork_sha256": hashlib.sha256(
                        json.dumps(record, sort_keys=True, ensure_ascii=False
                                   ).encode("utf-8")).hexdigest(),
                    **metrics,
                    "rights": "Walters art+media official CC0",
                    "status": "SOURCE_IMAGE_VALIDATED",
                })
            except Exception as exc:
                rejected[type(exc).__name__ + ":" + str(exc)[:65]] += 1
    records.sort(key=lambda x: int(x["museum_native_id"]))
    report_rows.sort(key=lambda x: int(x["id"]))
    # Exactly one corresponding verified and budgeted WebP is required.
    files = list(folder.glob("*.webp"))
    if len(files) != len(records) or len({x["source_identity"] for x in records}) != len(records):
        raise ValueError("Duplicate IDs or thumbnail identity drift")
    for record in records:
        if not (folder / f"walters_{record['id']}.webp").exists():
            raise ValueError("Missing verified image " + record["source_identity"])
        if set(render_six_locals({
            "Title": record["title"], "DateText": record["date_display"],
            "Medium": record["medium_display"],
        }, record["artist_title"])) != set(LOCALES):
            raise ValueError("Incomplete six-locale source copy")
    manifest = {
        "schema": "artdrift.fasttrack4.walters.verified.v1",
        "provider": "walters", "museum": MUSEUM,
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_csv_sha256": {
            "art.csv": h_art, "media.csv": h_media,
            "creators.csv": h_creators,
        },
        "official_data_source": "https://github.com/WaltersArtMuseum/api-thewalters-org",
        "image_rights_evidence": RIGHTS,
        "media_host": IMAGE_ROOT,
        "raw_candidates": len(candidates),
        "attempted_images": len(sampled),
        "verified_artworks": len(records),
        "verified_mobile_previews": len(files),
        "target": target,
        "rejected_by_cause": dict(rejected),
        "records": report_rows,
        "historical_facts_independently_researched": False,
        "museum_source_metadata_exact": True,
        "copyright_review_note": "Official Walters CC0 static art/media license; older works only, individual third-party rights still app release concern",
    }
    (out / "catalog_fasttrack_walters_20261130_001.json").write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n")
    (out / "walters_qa.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print("WALTERS_VERIFIED", len(records), "/", target,
          "image-backed rights-source-linked paintings", flush=True)
    return len(records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--out", type=Path, default=Path("build/fasttrack4-walters"))
    parser.add_argument("--target", type=int, default=100)
    args = parser.parse_args()
    if not 1 <= args.target <= 100:
        parser.error("--target must be 1..100")
    count = build(args.root, args.out, target=args.target)
    if count == 0:
        raise SystemExit("No qualifying source-backed images: keep museum on HOLD")


if __name__ == "__main__":
    main()
