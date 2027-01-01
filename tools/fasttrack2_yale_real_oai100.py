#!/usr/bin/env python3
"""Yale Center for British Art current OAI identifier harvest and IIIF proof.

Only original identifiers and rights statements are kept. No painting is
accepted until the per-object and per-image terms are actually retrievable.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

OAI = "https://harvester-bl.britishart.yale.edu/oaicatmuseum/OAIHandler"
IIIF_EXAMPLE = "https://manifests.collections.yale.edu/ycba/obj/1772"
UA = "ArtDrift Yale OpenAccess FastTrack/2026-11-30 (source audit)"


def request(url, *, limit=8_000_000, timeout=30):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in (
            "harvester-bl.britishart.yale.edu",
            "manifests.collections.yale.edu"):
        raise ValueError("unapproved Yale data host")
    req = urllib.request.Request(url, headers={"User-Agent":UA,
         "Accept":"application/xml, text/xml, application/json"})
    with urllib.request.urlopen(req,timeout=timeout) as response:
        payload = response.read(limit+1)
        if response.status != 200 or len(payload)>limit:
            raise ValueError("unexpected Yale response")
        return payload, {"url":url,"sha256":hashlib.sha256(payload).hexdigest(),
                         "http_status":response.status,"bytes":len(payload),
                         "content_type":response.headers.get("content-type","")}


def collect_ids(raw):
    root=ET.fromstring(raw)
    errors=[el.text for el in root.iter() if el.tag.split("}")[-1]=="error"]
    if errors: raise ValueError("OAI error: "+str(errors)[:300])
    identifiers=[]
    tokens=[]
    for header in root.iter():
        if header.tag.split("}")[-1]!="header":
            continue
        if header.attrib.get("status")=="deleted":
            continue
        for child in header:
            if child.tag.split("}")[-1]=="identifier" and child.text:
                identifiers.append(child.text.strip())
    for el in root.iter():
        if el.tag.split("}")[-1]=="resumptionToken" and el.text:
            tokens.append(el.text.strip())
    return identifiers, tokens


def inspect_manifest():
    try:
        raw, proof=request(IIIF_EXAMPLE,limit=6_000_000)
        js=json.loads(raw)
        top=list(js.keys())
        return {**proof,"status":"SOURCE_AVAILABLE",
                "manifest_fields":top,
                "license":js.get("license"),
                "rights":js.get("rights"),
                "attribution":js.get("attribution"),
                "metadata_sample":str(js.get("metadata",[]))[:2500],
                "label":str(js.get("label",""))[:300],
                "canvas_count":len(js.get("sequences",[])) if isinstance(js.get("sequences"),list) else len(js.get("items",[])) if isinstance(js.get("items"),list) else 0,
                "not_yet_approved":True}
    except Exception as e:
        return {"url":IIIF_EXAMPLE,"status":"HOLD_ACCESS",
                "error":type(e).__name__+": "+str(e)[:250]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    attempts=[]
    candidates=[]
    for prefix in ("lido","oai_dc"):
        url=OAI+"?"+urllib.parse.urlencode({"verb":"ListIdentifiers",
                                            "metadataPrefix":prefix})
        try:
            raw, proof=request(url,timeout=28)
            ids, tokens=collect_ids(raw)
            attempts.append({**proof,"status":"OAI_IDENTIFIERS_AVAILABLE",
                             "metadata_prefix":prefix,
                             "record_count":len(ids),
                             "has_resumption_token":bool(tokens),
                             "ids_sample":ids[:8]})
            candidates=ids[:100]
            if candidates:break
        except Exception as e:
            attempts.append({"url":url,"status":"HOLD_ACCESS",
                             "error":type(e).__name__+": "+str(e)[:250]})
    manifest=inspect_manifest()
    report={
      "schema":"artdrift.yale.oai_iiif_source_probe.v1",
      "queried_at_utc":datetime.now(timezone.utc).isoformat(),
      "institution":"Yale Center for British Art",
      "oai":attempts,
      "identifiers":candidates,
      "unique_identifiers":len(set(candidates)),
      "example_iiif":manifest,
      "image_media_rights_certified":0,
      "artworks_added_to_canvas":0,
      "status":"RESEARCH_ONLY_HOLD",
      "privacy":"public collection only, no account API",
    }
    if len(candidates)!=len(set(candidates)):
        raise ValueError("Duplicate Yale OAI IDs: hold batch")
    (args.out/"yale_oai_iiif_candidate100.json").write_text(
        json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    print("YALE_OFFICIAL_SOURCE_IDS",len(candidates),
          "IIIF",manifest.get("status"),flush=True)


if __name__=="__main__":
    main()
