#!/usr/bin/env python3
"""Third Nationalmuseum CC0/PDM source image wave, excluding BOTH prior packs.

Only official pinned LIDO painting objects, Commons individually PD image files,
real decoded WebPs, and independently recorded SHA256 can become app artworks.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
from artdrift_nationalmuseum_acquire import build
from artdrift_nationalmuseum_integrate import import_verified, EXISTING

PACKS=(
 "assets/museums/catalog_fasttrack_nationalmuseum_20261130_001.json",
 "assets/museums/catalog_fasttrack_nationalmuseum_20261130_002.json")
PACK3="assets/museums/catalog_fasttrack_nationalmuseum_20261130_003.json"
AUDIT3="docs/evidence/ARTDRIFT_NATIONALMUSEUM_WAVE3_SOURCE_IMAGE_RIGHTS_20261130.json"

def existing_ids(root):
    ids=set()
    for path in PACKS:
        rows=json.loads((root/path).read_text())
        if not isinstance(rows,list) or not rows:
            raise ValueError("Missing or empty prior Nationalmuseum catalog")
        for row in rows:
            key=row.get("museum_native_id")
            if row.get("museum_source")!="nationalmuseum" or not isinstance(key,str) or not key.isdecimal() or key in ids:
                raise ValueError("Nonunique or invalid already-published museum ID")
            ids.add(key)
    return ids

def update_counts(content,n):
    for name in ("fastTrackNationalmuseumWave3NetNewCount",
                 "fastTrackNationalmuseumWave3PinnedCount"):
        content,k=re.subn(rf"const int {re.escape(name)} = [0-9]+;",f"const int {name} = {n};",content)
        if k!=1: raise ValueError("Missing third-wave count")
    return content

def execute(root,out):
    old=existing_ids(root)
    if (root/PACK3).is_file() and (root/AUDIT3).is_file():
        prior=json.loads((root/PACK3).read_text())
        audit=json.loads((root/AUDIT3).read_text())
        hashes=audit.get("image_sha256_by_id") or {}
        if prior and len(prior)==len(hashes):
            for row in prior:
                bitmap=root/row["bootstrap_asset"]
                if not bitmap.is_file() or hashlib.sha256(bitmap.read_bytes()).hexdigest()!=hashes[str(row["id"])]:
                    raise ValueError("Prior wave3 image SHA256 mismatch")
            print("NATIONALMUSEUM_WAVE3_ALREADY_SOURCE_VERIFIED",len(prior),flush=True)
            return
    report=build(out,target=100,max_pages=40,workers=6,excluded_ids=old)
    if report["verified_webp_paintings"]==0:
        print("NATIONALMUSEUM_WAVE3_NO_NEW_VERIFIED_SOURCE_IMAGES",flush=True)
        return
    added=import_verified(root,out,output_source=PACK3,output_audit=AUDIT3,
       existing_files=EXISTING+list(PACKS),count_updater=update_counts,new_museums=0)
    rows=json.loads((root/PACK3).read_text())
    assert len(rows)==added["integrated"] and not old.intersection(
      {x["museum_native_id"] for x in rows})
    print("NATIONALMUSEUM_WAVE3_NEW_PD_IMAGE_BACKED_PAINTINGS",len(rows),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path("."))
    p.add_argument("--out",type=Path,default=Path("build/nationalmuseum/wave3"))
    x=p.parse_args()
    execute(x.root,x.out)
