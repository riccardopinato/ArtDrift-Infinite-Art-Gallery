#!/usr/bin/env python3
"""Actual Getty Linked Art change-feed catalogue discovery, not generic guesses.

Getty supplies museum objects as Linked Art JSON-LD, and digital images are
separately licensed. Records lacking media rights remain HOLD. No image bytes
or unverified Getty artwork IDs are imported into the Flutter application.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlparse
from urllib.request import Request, urlopen

API = "https://data.getty.edu/museum/collection"
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
OBJECT_RE = re.compile(
    r"https://data\.getty\.edu/museum/collection/object/[a-zA-Z0-9-]{8,80}$"
)
USER_AGENT = "ArtDrift-CC0-source-preflight/1.0 (metadata-only audit)"


def get_json(url, *, timeout=18, limit=4_000_000):
    p = urlparse(url)
    if p.scheme != "https" or p.hostname != "data.getty.edu" or p.username or p.password:
        raise ValueError("Unapproved Getty API host")
    req = Request(url, headers={"Accept":"application/json, application/ld+json",
                                "User-Agent":USER_AGENT})
    with urlopen(req, timeout=timeout) as response:
        payload = response.read(limit+1)
        if response.status != 200 or len(payload) > limit:
            raise ValueError("Unexpected Getty response")
        return json.loads(payload), {
            "url":url,"status":response.status,"bytes":len(payload),
            "sha256":hashlib.sha256(payload).hexdigest(),
            "content_type":response.headers.get("content-type"),
        }


def find_object_refs(node, found):
    if isinstance(node, dict):
        for v in node.values():
            find_object_refs(v, found)
    elif isinstance(node, list):
        for v in node:
            find_object_refs(v, found)
    elif isinstance(node, str) and OBJECT_RE.fullmatch(node):
        found.add(node)


def primary_text(node):
    if not isinstance(node, list):
        return ""
    for item in node:
        if not isinstance(item, dict):
            continue
        v=item.get("content")
        if isinstance(v,str) and v.strip():
            return v.strip()[:400]
    return ""


def object_summary(url):
    try:
        obj, proof = get_json(url)
        title=primary_text(obj.get("identified_by"))
        if not title:
            title=primary_text(obj.get("referred_to_by"))
        paintings=(obj.get("classified_as") or [])
        representations=(obj.get("representation") or [])
        subj=(obj.get("subject_to") or [])
        ids=[t.get("id","") for t in subj if isinstance(t,dict)]
        rights_metadata=CC0 in ids
        media_links=[]
        for visual in representations:
            if not isinstance(visual,dict):
                continue
            x=visual.get("id")
            if isinstance(x,str) and x.startswith("https://data.getty.edu/"):
                media_links.append(x)
        return {
            "url":url,"id":obj.get("id"),"type":obj.get("type"),
            "title":title,"classified_as":paintings[:10],
            "object_cc0":rights_metadata,
            "object_image_representations":media_links[:20],
            "media_cc0_verified":False,
            "status":"MEDIA_RIGHTS_REVIEW" if media_links else "NO_IMAGE",
            "source":proof,
        }
    except Exception as e:
        return {"url":url,"status":"HOLD_ACCESS",
                "error":type(e).__name__+": "+str(e)[:250]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--pages",type=int,default=5)
    parser.add_argument("--max-objects",type=int,default=100)
    args=parser.parse_args()
    if not 1<=args.pages<=10 or not 1<=args.max_objects<=200:
        parser.error("bounded Getty read only (1-10 pages, 1-200 objects)")
    args.out.mkdir(parents=True,exist_ok=True)
    candidates=set()
    pages=[]
    # Early numbered pages contain 2020 group/person creation records, not
    # modern object acquisitions. Resolve the real tail of the collection
    # before attempting to interpret no artwork results as a provider failure.
    root_info = {}
    indices = list(range(1, args.pages+1))
    try:
        index, proof = get_json(f"{API}/activity-stream")
        root_info = {**proof, "keys":sorted(index),
                     "first":index.get("first"), "last":index.get("last")}
        last = index.get("last")
        if isinstance(last, dict):
            last = last.get("id")
        if isinstance(last, str):
            m = re.search(r"/activity-stream/page/(\\d+)$", last)
            if m:
                last_num = int(m.group(1))
                indices = list(range(last_num, max(0,last_num-args.pages), -1))
        print("GETTY_ACTIVITY_ROOT",str(root_info.get("last"))[:120],flush=True)
    except Exception as exc:
        root_info = {"status":"HOLD_ACCESS","error":str(exc)[:280]}
    for p in indices:
        url=f"{API}/activity-stream/page/{p}"
        try:
            content,proof=get_json(url)
            links=set()
            find_object_refs(content,links)
            candidates.update(links)
            pages.append({
                **proof,"root_keys":sorted(content.keys()) if isinstance(content,dict) else [],
                "type":content.get("type") if isinstance(content,dict) else None,
                "collection_length": len(content.get("orderedItems",[]))
                if isinstance(content,dict) else 0,
                "object_refs_found":len(links),
                "activity_sample": [json.dumps(x, ensure_ascii=False)[:1100]
                                    for x in content.get("orderedItems", [])[:3]]
                if isinstance(content, dict) else [],
            })
        except Exception as e:
            pages.append({"url":url,"status":"HOLD_ACCESS","error":
                          type(e).__name__+": "+str(e)[:280]})
        print("GETTY_ACTIVITY_PAGE",p,"total_observed_unique",len(candidates),flush=True)
        if len(candidates)>=args.max_objects:break
    chosen=sorted(candidates)[:args.max_objects]
    records=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(object_summary,url) for url in chosen]
        for task in as_completed(futures):
            records.append(task.result())
    records.sort(key=lambda x:x["url"])
    report={
        "schema_version":1,
        "provider":"getty",
        "timestamp_utc":datetime.now(timezone.utc).isoformat(),
        "root":root_info,
        "pages":pages,
        "candidate_unique_object_refs":len(candidates),
        "object_records_attempted":len(chosen),
        "source_response_success":sum(r.get("source",{}).get("status")==200 for r in records),
        "paintings_with_media_cc0_images_approved":0,
        "integrated_on_main":0,
        "distinct_museum_admitted":False,
        "method":"official Linked Art ActivityStream metadata-first",
        "blocked_media":"Media record's own CC0 license is required, not the catalogue metadata CC0",
        "records":records,
    }
    out=args.out/"getty_activity_source_evidence.json"
    out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    print("GETTY_REAL_SOURCE_GATE",
          report["source_response_success"],"/",len(chosen),
          "objects; 0 image rights certified",flush=True)


if __name__=="__main__":
    main()
