#!/usr/bin/env python3
"""Rijksmuseum current 2026 Linked Art search research, NOT the retired API.

Only discovery identifiers are collected at this stage. Per-object rights
of digital reproduction and direct IIIF URLs must be resolved separately.
"""
import json
from pathlib import Path
from urllib.parse import urlencode,urlsplit,parse_qs
from urllib.request import Request,urlopen
OUT=Path("data/research/fasttrack2/rijks_modern_identifiers_20261129.json")
BASE="https://data.rijksmuseum.nl/search/collection"
QUERIES=("painting","landscape","portrait","flower","modern")
def collect():
    found=set()
    lanes=[]
    for query in QUERIES:
        url=BASE+"?"+urlencode({"type":"painting","imageAvailable":"true",
                                 "description":query, "creationDate":"19??"})
        try:
            with urlopen(Request(url,headers={
                "User-Agent":"ArtDriftMuseumResearch/2.0",
                "Accept":"application/ld+json, application/json"}),timeout=22) as response:
                raw=response.read(3_000_001)
            if len(raw)>3_000_000: raise ValueError("Overlimit")
            payload=json.loads(raw)
            items=payload.get("orderedItems") or payload.get("items") or []
            if not isinstance(items,list):raise ValueError("Non-list items")
            accepted=0
            for item in items:
                identity=item.get("id") if isinstance(item,dict) else item
                if not isinstance(identity,str):continue
                parts=urlsplit(identity)
                if parts.scheme!="https" or parts.hostname!="id.rijksmuseum.nl":continue
                found.add(identity);accepted+=1
            lanes.append({"query":query,"found":len(items),
                          "valid_source_identifiers":accepted})
        except Exception as exc:
            lanes.append({"query":query,"error":str(exc)[:160]})
    result={"schema_version":1,"museum":"Rijksmuseum Netherlands",
            "source":"https://data.rijksmuseum.nl/docs/search",
            "status":"RESEARCH_ONLY","candidates":len(found),
            "rights_clearance_per_image_done":False,
            "no_auto_publish":True,"lanes":lanes,
            "identifiers":sorted(found)}
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps(result,indent=2)+"\n")
    packed=json.dumps(result,separators=(",",":"),ensure_ascii=True)
    for index,start in enumerate(range(0,len(packed),8000)):
        print(f"ARTDRIFT_RIJKS_RESEARCH_CHUNK:{index:05}:{packed[start:start+8000]}",flush=True)
    print("RIJKS_LINKED_ART_SOURCE_PROBE",json.dumps({
        "source_ids":len(found),"lanes":lanes}),flush=True)
if __name__=="__main__":collect()
