#!/usr/bin/env python3
"""Commit-ready recovery of genuine Nationalmuseum 99 WebPs from recent GH CI.

This is NOT arbitrary artifact import: a prior GitHub Action run already fetched
official pinned LIDO and revalidated every current Commons per-file PD licence,
decoded source pixels and saved an SHA-256 audited 99-image artifact. The
artifact is untrusted until every source identity, 228 old IDs, exact licence,
per-file SHA, decoded bitmap and image dimensions independently reconcile.

Images are not regenerated. Their exact original bytes are preserved.
"""
from __future__ import annotations

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path

from PIL import Image

from artdrift_nationalmuseum_wave4 import (
    PACK4, AUDIT4, PDM, previously_published, update_counts, verify_existing
)
from artdrift_nationalmuseum_integrate import COUNTS, SHA

PACK_BASENAME = Path(PACK4).name
AUDIT_BASENAME = Path(AUDIT4).name


def singleton(root, name):
    hits = list(Path(root).rglob(name))
    if len(hits) != 1 or not hits[0].is_file():
        raise ValueError(f"Expected one staged source artifact: {name}, found {len(hits)}")
    return hits[0]


def validate(stage, *, excluded, target):
    pack = singleton(stage, PACK_BASENAME)
    proof = singleton(stage, AUDIT_BASENAME)
    rows = json.loads(pack.read_text(encoding="utf-8"))
    audit = json.loads(proof.read_text(encoding="utf-8"))
    internal = audit.get("source_image_audit")
    if (audit.get("schema") != "artdrift.nationalmuseum.integrated_images.v1" or
        audit.get("source_repo_sha") != SHA or
        not isinstance(internal, dict) or
        internal.get("schema") != "artdrift.nationalmuseum.lido_commons_verified.v1" or
        internal.get("source_commit") != SHA or
        not isinstance(internal.get("source_archive_sha256"), str) or
        len(internal["source_archive_sha256"]) != 64 or
        not isinstance(rows, list) or not 1 <= len(rows) <= 100 or
        audit.get("new_source_artwork_records") != len(rows) or
        internal.get("verified_webp_paintings") != len(rows)):
        raise ValueError("Artifact missing original exact museum LIDO rights proof")
    hashes = audit.get("image_sha256_by_id")
    keys = audit.get("verified_source_keys")
    original_proofs = {x["source_id"]: x for x in internal.get("records", [])
                       if isinstance(x,dict) and x.get("status")=="SOURCE_IMAGE_VALIDATED"}
    if (not isinstance(hashes,dict) or len(hashes)!=len(rows) or
        not isinstance(keys,list) or len(keys)!=len(rows) or len(set(keys))!=len(keys) or
        len(original_proofs)!=len(rows)):
        raise ValueError("Incomplete primary LIDO and media-license source proofs")
    images, source_ids = {}, set()
    for row in rows:
        native = row.get("museum_native_id")
        if (not isinstance(native,str) or not native.isdecimal() or
            native in excluded or native in source_ids or
            row.get("id") != 10_000_000_000+int(native) or
            row.get("source_identity") != "nationalmuseum:"+native or
            row.get("museum_source") != "nationalmuseum" or
            row.get("museum_name") != "Nationalmuseum, Stockholm" or
            row.get("rights_license") != "Public Domain" or
            row.get("image_license_url") != PDM or
            row.get("is_public_domain") is not True or
            row.get("artwork_type_title") != "Painting" or
            row.get("pixel_manifest_additive") is not True or
            row.get("rights_evidence_url") != row.get("remote_museum_url") or
            not str(row.get("rights_evidence_url","")).startswith("https://commons.wikimedia.org/wiki/File:")):
            raise ValueError("Artifact source duplicate, identity, or license mismatch")
        source_ids.add(native)
        key = row["source_identity"]
        item = original_proofs.get(key)
        asset = f"assets/museums/thumbs/nationalmuseum_{row['id']}.webp"
        if (not item or key not in keys or
            item.get("official_lido_creation_latest_year",9999) > 1900 or
            item.get("image_file_license","").lower() not in ("public domain","cc0","cc0 1.0") or
            item.get("image_license_evidence") != row.get("rights_evidence_url") or
            item.get("source_id") != key or
            row.get("bootstrap_asset") != asset or
            not item.get("official_lido_sha256")):
            raise ValueError("Missing original source-specific PD image proof")
        picture = singleton(stage, f"nationalmuseum_{row['id']}.webp")
        binary = picture.read_bytes()
        if (not 250 <= len(binary) <= 32000 or binary[:4]!=b"RIFF" or binary[8:12]!=b"WEBP" or
            hashlib.sha256(binary).hexdigest()!=hashes.get(str(row["id"]))):
            raise ValueError("Recoverable WebP SHA256 mismatch with original verified source")
        with Image.open(BytesIO(binary)) as image:
            image.load()
            if image.format != "WEBP" or image.size != (
                row["thumbnail"]["width"],row["thumbnail"]["height"]
            ):
                raise ValueError("Recoverable source and actual WebP pixels disagree")
        images[asset] = binary
    if len(source_ids)!=len(rows) or set(keys)!=set(original_proofs):
        raise ValueError("Unmatched original object identities")
    print("FASTTRACK3_RECOVERABLE_SOURCE_CHECKPOINT_PASSED",
          len(rows), "EXCLUDED_ALREADY_IMPORTED",len(excluded),flush=True)
    return rows, audit, images


def recover(root,stage):
    root,stage=Path(root),Path(stage)
    excluded=previously_published(root)
    if verify_existing(root,excluded):
        return 0
    rows,audit,images = validate(stage,excluded=excluded,target=root)
    # Every external-file and source-ID check above passes before any write.
    for dest,data in images.items():
        path=root/dest
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
    path=root/PACK4
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    proof=root/AUDIT4
    proof.parent.mkdir(parents=True,exist_ok=True)
    proof.write_text(json.dumps(audit,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    counter=root/COUNTS
    counter.write_text(update_counts(counter.read_text(encoding="utf-8"),len(rows)),
                       encoding="utf-8")
    verify_existing(root,excluded)
    print("FASTTRACK3_ORIGINAL_GITHUB_CI_VERIFIED_WEBPS_PRESERVED",len(rows),flush=True)
    return len(rows)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root",type=Path,default=Path("."))
    cli.add_argument("--stage",type=Path,required=True)
    args=cli.parse_args()
    recover(args.root,args.stage)
