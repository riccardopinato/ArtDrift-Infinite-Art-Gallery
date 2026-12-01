#!/usr/bin/env python3
"""Fast Track 3.0 source checkpoint recovery: original 99 image IDs, not rescan.

The earlier Nationalmuseum fourth-wave GitHub job validated 99 actual paintings,
but an unrelated Flutter test prevented its image commit. Its downloadable
source audit is treated as an UNTRUSTED list of previously observed identities:
this script re-reads the exact pinned museum LIDO, refetches current Commons
per-file PD metadata, downloads/decodes the genuine bitmap again, and hashes
every new WebP. No old proof is blindly treated as a current license.
A fallback source scan remains available if the checkpoint artifact is missing.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urlencode

from artdrift_nationalmuseum_acquire import (
    ARCHIVE, API, ROOT as MUSEUM_ARCHIVE_ROOT, SHA as SOURCE_SHA,
    FILE_ID, acquire_one, commons_candidate, commons_query, source_records,
    museum_source_bytes,
)
from artdrift_nationalmuseum_integrate import EXISTING, import_verified
from artdrift_nationalmuseum_wave4 import (
    PACKS, PACK4, AUDIT4, previously_published, update_counts,
    verify_existing,
)

SOURCE_SCHEMA = "artdrift.nationalmuseum.lido_commons_verified.v1"
RIGHTS_SCHEMA = "artdrift.nationalmuseum.integrated_images.v1"
MAX_CHECKPOINT_RECORDS = 100


def vetted_checkpoint(checkpoint, excluded):
    if (not isinstance(checkpoint, dict) or
        checkpoint.get("schema") != RIGHTS_SCHEMA or
        checkpoint.get("source_repo_sha") != SOURCE_SHA):
        raise ValueError("Untrusted source rights checkpoint")
    audit = checkpoint.get("source_image_audit")
    if (not isinstance(audit, dict) or audit.get("schema") != SOURCE_SCHEMA or
        audit.get("source_commit") != SOURCE_SHA or
        audit.get("verified_webp_paintings") != checkpoint.get("new_source_artwork_records")):
        raise ValueError("Checkpoint is not a verified LIDO rights image pack")
    verified = [x for x in audit.get("records", [])
                if isinstance(x, dict) and x.get("status") == "SOURCE_IMAGE_VALIDATED"]
    expected = checkpoint.get("verified_source_keys") or []
    hashes = checkpoint.get("image_sha256_by_id") or {}
    if (not 1 <= len(verified) <= MAX_CHECKPOINT_RECORDS or
        len(expected) != len(verified) or
        len(hashes) != len(verified)):
        raise ValueError("Incomplete checkpoint image identity and SHA evidence")
    by_id, titles = {}, set()
    for entry in verified:
        source_id = entry.get("source_id", "")
        if not isinstance(source_id,str) or not re.fullmatch(r"nationalmuseum:[1-9][0-9]{1,8}", source_id):
            raise ValueError("Untrusted checkpoint source ID")
        native = source_id.split(":",1)[1]
        app_id = str(10_000_000_000 + int(native))
        title = entry.get("commons_file")
        if (native in excluded or native in by_id or
            not isinstance(title, str) or not (FILE_ID.search(title) and FILE_ID.search(title).group(1) == native) or
            title in titles or source_id not in expected or
            entry.get("official_lido_creation_latest_year",9999) > 1900 or
            not re.fullmatch(r"[a-f0-9]{64}", str(hashes.get(app_id, ""))) or
            entry.get("image_file_license","").casefold() not in
                {"public domain","cc0","cc0 1.0"}):
            raise ValueError("Duplicate or insufficient original official LIDO/media proof")
        by_id[native] = entry
        titles.add(title)
    if len(set(expected)) != len(verified):
        raise ValueError("Repeated source keys")
    return by_id


def source_pages_by_title(titles, query=commons_query):
    titles = sorted(titles)
    if not 1 <= len(titles) <= MAX_CHECKPOINT_RECORDS:
        raise ValueError("Out-of-range checkpoint Commons file count")
    result = {}
    for start in range(0, len(titles), 40):
        names = titles[start:start+40]
        params = {
            "action":"query","format":"json","prop":"imageinfo",
            "titles":"|".join(names),
            "iiprop":"url|extmetadata|size",
            "iiurlwidth":"480",
            "iiextmetadatafilter":"LicenseShortName|Copyrighted",
        }
        doc = query(API+"?"+urlencode(params))
        pages = (doc.get("query") or {}).get("pages") or {}
        if not isinstance(pages, dict):
            raise ValueError("Bad Commons current rights metadata")
        for page in pages.values():
            if isinstance(page,dict) and page.get("title") in names:
                result[page["title"]] = page
    return result


def resume(root, staged, checkpoint_path, *, api=commons_query,
           archived_source=museum_source_bytes, downloader=acquire_one):
    root, staged = Path(root), Path(staged)
    exclude = previously_published(root)
    if verify_existing(root, exclude):
        return 0
    checkpoint = json.loads(Path(checkpoint_path).read_text(encoding="utf-8"))
    originals = vetted_checkpoint(checkpoint, exclude)
    raw_archive = archived_source(MUSEUM_ARCHIVE_ROOT + "/" + ARCHIVE)
    museum_records = source_records(raw_archive)
    original_audit = checkpoint["source_image_audit"]
    if hashlib.sha256(raw_archive).hexdigest() != original_audit["source_archive_sha256"]:
        raise ValueError("Official archived LIDO SHA256 changed")
    for native, old in originals.items():
        src = museum_records.get(native)
        if (not src or src.get("source_lido_sha256") != old["official_lido_sha256"] or
            src.get("creation_latest_year") != old["official_lido_creation_latest_year"] or
            src.get("source_lido_path") != old["official_lido_member"]):
            raise ValueError("Current pinned primary LIDO data differs from historical proof")
    pages = source_pages_by_title([x["commons_file"] for x in originals.values()],
                                   query=api)
    candidates, holds = [], []
    for native, prior in sorted(originals.items()):
        page = pages.get(prior["commons_file"])
        candidate = commons_candidate(page, museum_records)
        if (candidate and candidate.get("museum_native_id") == native and
            candidate.get("commons_pageid") == prior.get("commons_pageid") and
            candidate.get("commons_file_page") == prior.get("image_license_evidence")):
            candidates.append(candidate)
        else:
            holds.append({"source_id":"nationalmuseum:"+native,
                          "status":"HOLD_CHANGED_COMMONS_FILE_RIGHTS_OR_ID"})
    rows, logs, images = [], [], {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(downloader,item):item for item in candidates}
        for fut in as_completed(futures):
            row,bits,proof = fut.result()
            logs.append(proof)
            if row:
                if row["id"] in images:
                    raise ValueError("Repeated downloaded verified source image")
                images[row["id"]] = bits
                rows.append(row)
            else:
                holds.append(proof)
            print("FASTTRACK3_RECOVERED_NATIONALMUSEUM_IMAGE",
                  proof["source_id"],proof["status"],flush=True)
    rows.sort(key=lambda x:x["id"])
    staged.mkdir(parents=True,exist_ok=True)
    (staged/"thumbs").mkdir(exist_ok=True)
    for row in rows:
        (staged/"thumbs"/f"nationalmuseum_{row['id']}.webp").write_bytes(images[row["id"]])
    (staged/"nationalmuseum_verified_paintings.json").write_text(
        json.dumps(rows,ensure_ascii=False,indent=2)+"\n")
    verified = len(rows)
    report = {
        **original_audit,
        "verified_webp_paintings": verified,
        "records": sorted(logs + holds, key=lambda x:x["source_id"]),
        "source_statuses": dict(Counter(x["status"] for x in logs + holds)),
        "built_utc": datetime.now(timezone.utc).isoformat(),
        "recovery_method": "SOURCE_CHECKPOINT_DIRECT_IMAGEFILE_RECHECK",
        "original_checkpoint_validated_id_count": len(originals),
        "recovered_actual_decoded_images": verified,
        "app_publication": "HOLD_UNTIL_EXACT_ASSET_INTEGRATION",
    }
    (staged/"nationalmuseum_source_image_audit.json").write_text(
        json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    print("FASTTRACK3_RECOVERY_RIGHTS_INDEPENDENTLY_RECHECKED",
          len(originals),"ACTUAL_IMAGES",verified,"HELD",len(holds),flush=True)
    if not verified:
        return 0
    result = import_verified(
        root, staged, output_source=PACK4, output_audit=AUDIT4,
        existing_files=EXISTING + list(PACKS),
        count_updater=update_counts, new_museums=0
    )
    verify_existing(root, exclude)
    return result["integrated"]


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path("."))
    p.add_argument("--out",type=Path,default=Path("build/nationalmuseum/wave4"))
    p.add_argument("--proof",required=True,type=Path)
    opt=p.parse_args()
    resume(opt.root,opt.out,opt.proof)
