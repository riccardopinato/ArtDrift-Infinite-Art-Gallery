#!/usr/bin/env python3
"""Retrieve genuine images only for 17 exact archival Finnish Gallery object IDs.

Official 2018 catalogue archive supplies exact artwork identifier/type/title/
creator; Commons image info supplies independent bitmap and file license.
No metadata-only promotions, invented captions, or Play licensing claims.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urlsplit, urlencode
from urllib.request import Request, urlopen

from PIL import Image
from artdrift_fng_archived_crosswalk import candidates, canon

Image.MAX_IMAGE_PIXELS = 25000000
API="https://commons.wikimedia.org/w/api.php"
UA="ArtDrift-FNG-ArchiveCC0/1.0 (github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery)"
ROOT_ID=11000000000
MUSEUM_NAMES={
    "ateneum_helsinki":"Ateneum Art Museum, Helsinki",
    "sinebrychoff_helsinki":"Sinebrychoff Art Museum, Helsinki",
}
# Independently audited historical author death years, not birth years.
# Any unlisted/unknown/living source artist is automatically held.
DECEASED={
    "Lundahl, Amélie":1914, "Thomé, Verner":1953,
    "Larson, Marcus":1864, "Ekman, Robert Wilhelm":1873,
    "Knutson, Johan":1899, "Lindholm, Berndt":1914,
    "Arosenius, Ivar":1909, "Kreuger, Nils":1930,
    "Monticelli, Adolphe":1886, "Neer, Aert van der":1677,
}
LICENSES={"cc0","cc0 1.0","public domain"}

def safe(url,hosts):
    if not isinstance(url,str): return False
    try:
        p=urlsplit(url)
        return (p.scheme=="https" and p.hostname in hosts and
                p.username is None and p.password is None and
                p.port in (None,443) and not p.fragment)
    except (TypeError,ValueError):
        return False

def source_metadata(info,key):
    meta=info.get("extmetadata")
    item=meta.get(key) if isinstance(meta,dict) else None
    return str(item.get("value","")).strip()[:160] if isinstance(item,dict) else ""

def source_page(page, candidate):
    """Require Commons exact pageid, original image and independently live license."""
    if not isinstance(page,dict): return None
    sourceid=candidate["source_file_id"]
    ident=int(sourceid.split(":")[1])
    if page.get("pageid")!=ident or not str(page.get("title","")).startswith("File:"):
        return None
    info=(page.get("imageinfo") or [{}])[0]
    if not isinstance(info,dict):return None
    name=source_metadata(info,"LicenseShortName").lower()
    copyright=source_metadata(info,"Copyrighted").lower()
    if name not in LICENSES or copyright not in {"false","0",""}:return None
    original=info.get("url")
    preview=info.get("thumburl") or info.get("url")
    detail=info.get("descriptionurl")
    if not (safe(detail,{"commons.wikimedia.org"}) and
            "/wiki/File:" in urlsplit(detail).path and
            safe(original,{"upload.wikimedia.org"}) and
            urlsplit(original).path.startswith("/wikipedia/commons/") and
            safe(preview,{"upload.wikimedia.org","thumb.wikimedia.org"}) and
            urlsplit(preview).path.startswith("/wikipedia/commons/")):
        return None
    if detail!=candidate["commons_file_page"]:
        return None
    if original!=candidate["original_image_source_url"]:
        return None
    if original.lower().split("?")[0].endswith((".tif",".tiff")) and not info.get("thumburl"):
        return None
    return {"commons_pageid":ident,"commons_file_title":page["title"],
            "commons_file_page":detail,"image_preview_url":preview,
            "original_image_url":original,"file_license":source_metadata(info,"LicenseShortName")}

def request_pages(claims):
    ids="|".join(str(int(x["source_file_id"].split(":")[1])) for x in claims)
    args={"action":"query","format":"json","prop":"imageinfo",
          "pageids":ids,"iiprop":"url|extmetadata|size","iiurlwidth":"480",
          "iiextmetadatafilter":"LicenseShortName|Copyrighted"}
    uri=API+"?"+urlencode(args)
    if not safe(uri,{"commons.wikimedia.org"}):raise ValueError("Untrusted query")
    req=Request(uri,headers={"User-Agent":UA,"Accept":"application/json"})
    with urlopen(req,timeout=28) as res:
        if res.status!=200 or not safe(res.geturl(),{"commons.wikimedia.org"}):
            raise OSError("Untrusted Commons response")
        raw=res.read(3500001)
    if len(raw)>3500000:raise ValueError("Oversized source payload")
    result=json.loads(raw)
    if not isinstance(result,dict) or result.get("error"):
        raise ValueError("Commons API source error")
    return (result.get("query") or {}).get("pages") or {}

def image_bytes(url):
    if not safe(url,{"upload.wikimedia.org","thumb.wikimedia.org"}) or not (
            urlsplit(url).path.startswith("/wikipedia/commons/")):
        raise ValueError("Untrusted Commons image")
    req=Request(url,headers={"User-Agent":UA,"Accept":"image/jpeg,image/png,image/webp,image/tiff"})
    with urlopen(req,timeout=26) as res:
        if res.status!=200 or not safe(res.geturl(),{"upload.wikimedia.org","thumb.wikimedia.org"}):
            raise ValueError("Untrusted Commons image delivery redirect")
        data=res.read(7500001)
    if len(data)>7500000:raise ValueError("Image too large")
    return data

def render(raw):
    with Image.open(BytesIO(raw)) as im:
        im.load()
        w,h=im.size
        if w<140 or h<140 or not 0.20<=w/h<=5.0:
            raise ValueError("Invalid painting preview geometry")
        img=im.convert("RGB")
        img.thumbnail((480,480),Image.Resampling.LANCZOS)
        webp=None
        for q in (76,68,58,50,42,34):
            dest=BytesIO()
            img.save(dest,format="WEBP",quality=q,method=5)
            if dest.tell()<=32000:
                webp=dest.getvalue()
                break
        if not webp or webp[:4]!=b"RIFF" or webp[8:12]!=b"WEBP":
            raise ValueError("No real <=32KB WebP encoded")
    return webp,(w,h)

def row_date(fields):
    values=fields.get("date") or []
    for value in values:
        if not isinstance(value,str) or not value.strip() or value.startswith("http"):continue
        return "Undated" if value=="ajoittamaton" else value[:80]
    return "Undated"

def official_facts(fact,candidate):
    key=fact["inventory_number"]
    claim=fact["museum_file_claims"]
    if not any(x["commons_file_id"]==candidate["source_file_id"] and
               canon(x["source_accession"])==canon(key) and
               x["museum_key"]==candidate["museum_key"] for x in claim):
        return None,"MISMATCH_OFFICIAL_ARCHIVE_ID"
    original=fact["archival_object_records"]
    if not original or not original[0].get("id_exactly_verified"):
        return None,"UNVERIFIED_MUSEUM_RECORD"
    fields=original[0]["source_fields"]
    if "maalaus" not in [str(x).lower().strip() for x in fields.get("type",[])]:
        return None,"NOT_CONFIRMED_PAINTING"
    artist=(fields.get("creator") or [""])[0]
    if artist not in DECEASED or DECEASED[artist]>1955:
        return None,"UNDERLYING_ARTIST_COPYRIGHT_HOLD"
    title=next((x for x in fields.get("title",[]) if isinstance(x,str) and
               x and len(x)<=300),None)
    if not title:return None,"NO_ARCHIVAL_PAINTING_TITLE"
    return {"title":title,"artist":artist,"artist_death":DECEASED[artist],
            "date":row_date(fields),"accession":key,"museum_key":candidate["museum_key"],
            "archive_record_index":original[0]["record_index"]},"ARCHIVE_OBJECT_SOURCE_MATCHED"

def one(entry,fetch=image_bytes):
    fact,claim,source=entry
    unique=fact["inventory_number"]
    actual,status=official_facts(fact,claim)
    if actual is None:return None,None,{"accession":unique,"status":"HOLD_"+status}
    media=source_page(source,claim)
    if media is None:return None,None,{"accession":unique,"status":"HOLD_FILE_RIGHTS_OR_HOST"}
    try:
        raw=fetch(media["image_preview_url"])
        webp,(w,h)=render(raw)
        id=ROOT_ID+media["commons_pageid"]
        license_name=media["file_license"]
        url=media["commons_file_page"]
        lic="CC0" if license_name.lower().startswith("cc0") else "Public Domain"
        record={"id":id,"museum_source":"fng","museum_native_id":unique,
                "source_identity":"fng:"+canon(unique),
                "museum_name":MUSEUM_NAMES[actual["museum_key"]],
                "title":actual["title"],"artist_title":actual["artist"],
                "date_display":actual["date"],"artwork_type_title":"Painting",
                "is_public_domain":True,"pixel_manifest_additive":True,
                "rights_license":lic,"rights_evidence_url":url,
                "image_license_url":("https://creativecommons.org/publicdomain/zero/1.0/"
                    if lic=="CC0" else "https://creativecommons.org/publicdomain/mark/1.0/"),
                "remote_preview_url":media["image_preview_url"],
                "remote_full_url":media["image_preview_url"],
                "remote_museum_url":url,
                "credit_line":"Finnish National Gallery archival accession; file via Wikimedia Commons",
                "bootstrap_asset":f"assets/museums/thumbs/fng_{id}.webp",
                "thumbnail":{"width":w,"height":h}}
        evidence={"accession":unique,"source_id":record["source_identity"],
                  "commons_file_id":claim["source_file_id"],
                  "commons_pageid":media["commons_pageid"],
                  "status":"SOURCE_IMAGE_VALIDATED",
                  "museum_key":actual["museum_key"],
                  "archived_record_index":actual["archive_record_index"],
                  "author_death_year":actual["artist_death"],
                  "commons_license":license_name,
                  "commons_file_page":url,
                  "commons_original_image":media["original_image_url"],
                  "image_original_sha256":hashlib.sha256(raw).hexdigest(),
                  "webp_sha256":hashlib.sha256(webp).hexdigest(),
                  "webp_bytes":len(webp)}
        return record,webp,evidence
    except Exception as exc:
        return None,None,{"accession":unique,"status":"HOLD_IMAGE_ERROR",
                          "error_type":type(exc).__name__}

def build(out,facts_path,source_root,workers=6):
    if not 1<=workers<=8:raise ValueError("Invalid parallel image budget")
    facts=json.loads(facts_path.read_text())
    if facts.get("schema")!="artdrift.fng.archived_factual_objects.v1" or (
            facts.get("distinct_inventory_records")!=17 or
            facts.get("app_visible_artworks_added")!=0 or
            facts.get("commercial_release_approved") is not False):
        raise ValueError("Unverified FNG source object pack")
    source=candidates(source_root)
    byid={x["source_file_id"]:x for group in source.values() for x in group}
    pairs=[]; ids=set()
    for entry in facts["rows"]:
        same=[byid[x["commons_file_id"]] for x in entry["museum_file_claims"]
              if x["commons_file_id"] in byid and
              byid[x["commons_file_id"]]["museum_key"]==x["museum_key"]]
        if not same:raise ValueError("Missing source image evidence for accession")
        claim=same[0] # deterministic; one work per archive inventory
        fileid=claim["source_file_id"]
        if fileid in ids:raise ValueError("A Commons image cannot map two inventory records")
        ids.add(fileid)
        pairs.append((entry,claim))
    pages=request_pages([c for _,c in pairs])
    if not isinstance(pages,dict):raise ValueError("Invalid imageinfo response")
    tasks=[]
    for entry,claim in pairs:
        ident=int(claim["source_file_id"].split(":")[1])
        page=pages.get(str(ident),{})
        tasks.append((entry,claim,page))
    rows,images,logs=[],{},[]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures=[pool.submit(one,e) for e in tasks]
        for task in as_completed(futures):
            record,webp,log=task.result()
            logs.append(log)
            if record:
                if record["id"] in images:raise ValueError("Repeated bitmap source ID")
                images[record["id"]]=webp
                rows.append(record)
            print("FNG_PIXEL_RIGHTS",log["accession"],log["status"],flush=True)
    rows.sort(key=lambda x:x["id"])
    out.mkdir(parents=True,exist_ok=True)
    (out/"thumbs").mkdir(exist_ok=True)
    for row in rows:
        (out/"thumbs"/f"fng_{row['id']}.webp").write_bytes(images[row["id"]])
    (out/"fng_verified_paintings.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2)+"\n")
    report={"schema":"artdrift.fng.official_archive_commons_images.v1",
            "source_archive_commit":facts["archive_commit"],
            "source_file_candidate_count":sum(map(len,source.values())),
            "unique_official_accessions_crosschecked":len(pairs),
            "image_verified_paintings":len(rows),
            "museums_with_verified_paintings":dict(Counter(x["museum_name"] for x in rows)),
            "source_statuses":dict(Counter(x["status"] for x in logs)),
            "records":sorted(logs,key=lambda x:x["accession"]),
            "created_utc":datetime.now(timezone.utc).isoformat(),
            "app_publication":"HOLD_EXACT_IMAGE_QA_AND_IDENTITY_INTEGRATION"}
    (out/"fng_real_image_rights.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    print("FNG_GENUINE_SOURCE_WEBPS",len(rows),
          "MUSEUMS",len(report["museums_with_verified_paintings"]),
          "SOURCE_HOLDS",report["source_statuses"],flush=True)
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",required=True,type=Path)
    parser.add_argument("--source-root",required=True,type=Path)
    parser.add_argument("--facts",required=True,type=Path)
    args=parser.parse_args()
    build(args.out,args.facts,args.source_root)

if __name__=="__main__":
    main()
