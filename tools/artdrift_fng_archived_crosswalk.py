#!/usr/bin/env python3
"""Compare Finnish museum image accession claims against the archived official data export.

This is a non-publishing crosswalk. Old metadata, Wikimedia Commons CC0 file
tags and category membership do not prove current object identity, underlying
copyright, or image rights in all jurisdictions. Everything stays on HOLD.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import unicodedata

ARCHIVE_COMMIT="8648d3ea559f559366cdefa041f933462ff5103c"
MUSEUMS={"ateneum_helsinki","sinebrychoff_helsinki"}

def canon(value):
    return re.sub(r"[^A-Z0-9]","",unicodedata.normalize("NFKC",str(value)).upper())

def candidates(root):
    result={}
    for path in sorted(root.rglob("*.json")):
        row=json.loads(path.read_text())
        if row.get("schema")!="artdrift.fng_commons_source_only.v1":
            continue
        name=row.get("museum_key")
        if name not in MUSEUMS or name in result or row.get("app_visible_artworks_added")!=0:
            raise ValueError("Invalid museum source file/claim")
        items=row.get("candidates")
        if not isinstance(items,list) or len(items)>100:
            raise ValueError("Invalid bounded source candidate list")
        for item in items:
            if (not item.get("status","").startswith("HOLD_") or
                item.get("commercial_release_approved") is not False):
                raise ValueError("Cannot publish from a source-only file")
            acc=item.get("museum_accession_candidate")
            if not isinstance(acc,str) or not re.fullmatch(r"[a-zA-Z0-9 :/.\-]{3,48}",acc):
                raise ValueError("Missing or unexpected museum accession")
        result[name]=items
    if set(result)!=MUSEUMS:
        raise ValueError("Missing independent Ateneum or Sinebrychoff source file")
    return result

def crosswalk(raw,files):
    claims={}
    for museum,items in files.items():
        for item in items:
            key=canon(item["museum_accession_candidate"])
            if len(key)<4:
                continue
            claims.setdefault(key,[]).append({
                "museum_key":museum,
                "commons_file_id":item["source_file_id"],
                "source_accession":item["museum_accession_candidate"],
            })
    matches={k:[] for k in claims}
    nodes=0
    def scan(value,path,depth):
        nonlocal nodes
        nodes+=1
        if nodes>1500000 or depth>35:
            raise ValueError("Unexpectedly large/deep metadata tree")
        if isinstance(value,dict):
            for key,leaf in value.items():
                if isinstance(leaf,str) and 3<=len(leaf)<=120:
                    ck=canon(leaf)
                    if ck in matches and len(matches[ck])<6:
                        matches[ck].append({
                            "field":str(key)[:70],
                            "source_path":"/".join(path[-5:])[:180],
                            "record_fields":sorted(map(str,value.keys()))[:30],
                            "accession_value":leaf[:120],
                        })
                elif isinstance(leaf,(dict,list)):
                    scan(leaf,path+(str(key)[:32],),depth+1)
        elif isinstance(value,list):
            for i,leaf in enumerate(value):
                if isinstance(leaf,(dict,list)):
                    scan(leaf,path+(str(i),),depth+1)
    scan(raw,(),0)
    return {
        "schema":"artdrift.fng.archived_accession_crosswalk.v1",
        "generated_utc":datetime.now(timezone.utc).isoformat(),
        "archive_commit":ARCHIVE_COMMIT,
        "archive_metadata_nodes_scanned":nodes,
        "museum_source_lanes":len(files),
        "file_candidates":sum(len(v) for v in files.values()),
        "accession_keys_tested":len(matches),
        "accession_keys_matched":sum(bool(v) for v in matches.values()),
        "matches":[{"key":key,"claims":claims[key],
                    "archived_metadata_occurrences":seen,
                    "status":"HOLD_CURRENT_OFFICIAL_SOURCE_AND_IMAGE_RIGHTS"}
                   for key,seen in sorted(matches.items()) if seen],
        "no_archived_match":[key for key,seen in sorted(matches.items()) if not seen],
        "app_visible_artworks_added":0,
        "image_rights_certified":False,
    }

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root",required=True,type=Path)
    parser.add_argument("--archive",required=True,type=Path)
    parser.add_argument("--out",required=True,type=Path)
    args=parser.parse_args()
    if args.archive.stat().st_size>90000000:
        raise ValueError("Unexpected source size")
    src=candidates(args.source_root)
    raw=args.archive.read_bytes()
    dataset=json.loads(raw)
    report=crosswalk(dataset,src)
    report["archived_source_sha256"]=hashlib.sha256(raw).hexdigest()
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    print("FNG_ACCESSION_CROSSWALK","source_files",report["file_candidates"],
          "matching_archived_accessions",report["accession_keys_matched"],
          "app_integrated",report["app_visible_artworks_added"])

if __name__=="__main__":
    main()
