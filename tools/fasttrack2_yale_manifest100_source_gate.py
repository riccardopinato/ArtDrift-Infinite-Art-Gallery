#!/usr/bin/env python3
"""Actual 100 Yale YCBA IIIF manifests: classification and media-rights gate.

Input is the immutable official 100 OAI IDs from Actions run 46398200046.
Each independent manifest is fetched live from the Yale IIIF Consortium-documented
host and checked for two separate explicit open-use signals, actual medium,
collection type and every canvas media-rights statement. No speculative imports.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlparse
from urllib.request import Request, urlopen

OAI_RE = re.compile(r"^oai:tms\.ycba\.yale\.edu:(\d{1,12})$")
BASE = "https://manifests.collections.yale.edu/ycba/obj/"
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
USER_AGENT = "ArtDrift-YCBA-OpenAccess/1.0 (metadata/rights audit; no image download)"


def get_manifest(numeric):
    if not numeric.isdigit() or not 1<=len(numeric)<=12:
        raise ValueError("Invalid source-native Yale TMS ID")
    url=BASE+numeric
    request=Request(url,headers={"User-Agent":USER_AGENT,"Accept":"application/json"})
    with urlopen(request,timeout=22) as response:
        if response.status!=200 or urlparse(response.geturl()).hostname!="manifests.collections.yale.edu":
            raise ValueError("Untrusted manifest response host/status")
        raw=response.read(5_000_001)
        if len(raw)>5_000_000:raise ValueError("Oversized YCBA manifest")
        return json.loads(raw), {
            "url":url,"sha256":hashlib.sha256(raw).hexdigest(),
            "bytes":len(raw),"http_status":response.status
        }


def english(field):
    if isinstance(field,str):return field.strip()
    if isinstance(field,list):return english(field[0]) if field else ""
    if isinstance(field,dict):
        for k in ("en","none"):
            if k in field:return english(field[k])
    return ""


def metadata(doc):
    values={}
    for m in doc.get("metadata",[]):
        if not isinstance(m,dict):continue
        k=english(m.get("label"))
        v=english(m.get("value"))
        if k and v:values[k]=v
    return values


def image_bodies(doc):
    result=[]
    # IIIF Presentation v3: Manifest.items -> Canvas.items -> AnnotationPage.items
    for canvas in doc.get("items",[]):
        if not isinstance(canvas,dict):continue
        for page in canvas.get("items",[]):
            if not isinstance(page,dict):continue
            for annotation in page.get("items",[]):
                if not isinstance(annotation,dict):continue
                body=annotation.get("body")
                bodies=body if isinstance(body,list) else [body]
                for b in bodies:
                    if not isinstance(b,dict):continue
                    uri=b.get("id","")
                    if not isinstance(uri,str):continue
                    parsed=urlparse(uri)
                    if parsed.scheme!="https" or parsed.username or parsed.password:continue
                    result.append({
                        "url":uri[:300],
                        "format":b.get("format"),
                        "type":b.get("type"),
                        "rights":b.get("rights"),
                        "service_urls":[s.get("id") for s in b.get("service",[])
                                        if isinstance(s,dict) and isinstance(s.get("id"),str)][:3],
                    })
    return result


def inspect(native):
    try:
        doc,proof=get_manifest(native)
        props=metadata(doc)
        media=image_bodies(doc)
        top_rights=doc.get("rights")
        public_domain=props.get("Copyright Statement","").casefold()=="public domain"
        painting="painting" in props.get("Collection","").casefold()
        # A top-level CC0 statement is for the manifest; the individual image
        # body must also explicitly say CC0 before direct media reuse.
        licensed=[m for m in media if m.get("rights")==CC0]
        eligible=bool(painting and public_domain and top_rights==CC0 and licensed)
        return {
            "native_id":native,"status":"MEDIA_RIGHTS_READY_FOR_PIXEL_QA" if eligible
                           else "HOLD_SOURCE_RIGHTS_OR_TYPE",
            "source":proof,"manifest_rights":top_rights,
            "copyright_statement":props.get("Copyright Statement"),
            "collection":props.get("Collection"),
            "title":props.get("Title") or english(doc.get("label")),
            "creator":props.get("Creator"),
            "date":props.get("Date"),
            "medium":props.get("Medium"),
            "image_annotation_count":len(media),
            "image_explicit_cc0_count":len(licensed),
            "media_sample":media[:3],
        }
    except Exception as exc:
        return {"native_id":native,"status":"HOLD_ACCESS",
                "error":type(exc).__name__+": "+str(exc)[:280]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    oai=json.loads(args.input.read_text())
    ids=oai["identifiers"]
    if len(ids)!=100 or oai["unique_identifiers"]!=100:
        raise ValueError("Input must be exact 100 real OAI unique IDs")
    native_ids=[]
    for source in ids:
        m=OAI_RE.fullmatch(source)
        if not m:raise ValueError("Unexpected OAI native ID "+source)
        native_ids.append(m.group(1))
    records=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(inspect,native) for native in native_ids]
        for q in as_completed(futures):
            records.append(q.result())
    records.sort(key=lambda q:int(q["native_id"]))
    summary=Counter(r["status"] for r in records)
    parsed={
        "schema":"artdrift.yale.100_manifests_source_gate.v1",
        "timestamp_utc":datetime.now(timezone.utc).isoformat(),
        "provider":"yale_center_british_art",
        "source_oai_run_id":46398200046,
        "source_native_count":100,
        "manifest_statuses":dict(summary),
        "media_eligible_for_pixel_review":summary["MEDIA_RIGHTS_READY_FOR_PIXEL_QA"],
        "new_artworks_integrated":0,
        "rights_requirement":"manifest CC0, explicit Public Domain catalogue statement, AND individual media CC0",
        "records":records,
    }
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(parsed,indent=2,ensure_ascii=False)+"\n")
    print("YALE_100_MANIFESTS_ACTUAL",dict(summary),
          "ELIGIBLE_MEDIA_FOR_PIXEL_QA",parsed["media_eligible_for_pixel_review"],flush=True)


if __name__=="__main__":
    main()
