#!/usr/bin/env python3
"""Admit only source-validated Finnish Gallery real image bytes into the app.

All objects must match one archived Finnish museum accession, 1 live Commons
file CC0/PD license, a pre-1956 deceased artist, a SHA256-verified decoded
WebP and the correct Ateneum/Sinebrychoff gallery source name. Otherwise HOLD.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from PIL import Image

from artdrift_fng_archived_crosswalk import canon
from artdrift_fng_source_images import ROOT_ID, MUSEUM_NAMES, DECEASED

PACK=Path("assets/museums/catalog_fasttrack_fng_20261130_001.json")
AUDIT=Path("docs/evidence/ARTDRIFT_FNG_SOURCE_IMAGE_RIGHTS_20261130.json")
COUNTS=Path("test/support/fasttrack_counts.dart")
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
    "assets/museums/catalog_fasttrack_nationalmuseum_20261130_001.json",
]

def secure(url,hosts,prefix):
    try:
        p=urlsplit(url)
        return (p.scheme=="https" and p.hostname in hosts and
                p.username is None and p.password is None and
                p.port in (None,443) and p.path.startswith(prefix))
    except (ValueError,TypeError):
        return False

def previous_ids(root):
    ids=set()
    for path in EXISTING:
        rows=json.loads((root/path).read_text())
        if not isinstance(rows,list):raise ValueError("Malformed source catalog "+path)
        for obj in rows:
            if isinstance(obj,dict) and isinstance(obj.get("id"),int):
                ids.add((obj.get("museum_source","aic"),obj["id"]))
    return ids

def pin_counts(source,count):
    for name in ("fastTrackFngNetNewCount","fastTrackFngNewPinnedCount"):
        source,n=re.subn(rf"const int {name} = \d+;",
                         f"const int {name} = {count};",source)
        if n!=1:raise ValueError("Missing or repeated source-backed count: "+name)
    return source

def import_fng(root:Path,staged:Path):
    report=json.loads((staged/"fng_real_image_rights.json").read_text())
    rows=json.loads((staged/"fng_verified_paintings.json").read_text())
    if (report.get("schema")!="artdrift.fng.official_archive_commons_images.v1"
            or report.get("source_archive_commit")!="8648d3ea559f559366cdefa041f933462ff5103c"
            or report.get("unique_official_accessions_crosschecked")!=17
            or report.get("source_file_candidate_count")!=18
            or not isinstance(rows,list) or len(rows)>17
            or len(rows)!=report.get("image_verified_paintings")
            or report.get("app_publication")!="HOLD_EXACT_IMAGE_QA_AND_IDENTITY_INTEGRATION"):
        raise ValueError("Untrusted FNG source acquisition audit")
    approved={
        r["source_id"]:r for r in report.get("records",[])
        if isinstance(r,dict) and r.get("status")=="SOURCE_IMAGE_VALIDATED"
    }
    if len(approved)!=len(rows):raise ValueError("Nonbijective image review")
    old=previous_ids(root)
    unique=set()
    images={}
    out=[]
    for row in rows:
        native=row.get("museum_native_id")
        if not isinstance(native,str) or not re.fullmatch(r"[a-zA-Z0-9 :/.\-]{3,48}",native):
            raise ValueError("Untrusted museum accession")
        key="fng:"+canon(native)
        proof=approved.get(key)
        if proof is None or row.get("source_identity")!=key:
            raise ValueError("Archived inventory and source row disagree")
        pageid=proof.get("commons_pageid")
        id=row.get("id")
        if not isinstance(pageid,int) or id!=ROOT_ID+pageid or (
                "fng",id) in old or id in unique:
            raise ValueError("Repeated or invalid source bitmap ID")
        unique.add(id)
        if (row.get("museum_name") not in MUSEUM_NAMES.values()
                or row.get("artwork_type_title")!="Painting"
                or row.get("is_public_domain") is not True
                or row.get("pixel_manifest_additive") is not True
                or not isinstance(row.get("title"),str) or not row["title"].strip()
                or row.get("rights_license") not in {"Public Domain","CC0"}):
            raise ValueError("Wrong museum, object, copyright or title")
        artist=row.get("artist_title")
        if (artist not in DECEASED or
                proof.get("author_death_year")!=DECEASED[artist] or
                DECEASED[artist]>1955):
            raise ValueError("Artist copyright not conservatively reviewed")
        rights=row.get("rights_evidence_url")
        if not (secure(rights,{"commons.wikimedia.org"},"/wiki/File:")
                and rights==proof.get("commons_file_page")
                and row.get("remote_museum_url")==rights):
            raise ValueError("Commons image rights evidence mismatch")
        if (not secure(row.get("remote_preview_url"),
                       {"upload.wikimedia.org","thumb.wikimedia.org"},
                       "/wikipedia/commons/")
                or row.get("remote_full_url")!=row["remote_preview_url"]):
            raise ValueError("Unapproved actual image host")
        expected_license=(
            "CC0" if proof.get("commons_license","").lower().startswith("cc0")
            else "Public Domain")
        if row["rights_license"]!=expected_license:raise ValueError("Image license mismatch")
        if row.get("image_license_url")!=(
            "https://creativecommons.org/publicdomain/zero/1.0/"
            if expected_license=="CC0"
            else "https://creativecommons.org/publicdomain/mark/1.0/"):
            raise ValueError("Incorrect file license canonical URL")
        expected_path=f"assets/museums/thumbs/fng_{id}.webp"
        if row.get("bootstrap_asset")!=expected_path or (
                (root/expected_path).exists()):
            raise ValueError("Unexpected original image overwrite")
        raw=(staged/"thumbs"/f"fng_{id}.webp").read_bytes()
        if (len(raw)<200 or len(raw)>32000 or raw[:4]!=b"RIFF"
                or raw[8:12]!=b"WEBP"
                or hashlib.sha256(raw).hexdigest()!=proof.get("webp_sha256")):
            raise ValueError("Corrupt or unjustified real bitmap")
        with Image.open(BytesIO(raw)) as im:
            im.load()
            if im.format!="WEBP" or im.width<80 or im.height<80:
                raise ValueError("Image cannot be decoded")
        row["image_id"]=str(pageid)
        row["rights_review_reference"]=str(AUDIT)
        images[id]=raw
        out.append(row)
    if not out:
        return {"app_new_works":0,"new_museums":0,"status":"HOLD_NO_DOWNLOADABLE_ART"}
    out.sort(key=lambda x:x["id"])
    doc=root/PACK
    doc.parent.mkdir(parents=True,exist_ok=True)
    doc.write_text(json.dumps(out,indent=2,ensure_ascii=False)+"\n")
    for row in out:
        image=root/row["bootstrap_asset"]
        image.parent.mkdir(parents=True,exist_ok=True)
        image.write_bytes(images[row["id"]])
    fixture=root/COUNTS
    fixture.write_text(pin_counts(fixture.read_text(),len(out)))
    reviewed={
        "schema":"artdrift.fng.verified_app_images.v1",
        "source_archive_commit":report["source_archive_commit"],
        "source_image_audit":report,
        "app_new_works":len(out),
        "new_museums":len({x["museum_name"] for x in out}),
        "image_sha256_by_id":{
            str(row["id"]):hashlib.sha256(images[row["id"]]).hexdigest()
            for row in out},
        "verified_source_keys":[x["source_identity"] for x in out],
        "museum_counts":dict(Counter(x["museum_name"] for x in out)),
        "original_works_untouched":True,
    }
    target=root/AUDIT
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(reviewed,indent=2,ensure_ascii=False)+"\n")
    print("FNG_IMPORTED_GENUINE_PAINTINGS",len(out),
          "NEW_MUSEUMS",reviewed["new_museums"],flush=True)
    return reviewed

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=Path("."))
    parser.add_argument("--staged",required=True,type=Path)
    opt=parser.parse_args()
    import_fng(opt.root,opt.staged)

if __name__=="__main__":
    main()
