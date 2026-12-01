#!/usr/bin/env python3
"""Fast Track 3.0 Art Drift: independent museum rights lanes and one safe importer.

Three disjoint research lanes: Yale University Art Gallery (NOT Yale Center for
British Art), mainland Europe and Australia. Each local WebP is admitted only
with a pinned official accession, explicit Commons file-level Public Domain,
real decoded source pixels and SHA256. Unverified/source-only IDs stay HOLD.
No local/paid LLM, site scraping, image synthesis, or commercial-rights bypass.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from PIL import Image, ImageFile

Image.MAX_IMAGE_PIXELS = 25_000_000
ImageFile.LOAD_TRUNCATED_IMAGES = False
ROOT_ID = 17_000_000_000
BASE = "assets/museums/"
PACK = BASE + "catalog_fasttrack_museum3_20261201_001.json"
AUDIT = "docs/evidence/ARTDRIFT_FASTTRACK3_MUSEUM_IMAGE_RIGHTS_20261201.json"
COUNTS = "test/support/fasttrack_counts.dart"
LICENCE = "https://creativecommons.org/publicdomain/mark/1.0/"
UA = "ArtDrift-FastTrack3/1.0 (+https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery)"
API = "https://commons.wikimedia.org/w/api.php"

# Exact, independently researched official inventory + Commons file identities.
# This is an allowlist of candidate objects, NOT automatic rights approval.
SOURCES = {
    "yale_night_cafe": {
        "lane": "yale", "museum_name": "Yale University Art Gallery, New Haven",
        "native_id": "1961.18.34", "title": "The Night Café",
        "artist": "Vincent van Gogh", "artist_died": 1890, "date": "1888",
        "official": "https://artgallery.yale.edu/collections/objects/12507",
        "file": "File:Van Gogh The Night Cafe.jpg",
        "provenance": "Yale University Art Gallery object 12507; Bequest of Stephen Carlton Clark; Commons file Public Domain must be checked live",
    },
    "khm_peasant_wedding": {
        "lane": "europe", "museum_name": "Kunsthistorisches Museum, Vienna",
        "native_id": "GG_1027", "title": "The Peasant Wedding",
        "artist": "Pieter Bruegel the Elder", "artist_died": 1569, "date": "c. 1567",
        "official": "https://www.khm.at/en/artworks/peasant-wedding-the-joy-of-peasants-1893",
        "file": "File:Pieter Bruegel d. Ä., , Kunsthistorisches Museum Wien, Gemäldegalerie - Bauernhochzeit - GG 1027 - Kunsthistorisches Museum.jpg",
        "provenance": "KHM Picture Gallery GG_1027; separately licensed Commons photograph must match",
    },
    "yale_whispered_words": {
        "lane": "yale", "museum_name": "Yale University Art Gallery, New Haven",
        "native_id": "1982.111.5", "title": "Parau Parau (Whispered Words)",
        "artist": "Paul Gauguin", "artist_died": 1903, "date": "1892",
        "official": "https://artgallery.yale.edu/collections/objects/26347",
        "file": "File:Parau Parau Whispered Words by Paul Gauguin 1892.jpeg",
        "provenance": "Independently checked official museum accession and Commons exact-file Public Domain candidate; verify live per-file metadata before admission",
    },
    "yale_paradise_lost": {
        "lane": "yale", "museum_name": "Yale University Art Gallery, New Haven",
        "native_id": "1971.114", "title": "Adam and Eve or Paradise Lost",
        "artist": "Paul Gauguin", "artist_died": 1903, "date": "c. 1890",
        "official": "https://artgallery.yale.edu/collections/objects/9448",
        "file": "File:Paul Gauguin - Le Paradis Perdu (ca.1890).jpg",
        "provenance": "Independently checked official museum accession and Commons exact-file Public Domain candidate; verify live per-file metadata before admission",
    },
    "yale_monet_boulevard": {
        "lane": "yale", "museum_name": "Yale University Art Gallery, New Haven",
        "native_id": "1983.7.11", "title": "Boulevard Héloïse, Argenteuil",
        "artist": "Claude Monet", "artist_died": 1926, "date": "1872",
        "official": "https://artgallery.yale.edu/collections/objects/25965",
        "file": "File:Claude Monet - Boulevard Héloise, Argenteuil - 1983.7.11 - Yale University Art Gallery.jpg",
        "provenance": "Independently checked official museum accession and Commons exact-file Public Domain candidate; verify live per-file metadata before admission",
    },
    "yale_monet_port_domois": {
        "lane": "yale", "museum_name": "Yale University Art Gallery, New Haven",
        "native_id": "1983.7.10", "title": "Port-Domois, Belle-Isle",
        "artist": "Claude Monet", "artist_died": 1926, "date": "1887",
        "official": "https://artgallery.yale.edu/collections/objects/25955",
        "file": "File:Claude Monet - Port-Domois, Belle-Isle - 1983.7.10 - Yale University Art Gallery.jpg",
        "provenance": "Independently checked official museum accession and Commons exact-file Public Domain candidate; verify live per-file metadata before admission",
    },
    "yale_monet_giverny_garden": {
        "lane": "yale", "museum_name": "Yale University Art Gallery, New Haven",
        "native_id": "1983.7.12", "title": "The Artist’s Garden in Giverny",
        "artist": "Claude Monet", "artist_died": 1926, "date": "1900",
        "official": "https://artgallery.yale.edu/collections/objects/25976",
        "file": "File:Claude Monet - The Artist’s Garden in Giverny - 1983.7.12 - Yale University Art Gallery.jpg",
        "provenance": "Independently checked official museum accession and Commons exact-file Public Domain candidate; verify live per-file metadata before admission",
    },
    "yale_cezanne_picnic": {
        "lane": "yale", "museum_name": "Yale University Art Gallery, New Haven",
        "native_id": "1983.7.6", "title": "Picnic on a Riverbank",
        "artist": "Paul Cézanne", "artist_died": 1906, "date": "1873–1874",
        "official": "https://artgallery.yale.edu/collections/objects/25543",
        "file": "File:Paul Cézanne - Picnic on a Riverbank - 1983.7.6 - Yale University Art Gallery.jpg",
        "provenance": "Independently checked official museum accession and Commons exact-file Public Domain candidate; verify live per-file metadata before admission",
    },
    "yale_cezanne_still_life": {
        "lane": "yale", "museum_name": "Yale University Art Gallery, New Haven",
        "native_id": "2006.140.2", "title": "Still Life with Bottle, Glass, and Lemon",
        "artist": "Paul Cézanne", "artist_died": 1906, "date": "1867–1869",
        "official": "https://artgallery.yale.edu/collections/objects/112770",
        "file": "File:Paul Cézanne - Still Life with Bottle, Glass, and Lemon - 2006.140.2 - Yale University Art Gallery.jpg",
        "provenance": "Independently checked official museum accession and Commons exact-file Public Domain candidate; verify live per-file metadata before admission",
    },
    "khm_hunters_in_snow": {
        "lane": "europe", "museum_name": "Kunsthistorisches Museum, Vienna",
        "native_id": "GG_1838", "title": "The Hunters in the Snow (Winter)",
        "artist": "Pieter Bruegel the Elder", "artist_died": 1569, "date": "1565",
        "official": "https://www.khm.at/en/artworks/jaeger-im-schnee-winter-1511910",
        "file": "File:Pieter Bruegel d. Ä., , Kunsthistorisches Museum Wien, Gemäldegalerie - Jäger im Schnee (Winter) - GG 1838 - Kunsthistorisches Museum.jpg",
        "provenance": "Independently checked official museum accession and Commons exact-file Public Domain candidate; verify live per-file metadata before admission",
    },
}
# Catalog research only: official sites restrict or condition commercial reuse,
# or item-level source, accession and photo licenses are not yet established.
RESEARCH = {
    "yale": [
        {"museum": "Yale University Art Gallery", "status": "HOLD_MORE_EXACT_ACCESSIONS_AND_PER_IMAGE_RIGHTS",
         "reason": "The 177 prior Yale works belong to Yale Center for British Art, a different institution"},
    ],
    "europe": [
        {"museum": "National Gallery of Ireland, Dublin",
         "official_rights": "https://www.nationalgallery.ie/explore-and-learn/creative-commons-download-artwork",
         "status": "HOLD_ITEM_SPECIFIC_CC_BY_4_IMAGE_AND_ATTRIBUTION",
         "reason": "Open CC BY 4.0 gallery; individual artwork and file not downloaded or verified"},
        {"museum": "Wien Museum", "status": "HOLD_OBJECT_ACCESSION_AND_IMAGE_CC0_PROOF",
         "reason": "Museum-wide open policy does not prove individual item or file"},
        {"museum": "Pinacoteca di Brera", "status": "HOLD_ITALIAN_HERITAGE_COMMERCIAL_REUSE_PERMISSION",
         "reason": "Art/public-domain status does not waive applicable reproduction rules"},
        {"museum": "The National Gallery, London", "status": "HOLD_MUSEUM_IMAGE_NONCOMMERCIAL_LICENSE",
         "reason": "Museum-produced image conditions do not allow unrestricted commercial derivatives"},
        {"museum": "Mauritshuis, The Hague", "status": "HOLD_MUSEUM_IMAGE_NONCOMMERCIAL_LICENSE",
         "reason": "Official download restrictions require a separately lawful image source"},
    ],
    "australia": [
        {"museum": "National Gallery of Australia, Canberra",
         "official_rights": "https://nga.gov.au/about-us/website-copyright/",
         "status": "HOLD_WEBSITE_COMMERCIAL_IMAGE_REPRODUCTION",
         "reason": "Website commercial reproduction restricted; no individual independently cleared image"},
        {"museum": "National Gallery of Victoria, Melbourne",
         "official_rights": "https://www.ngv.vic.gov.au/explore/collection/copyrightreproductions/",
         "status": "HOLD_MUSEUM_MEDIA_COMMERCIAL_PERMISSION",
         "reason": "PD object alone does not grant right to republish this museum's image"},
        {"museum": "Art Gallery of South Australia, Adelaide",
         "official_rights": "https://www.agsa.sa.gov.au/collection-publications/copyright-reproductions/",
         "status": "HOLD_MUSEUM_MEDIA_COMMERCIAL_PERMISSION",
         "reason": "Direct museum photo commercial use requires separate authorization"},
    ],
}
LANES = ("yale", "europe", "australia")
MAX_LOGICAL_IDS = 500
MAX_BITMAPS_PER_LANE = 100


def safe(url, host, prefix):
    try:
        p = urlsplit(url)
        return (isinstance(url, str) and p.scheme == "https" and
                p.hostname == host and not p.username and not p.password and
                p.port in (None, 443) and not p.fragment and
                p.path.startswith(prefix))
    except (ValueError, TypeError):
        return False


def fetch(url, *, host, prefix, byte_limit=6_000_000, request=urlopen):
    if not safe(url, host, prefix):
        raise ValueError("UNAPPROVED_SOURCE_OR_MEDIA_HOST")
    req = Request(url, headers={"User-Agent": UA, "Accept": "application/json,image/jpeg,image/png,*/*;q=.1"})
    with request(req, timeout=30) as res:
        if res.status != 200 or not safe(res.geturl(), host, prefix):
            raise ValueError("UNAPPROVED_SOURCE_REDIRECT_OR_STATUS")
        blob = res.read(byte_limit + 1)
    if not blob or len(blob) > byte_limit:
        raise ValueError("BOUNDED_MEDIA_BYTES_FAILED")
    return blob


def pages_for(records, get=fetch):
    titles = [item["file"] for item in records.values()]
    if not titles: return {}
    if len(titles) > MAX_BITMAPS_PER_LANE:
        raise ValueError("SOURCE_LANE_ABOVE_IMAGE_CAP")
    args = {"action": "query", "format": "json", "prop": "imageinfo",
            "titles": "|".join(titles), "iiprop": "url|extmetadata|size",
            "iiextmetadatafilter": "LicenseShortName|Copyrighted",
            "iiurlwidth": 480}
    raw = get(API + "?" + urlencode(args), host="commons.wikimedia.org",
              prefix="/w/api.php", byte_limit=1_500_000)
    response = json.loads(raw)
    if not isinstance(response, dict) or response.get("error"):
        raise ValueError("UNUSABLE_COMMONS_API_RESPONSE")
    obj = (response.get("query") or {}).get("pages") or {}
    if not isinstance(obj, dict):
        raise ValueError("UNUSABLE_COMMONS_PAGE_DATA")
    return {p.get("title"): p for p in obj.values()
            if isinstance(p, dict) and isinstance(p.get("title"), str)}


def meta(info, key):
    value = (info.get("extmetadata") or {}).get(key)
    if not isinstance(value, dict): return ""
    return re.sub(r"<[^>]*>", "", str(value.get("value", ""))).strip()


def webp_photo(binary):
    with Image.open(BytesIO(binary)) as original:
        original.load()
        width, height = original.size
        if width < 220 or height < 220 or width * height > 25_000_000:
            raise ValueError("SOURCE_BITMAP_NOT_SUITABLE")
        img = original.convert("RGB")
        for maximum in (480, 420, 360, 300):
            thumb = img.copy()
            thumb.thumbnail((maximum, maximum), Image.Resampling.LANCZOS)
            for q in (76, 65, 53, 42, 30):
                stream = BytesIO()
                thumb.save(stream, format="WEBP", quality=q, method=5)
                out = stream.getvalue()
                if 250 <= len(out) <= 32000 and out[:4] == b"RIFF" and out[8:12] == b"WEBP":
                    return out, {"width": thumb.width, "height": thumb.height}
    raise ValueError("SOURCE_WEBP_ABOVE_APP_SIZE_LIMIT")


def source_verified(key, candidate, page, get=fetch):
    if key not in SOURCES or candidate is not SOURCES[key]:
        raise ValueError("UNKNOWN_UNREVIEWED_OBJECT")
    if candidate["artist_died"] > 1926:
        raise ValueError("UNDERLYING_ARTWORK_NOT_PUBLIC_DOMAIN")
    if (not isinstance(page, dict) or page.get("title") != candidate["file"] or
        type(page.get("pageid")) is not int or page["pageid"] <= 0):
        raise ValueError("COMMONS_FILE_TITLE_OR_ID_NOT_EXACT")
    infos = page.get("imageinfo") or []
    if not isinstance(infos, list) or not infos or not isinstance(infos[0], dict):
        raise ValueError("MISSING_COMMONS_FILE_RIGHTS")
    info = infos[0]
    if (meta(info, "LicenseShortName").lower() != "public domain" or
        meta(info, "Copyrighted").casefold() not in ("false", "0")):
        raise ValueError("INDIVIDUAL_COMMONS_IMAGE_NOT_PD")
    original, preview, page_url = info.get("url"), info.get("thumburl") or info.get("url"), info.get("descriptionurl")
    if (not safe(original, "upload.wikimedia.org", "/wikipedia/commons/") or
        not isinstance(preview, str) or not any(safe(preview, host, "/wikipedia/commons/")
                                             for host in ("upload.wikimedia.org", "thumb.wikimedia.org")) or
        not safe(page_url, "commons.wikimedia.org", "/wiki/File:")):
        raise ValueError("COMMONS_SOURCE_AND_LICENSE_HOST_MISMATCH")
    # Only the pinned, source-reviewed accession/file pairs in SOURCES may
    # enter the app. A new search result cannot add a source key or switch
    # institution merely by claiming that its image is Public Domain.
    if candidate["lane"] == "yale":
        if (candidate["museum_name"] != "Yale University Art Gallery, New Haven" or
            not safe(candidate["official"], "artgallery.yale.edu", "/collections/objects/") or
            not candidate["official"].rsplit("/", 1)[-1].isdecimal()):
            raise ValueError("YALE_MUSEUM_IDENTITY_MISMATCH")
    elif candidate["lane"] == "europe":
        if (candidate["museum_name"] != "Kunsthistorisches Museum, Vienna" or
            not safe(candidate["official"], "www.khm.at", "/en/artworks/")):
            raise ValueError("KHM_OFFICIAL_ACCESSION_MISMATCH")
    else:
        raise ValueError("UNKNOWN_SOURCE_ADMISSION")
    original_bytes = get(preview, host=urlsplit(preview).hostname,
                         prefix="/wikipedia/commons/", byte_limit=6_000_000)
    webp, geometry = webp_photo(original_bytes)
    app_id = ROOT_ID + page["pageid"]
    record = {
        "id": app_id, "museum_source": "museum3",
        "museum_name": candidate["museum_name"],
        "museum_native_id": candidate["native_id"],
        "source_identity": "museum3:" + key + ":" + candidate["native_id"],
        "image_id": str(page["pageid"]), "title": candidate["title"],
        "artist_title": candidate["artist"], "date_display": candidate["date"],
        "artwork_type_title": "Painting", "is_public_domain": True,
        "pixel_manifest_additive": True, "rights_license": "Public Domain",
        "image_license_url": LICENCE, "rights_evidence_url": page_url,
        "remote_museum_url": candidate["official"],
        "remote_preview_url": preview, "remote_full_url": preview,
        "credit_line": candidate["museum_name"] + "; exact accession " + candidate["native_id"] + "; Wikimedia Commons Public Domain file",
        "bootstrap_asset": f"assets/museums/thumbs/museum3_{app_id}.webp",
        "rights_review_reference": AUDIT, "thumbnail": geometry,
    }
    proof = {
        "status": "SOURCE_IMAGE_VALIDATED",
        "key": key, "museum": candidate["museum_name"], "accession": candidate["native_id"],
        "official_object_url": candidate["official"], "source_basis": candidate["provenance"],
        "commons_title": candidate["file"], "commons_id": page["pageid"],
        "commons_page": page_url, "file_license": "Public Domain",
        "image_license_url": LICENCE, "image_sha256": hashlib.sha256(original_bytes).hexdigest(),
        "webp_sha256": hashlib.sha256(webp).hexdigest(), "webp_bytes": len(webp),
    }
    return record, webp, proof


def run_lane(lane: str, out: Path, get=fetch):
    if lane not in LANES: raise ValueError("UNKNOWN_MUSEUM_SOURCE_LANE")
    objects = {key: obj for key, obj in SOURCES.items() if obj["lane"] == lane}
    if len(objects) > MAX_BITMAPS_PER_LANE: raise ValueError("BITMAP_LANE_OVER_BUDGET")
    rows, proofs, holds = [], [], list(RESEARCH[lane])
    images = {}
    if objects:
        try:
            pages = pages_for(objects, get=get)
        except Exception as exc:
            pages = {}
            holds.append({"status": "HOLD_SOURCE_SERVICE_UNAVAILABLE",
                          "reason_code": type(exc).__name__})
        for key, obj in objects.items():
            try:
                row, image, proof = source_verified(key, obj, pages.get(obj["file"]), get=get)
                rows.append(row); proofs.append(proof)
                images[Path(row["bootstrap_asset"]).name] = image
            except Exception as exc:
                holds.append({"key": key, "status": "HOLD_INDIVIDUAL_MEDIA_OR_SOURCE",
                              "reason_code": type(exc).__name__})
    out.mkdir(parents=True, exist_ok=True)
    (out / "thumbs").mkdir(exist_ok=True)
    for name, blob in images.items():
        (out / "thumbs" / name).write_bytes(blob)
    rows.sort(key=lambda x: x["source_identity"])
    (out / "catalog.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2)+"\n")
    (out / "audit.json").write_text(json.dumps({
        "schema": "artdrift.fasttrack3.source_lane.v1", "lane": lane,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source_candidates": len(objects), "verified_images": len(rows),
        "app_integrated_by_lane": 0, "records": proofs, "held": holds,
    }, ensure_ascii=False, indent=2)+"\n")
    print("FASTTRACK3_LANE", lane, "IMAGE_VERIFIED", len(rows), "HELD", len(holds), flush=True)
    return len(rows)


def merge(root: Path, staged: Path):
    root, staged = Path(root), Path(staged)
    pack_path, proof_path = root / PACK, root / AUDIT
    prior_rows = json.loads(pack_path.read_text()) if pack_path.is_file() else []
    prior_audit = json.loads(proof_path.read_text()) if proof_path.is_file() else {"records": [], "held": []}
    old_proofs = {item["key"]: item for item in prior_audit.get("records", [])
                  if item.get("status") == "SOURCE_IMAGE_VALIDATED"}
    merged = {}
    allproofs = dict(old_proofs)
    for row in prior_rows:
        key = row["source_identity"].split(":")[1]
        proof = old_proofs.get(key)
        bits = (root / row["bootstrap_asset"]).read_bytes()
        if not proof or hashlib.sha256(bits).hexdigest() != proof["webp_sha256"]:
            raise ValueError("PREEXISTING_MUSEUM3_IMAGE_HASH_DRIFT")
        merged[key] = row
    incoming = {}
    holds = []
    accepted_images = {}
    for lane in LANES:
        folder = staged / lane
        rows = json.loads((folder / "catalog.json").read_text())
        audit = json.loads((folder / "audit.json").read_text())
        if audit.get("schema") != "artdrift.fasttrack3.source_lane.v1" or audit.get("lane") != lane:
            raise ValueError("MUSEUM3_UNTRUSTED_SOURCE_LANE")
        proofs = {item["key"]: item for item in audit["records"]
                  if item.get("status") == "SOURCE_IMAGE_VALIDATED"}
        if not isinstance(rows, list) or len(proofs) != len(rows):
            raise ValueError("MUSEUM3_SOURCE_EVIDENCE_CARDINALITY")
        holds.extend(audit["held"])
        for row in rows:
            native = row.get("museum_native_id")
            key = row.get("source_identity", "").split(":")[1]
            obj = SOURCES.get(key)
            proof = proofs.get(key)
            asset = row.get("bootstrap_asset")
            if (not obj or obj["lane"] != lane or
                native != obj["native_id"] or
                row.get("museum_name") != obj["museum_name"] or
                row.get("remote_museum_url") != obj["official"] or
                row.get("source_identity") != "museum3:" + key + ":" + native or
                row.get("museum_source") != "museum3" or
                row.get("artwork_type_title") != "Painting" or
                row.get("is_public_domain") is not True or
                row.get("pixel_manifest_additive") is not True or
                row.get("rights_license") != "Public Domain" or
                row.get("image_license_url") != LICENCE or
                row.get("rights_review_reference") != AUDIT or not proof or
                proof.get("accession") != native or
                proof.get("commons_id") != int(row.get("image_id") or -1) or
                row.get("id") != ROOT_ID + proof["commons_id"] or
                asset != f"assets/museums/thumbs/museum3_{row['id']}.webp" or
                not safe(row.get("rights_evidence_url"), "commons.wikimedia.org", "/wiki/File:")):
                raise ValueError("MUSEUM3_SOURCE_ID_OR_LICENSE_NOT_VERIFIED")
            blob = (folder / "thumbs" / Path(asset).name).read_bytes()
            if (not 250 <= len(blob) <= 32000 or blob[:4] != b"RIFF" or blob[8:12] != b"WEBP" or
                hashlib.sha256(blob).hexdigest() != proof["webp_sha256"]):
                raise ValueError("MUSEUM3_WEBP_SHA_OR_SIZE_NOT_VERIFIED")
            with Image.open(BytesIO(blob)) as img:
                img.load()
                if img.format != "WEBP" or img.size != (row["thumbnail"]["width"], row["thumbnail"]["height"]):
                    raise ValueError("MUSEUM3_BITMAP_METADATA_DISAGREES")
            if key in incoming or (key in merged and merged[key] != row):
                raise ValueError("MUSEUM3_DUPLICATE_OR_CONFLICT")
            incoming[key] = row
            if key not in merged:
                accepted_images[asset] = blob
            allproofs[key] = proof
    if len({x["id"] for x in [*merged.values(), *incoming.values()]}) != len(merged) + sum(k not in merged for k in incoming):
        raise ValueError("MUSEUM3_GLOBAL_COMPOSITE_ID_COLLISION")
    old_count = len(merged)
    merged.update(incoming)
    if len(merged) > 500: raise ValueError("MUSEUM3_LOGICAL_CAMPAIGN_EXCEEDS_BUDGET")
    # Replay of a fully validated source pack is a no-op, not another bot
    # commit with a new timestamp. Keep old proof digests and rights intact.
    current_proofs = sorted(allproofs.values(), key=lambda x:x["key"])
    if (not accepted_images and proof_path.is_file() and pack_path.is_file() and
        prior_audit.get("verified_images") == len(merged) and
        prior_audit.get("records") == current_proofs and
        prior_audit.get("held") == holds):
        print("FASTTRACK3_ALREADY_SOURCE_VERIFIED_NO_NEW_WRITES",
              len(merged), flush=True)
        return 0
    for path, data in accepted_images.items():
        dest = root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    pack_path.parent.mkdir(parents=True, exist_ok=True)
    pack_path.write_text(json.dumps(sorted(merged.values(), key=lambda x:x["id"]), ensure_ascii=False, indent=2)+"\n")
    proof_path.parent.mkdir(parents=True, exist_ok=True)
    proof_path.write_text(json.dumps({
        "schema": "artdrift.fasttrack3.integrated_image_rights.v1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "verified_images": len(merged), "newly_verified": len(merged) - old_count,
        "distinct_museums": len({r["museum_name"] for r in merged.values()}),
        "records": sorted(allproofs.values(), key=lambda x:x["key"]),
        "held": holds, "source_lanes": list(LANES),
        "logical_batch_size": MAX_LOGICAL_IDS, "physical_image_cap_per_lane": MAX_BITMAPS_PER_LANE,
        "ai_editorial_generation": "NOT_PERFORMED",
        "commercial_release_claim": "APP_SOURCE_QA_ONLY_NO_STORE_AUTHORIZATION",
    }, ensure_ascii=False, indent=2)+"\n")
    counts = root / COUNTS
    content = counts.read_text()
    for symbol in ("fastTrackMuseum3NetNewCount", "fastTrackMuseum3PinnedCount"):
        replacement = f"const int {symbol} = {len(merged)};"
        if re.search(rf"const int {symbol} = [0-9]+;", content):
            content, n = re.subn(rf"const int {symbol} = [0-9]+;", replacement, content)
            if n != 1: raise ValueError("MUSEUM3_COUNTER_NOT_UNIQUE")
        else:
            content += "\n"+replacement+"\n"
    counts.write_text(content)
    print("FASTTRACK3_APP_ACTUAL_IMAGES", len(merged),
          "NEW", len(merged)-old_count,
          "MUSEUMS", len({r["museum_name"] for r in merged.values()}), flush=True)
    return len(merged)-old_count


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--lane", choices=LANES)
    cli.add_argument("--stage", type=Path, default=Path("build/fasttrack3"))
    cli.add_argument("--root", type=Path, default=Path("."))
    cli.add_argument("--merge", action="store_true")
    args = cli.parse_args()
    if args.merge:
        merge(args.root, args.stage)
    elif args.lane:
        run_lane(args.lane, args.stage / args.lane)
    else:
        cli.error("--lane or --merge required")
