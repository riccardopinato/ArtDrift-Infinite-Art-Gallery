#!/usr/bin/env python3
"""Second independent batch of up to 100 NEW Nationalmuseum Stockholm PD paintings.

Reuses the exact pinned official Nationalmuseum LIDO source, Commons per-file
Public Domain review, decoded binary WebP and SHA256 importer from wave 1.
Excludes EVERY published museum-native ID, preserves the first pack untouched.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from artdrift_nationalmuseum_acquire import build
from artdrift_nationalmuseum_integrate import import_verified, EXISTING

PACK1="assets/museums/catalog_fasttrack_nationalmuseum_20261130_001.json"
PACK2="assets/museums/catalog_fasttrack_nationalmuseum_20261130_002.json"
EVIDENCE2="docs/evidence/ARTDRIFT_NATIONALMUSEUM_WAVE2_SOURCE_IMAGE_RIGHTS_20261130.json"

def existing_source_ids(root):
    rows=json.loads((root/PACK1).read_text())
    if not isinstance(rows,list) or len(rows)<1:
        raise ValueError("First Nationalmuseum wave missing")
    ids=set()
    for row in rows:
        if row.get("museum_source")!="nationalmuseum":
            raise ValueError("Non Nationalmuseum existing source pack")
        key=row.get("museum_native_id")
        if not isinstance(key,str) or not key.isdecimal() or key in ids:
            raise ValueError("Invalid old native source ID")
        ids.add(key)
    return ids

def update_wave2_counts(text,amount):
    for name in ("fastTrackNationalmuseumWave2NetNewCount",
                 "fastTrackNationalmuseumWave2PinnedCount"):
        text,n=re.subn(rf"const int {re.escape(name)} = [0-9]+;",
                       f"const int {name} = {amount};",text)
        if n!=1:
            raise ValueError("Missing second wave dedicated count")
    return text

def execute(root,output):
    # Re-running a completed GitHub Actions job is idempotent and skips network.
    second=root/PACK2
    audit=root/EVIDENCE2
    if second.is_file() and audit.is_file():
        prior=json.loads(second.read_text())
        previous=json.loads(audit.read_text())
        hashes=previous.get("image_sha256_by_id") or {}
        if prior and len(prior)==len(hashes):
            for row in prior:
                bitmap=root/row["bootstrap_asset"]
                import hashlib
                if not bitmap.is_file() or hashlib.sha256(bitmap.read_bytes()).hexdigest()!=hashes[str(row["id"])]:
                    raise ValueError("Existing second wave binary SHA256 mismatch")
            print("NATIONALMUSEUM_WAVE2_ALREADY_INTEGRATED",len(prior),flush=True)
            return
    excluded=existing_source_ids(root)
    report=build(output,target=100,max_pages=25,workers=6,excluded_ids=excluded)
    if report["verified_webp_paintings"]==0:
        print("NATIONALMUSEUM_WAVE2_NO_NEW_SOURCE_IMAGES",flush=True)
        return
    result=import_verified(root,output,output_source=PACK2,output_audit=EVIDENCE2,
        existing_files=EXISTING+[PACK1],
        count_updater=update_wave2_counts,new_museums=0)
    count=result["integrated"]
    assert count>0 and count<=100
    rows=json.loads(second.read_text())
    assert len(rows)==count
    assert not {x["museum_native_id"] for x in rows}.intersection(excluded)
    print("NATIONALMUSEUM_WAVE2_NEW_REAL_PAINTINGS",count,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path("."))
    p.add_argument("--out",type=Path,default=Path("build/nationalmuseum/wave2"))
    args=p.parse_args()
    execute(args.root,args.out)
