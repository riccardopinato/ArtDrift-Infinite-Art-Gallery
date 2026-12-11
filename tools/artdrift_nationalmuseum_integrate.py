#!/usr/bin/env python3
"""Commit only Nationalmuseum ID-matched, decoded, rights-gated paintings.

Requires independent source LIDO per-image PDM, exact source record ID on an
official museum-contributed Commons file, file-level Public Domain licensing,
real cached WebP bytes with matching source SHA, and no existing catalog IDs.
No speculative translation approval, reuse of already-pinned art, or direct
download of unlicensed full-resolution museum assets.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

SOURCE="assets/museums/catalog_fasttrack_nationalmuseum_20261130_001.json"
AUDIT="docs/evidence/ARTDRIFT_NATIONALMUSEUM_SOURCE_IMAGE_RIGHTS_20261130.json"
COUNTS="test/support/fasttrack_counts.dart"
PREFIX="assets/museums/thumbs/nationalmuseum_"
ALLOWED="https://upload.wikimedia.org/wikipedia/commons/"
MUSEUM="Nationalmuseum, Stockholm"
SHA="84ab04e38fb82b459134f6755fa48710c00d43df"
EXISTING=[
 "assets/gallery/catalog.json",
 "assets/museums/catalog.json",
 "assets/museums/catalog_global.json",
 "assets/museums/catalog_fasttrack_cleveland_20261129_001.json",
 "assets/museums/catalog_fasttrack_cleveland_20261129_002.json",
 "assets/museums/catalog_fasttrack_cleveland_20261129_003.json",
 "assets/museums/catalog_fasttrack_walters_20261130_001.json",
 "assets/museums/catalog_fasttrack_yale_20261130_001.json",
 "assets/museums/catalog_fasttrack_smithsonian_paintings_20261130_001.json",
]


def checked_url(url):
    try:
        p=urlsplit(url)
        return (p.scheme=="https" and p.hostname in {"upload.wikimedia.org","thumb.wikimedia.org"}
                and p.username is None and p.password is None and
                p.port in (None,443) and p.path.startswith("/wikipedia/commons/"))
    except (TypeError,ValueError):
        return False


def source_file_url(url):
    try:
        p=urlsplit(url)
        return (p.scheme=="https" and p.hostname=="commons.wikimedia.org"
                and p.username is None and p.password is None and
                p.port in (None,443) and p.path.startswith("/wiki/File:"))
    except (TypeError,ValueError):
        return False


def baseline_keys(root,files=None):
    seen=set()
    for item in (EXISTING if files is None else files):
        path=root/item
        rows=json.loads(path.read_text())
        if not isinstance(rows,list):
            raise ValueError("Non-array existing app source pack "+item)
        for row in rows:
            if isinstance(row,dict):
                source=row.get("museum_source","aic")
                ident=row.get("id")
                if isinstance(ident,int):
                    seen.add((source,ident))
    return seen


def counts(content,added):
    marker="fastTrackNationalmuseumNetNewCount"
    pinned="fastTrackNationalmuseumNewPinnedCount"
    for name in (marker,pinned):
        content,n=re.subn(
            rf"const int {re.escape(name)} = [0-9]+;",
            f"const int {name} = {added};",content)
        if n!=1:
            raise ValueError("Expected distinct count fixture "+name)
    return content


def import_verified(root,staged,*,output_source=SOURCE,output_audit=AUDIT,existing_files=None,count_updater=counts,new_museums=1):
    audit=json.loads((staged/"nationalmuseum_source_image_audit.json").read_text())
    rows=json.loads((staged/"nationalmuseum_verified_paintings.json").read_text())
    if not isinstance(audit,dict) or not isinstance(rows,list):
        raise ValueError("Untrusted nationalmuseum source schema")
    if (audit.get("schema")!="artdrift.nationalmuseum.lido_commons_verified.v1" or
            audit.get("source_commit")!=SHA or
            audit.get("verified_webp_paintings")!=len(rows) or
            len(rows)>100 or not audit.get("source_archive_sha256")):
        raise ValueError("Missing or mismatch in official source audit")
    approved={
        r["source_id"]:r for r in audit.get("records",[])
        if isinstance(r,dict) and r.get("status")=="SOURCE_IMAGE_VALIDATED"
    }
    if len(approved)!=len(rows):
        raise ValueError("Unmatched media SHA256 record")
    base=baseline_keys(root,existing_files)
    distinct=set()
    accepted=[]
    binary={}
    for row in rows:
        native=row.get("museum_native_id")
        if not isinstance(native,str) or not native.isdecimal():
            raise ValueError("Untrusted museum source ID")
        id=10_000_000_000+int(native)
        key=("nationalmuseum",id)
        if id!=row.get("id") or key in distinct or key in base:
            raise ValueError("New source ID collides with existing catalog")
        distinct.add(key)
        expected="nationalmuseum:"+native
        right=approved.get(expected)
        if not right or not (
            right.get("official_lido_creation_latest_year",9999)<=1900 and
            1000<=right.get("official_lido_creation_latest_year",0) and
            re.fullmatch(r"[a-f0-9]{64}",right.get("official_lido_sha256","")) and
            right.get("image_file_license","").lower() in
              {"public domain","cc0","cc0 1.0"} and
            source_file_url(right.get("image_license_evidence","")) and
            right.get("image_license_evidence")==row.get("rights_evidence_url") and
            row.get("remote_museum_url")==row.get("rights_evidence_url") and
            right.get("commons_pageid",0)>0 and
            row.get("source_identity")==expected and
            row.get("museum_name")==MUSEUM and
            row.get("museum_source")=="nationalmuseum" and
            row.get("pixel_manifest_additive") is True and
            row.get("artwork_type_title")=="Painting" and
            row.get("is_public_domain") is True and
            row.get("rights_license")=="Public Domain" and
            checked_url(row.get("remote_preview_url")) and
            checked_url(row.get("remote_full_url")) and
            row.get("bootstrap_asset")==PREFIX+str(id)+".webp"
        ):
            raise ValueError("Museum source/image/artist copyright contract not fulfilled")
        path=staged/"thumbs"/f"nationalmuseum_{id}.webp"
        raw=path.read_bytes()
        if (len(raw)<250 or len(raw)>32000 or raw[:4]!=b"RIFF"
                or raw[8:12]!=b"WEBP"
                or hashlib.sha256(raw).hexdigest()!=right.get("webp_sha256")):
            raise ValueError("Image SHA256 differs from source-reviewed real WebP")
        binary[id]=raw
        accepted.append(row)
    accepted.sort(key=lambda x:x["id"])
    if not accepted:
        print("NATIONALMUSEUM_NO_VERIFIED_IMAGES_HOLD",flush=True)
        return {"integrated":0,"museum_count":0}
    dest=root/output_source
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(accepted,ensure_ascii=False,indent=2)+"\n")
    for record in accepted:
        d=root/record["bootstrap_asset"]
        d.parent.mkdir(parents=True,exist_ok=True)
        d.write_bytes(binary[record["id"]])
    cf=root/COUNTS
    cf.write_text(count_updater(cf.read_text(),len(accepted)))
    report={
        "schema":"artdrift.nationalmuseum.integrated_images.v1",
        "source_repo_sha":SHA,"source_image_audit":audit,
        "new_source_artwork_records":len(accepted),
        "new_museum_count":new_museums,
        "verified_source_keys":[r["source_identity"] for r in accepted],
        "image_sha256_by_id":{
            str(r["id"]):hashlib.sha256(binary[r["id"]]).hexdigest()
            for r in accepted
        },"rights":"Nationalmuseum official CC0 metadata and per-image PDM; "+
                   "independent Commons Public Domain file evidence"
    }
    doc=root/output_audit
    doc.parent.mkdir(parents=True,exist_ok=True)
    doc.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    print("NATIONALMUSEUM_APP_SOURCE_AND_IMAGE_VERIFIED",len(accepted),
          "NEW_INSTITUTIONS",new_museums,flush=True)
    return {"integrated":len(accepted),"museum_count":new_museums}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=Path("."))
    parser.add_argument("--staged",required=True,type=Path)
    opt=parser.parse_args()
    import_verified(opt.root,opt.staged)

if __name__=="__main__":
    main()
