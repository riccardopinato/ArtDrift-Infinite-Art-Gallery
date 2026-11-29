#!/usr/bin/env python3
"""Independent Danish SMK source discovery — art published only after rights QA.

SMK offers public_domain and per-item rights URI. Require both; an image
presence flag alone does not grant rights. Keep unknown schemas in HOLD.
"""
import json
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

OUT = Path("data/research/fasttrack2/smk_modern_candidates_20261129.json")
BASE = "https://api.smk.dk/api/v1/art/search/"
LEGAL = {"https://creativecommons.org/publicdomain/mark/1.0/",
         "https://creativecommons.org/publicdomain/zero/1.0/"}
TERMS = ("modern", "landscape", "colour", "abstract", "portrait", "flower",
         "nature", "city", "Copenhagen", "painting")
MAX_RETURN = 100

def recognized_rights(row):
    return (row.get("public_domain") is True and
            row.get("rights") in LEGAL)

def valid_image(url):
    if not isinstance(url,str) or not url:
        return False
    p = urlsplit(url)
    return (p.scheme=="https" and
            p.hostname in {"iip.smk.dk", "api.smk.dk", "open.smk.dk"} and
            not p.username and not p.password)

def collect():
    records = {}
    lanes = []
    for term in TERMS:
        url = BASE + "?" + urlencode({
            "keys": "*", "offset": "0", "rows": str(MAX_RETURN),
            "q": term,
            "filters": "[public_domain:true]",
        })
        try:
            with urlopen(Request(url, headers={
                "User-Agent":"ArtDrift-OpenAccess-Research/2.0",
                "Accept":"application/json"}),timeout=23) as response:
                raw=response.read(5_000_001)
            if len(raw)>5_000_000: raise ValueError("Too many bytes")
            result=json.loads(raw)
            found=result.get("items") or result.get("data") or []
            if not isinstance(found,list): raise ValueError("Unexpected SMK schema")
            eligible=0
            for row in found:
                if not isinstance(row,dict) or not recognized_rights(row):
                    continue
                image = row.get("image_native") or row.get("image_iiif") or row.get("image_thumbnail")
                if not valid_image(image): continue
                identity=row.get("object_number") or row.get("id")
                if not identity: continue
                key="smk:"+str(identity)
                records[key]={
                    "source_identity":key,
                    "title":str(row.get("title") or "")[:200],
                    "source_rights_uri":row["rights"],
                    "public_domain":True,
                    "image_source_url":image,
                    "publication_status":"RESEARCH_ONLY"}
                eligible+=1
            lanes.append({"q":term,"fetched":len(found),"eligible":eligible})
        except Exception as error:
            lanes.append({"q":term,"error":str(error)[:160]})
    payload={"schema_version":1,"museum":"SMK National Gallery of Denmark",
             "policy":"https://www.smk.dk/article/smk-api/",
             "status":"RESEARCH_ONLY","source_lanes":lanes,
             "candidate_count":len(records),"records":list(records.values())}
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps(payload,indent=2)+"\n")
    print("SMK_MODERN_SOURCE_PROBE",json.dumps({
        "candidates":len(records),"lanes":lanes}),flush=True)
if __name__=="__main__":collect()
