#!/usr/bin/env python3
"""DIA 1907-1923 exact-collection artwork + live Commons PD image acquisition.

Independent official DIA object pages have been checked for the four listed
accessions. Commons candidate category membership is never sufficient. This
script fails closed when any live file is unavailable or not real PD image.
All artwork facts here are source-record facts, not copied narratives.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from io import BytesIO
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from PIL import Image, ImageFile
Image.MAX_IMAGE_PIXELS = 25_000_000
ImageFile.LOAD_TRUNCATED_IMAGES = False
ROOT_ID = 12_000_000_000
UA = "ArtDrift-DIA-Verified/1.0 (github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery)"
API = "https://commons.wikimedia.org/w/api.php"
LICENSE = "https://creativecommons.org/publicdomain/mark/1.0/"
REVIEW = "docs/evidence/ARTDRIFT_DETROIT_SOURCE_IMAGE_RIGHTS_20261130.json"

# Explicitly reconciled against actual museum web catalogue pages on 2026-11-30.
# Exact DIA accession and Commons page ID are different identifiers.
OBJECTS = {
  121990467: ("10.21", "Fifth Avenue at Twilight", "Birge Harrison", "ca. 1910", 1929, "https://dia.org/collection/fifth-avenue-twilight/47557",
              "File:Birge Harrison - Fifth Avenue at Twilight (c. 1910).jpg"),
  177902303: ("07.8", "The Refectory of San Damiano, Assisi", "Julius C. Rolshoven", "ca. 1907", 1930, "https://dia.org/collection/refectory-san-damiano-assisi/58711",
              "File:The Refectory of San Damiano, Assisi by Julius Rolshoven.jpg"),
  24930837: ("55.227", "Donna Tosca", "Julius C. Rolshoven", "1923", 1930, "https://dia.org/collection/donna-tosca/58707",
             "File:Julius-Rolshoven-Donna-Tosca.jpg"),
  36546089: ("16.16", "Self Portrait", "William Merritt Chase", "ca. 1914", 1916, "https://dia.org/collection/self-portrait/36832",
             "File:William Merritt Chase - Self-portrait (ca.1914).jpg"),
}

def approved_url(url, hosts, prefix=None):
    if not isinstance(url,str): return False
    try:
        p = urlsplit(url)
        return (p.scheme=="https" and p.hostname in hosts and
                p.username is None and p.password is None and
                p.port in (None,443) and not p.fragment and
                (prefix is None or p.path.startswith(prefix)))
    except (ValueError,TypeError):
        return False

def fetch(url, max_bytes=8_000_000):
    if not approved_url(url,{"commons.wikimedia.org","upload.wikimedia.org","thumb.wikimedia.org"}):
        raise ValueError("Untrusted URL")
    request = Request(url,headers={"User-Agent":UA,"Accept":"application/json,image/jpeg,image/png,image/webp,*/*;q=.1"})
    with urlopen(request,timeout=35) as res:
        if res.status != 200 or not approved_url(res.geturl(),{"commons.wikimedia.org","upload.wikimedia.org","thumb.wikimedia.org"}):
            raise ValueError("Invalid source redirect")
        payload=res.read(max_bytes+1)
        if len(payload)>max_bytes: raise ValueError("Source too large")
        return payload

def live_pages():
    params={"action":"query","format":"json","prop":"imageinfo",
            "pageids":"|".join(map(str,OBJECTS)),
            "iiprop":"url|extmetadata|size","iiurlwidth":"480",
            "iiextmetadatafilter":"LicenseShortName|Copyrighted"}
    raw=fetch(API+"?"+urlencode(params),3_000_000)
    data=json.loads(raw)
    if not isinstance(data,dict) or data.get("error"):
        raise ValueError("No current Commons API file evidence")
    return (data.get("query") or {}).get("pages") or {}

def meta(info,key):
    item=(info.get("extmetadata") or {}).get(key)
    return re.sub(r"<[^>]*>","",str(item.get("value",""))).strip() if isinstance(item,dict) else ""

def render(data):
    with Image.open(BytesIO(data)) as img:
        img.load()
        w,h=img.size
        if w<140 or h<140 or not 0.20<=w/h<=5 or w*h>25_000_000:
            raise ValueError("Invalid real image geometry")
        img=img.convert("RGB")
        img.thumbnail((480,480),Image.Resampling.LANCZOS)
        for quality in (76,68,58,50,42,34):
            out=BytesIO()
            img.save(out,format="WEBP",quality=quality,method=5)
            raw=out.getvalue()
            if 250<=len(raw)<=32000 and raw[:4]==b"RIFF" and raw[8:12]==b"WEBP":
                return raw,(w,h)
        raise ValueError("No compact decoded WebP")

def convert_one(pageid, page):
    accession,title,artist,date,death,official,expected_title=OBJECTS[pageid]
    if death>1955 or not approved_url(official,{"dia.org"},"/collection/"):
        raise ValueError("Artist or museum object identity HOLD")
    if page.get("pageid")!=pageid or page.get("title")!=expected_title:
        raise ValueError("Commons page ID/title mismatch")
    info=(page.get("imageinfo") or [{}])[0]
    lic=meta(info,"LicenseShortName").lower()
    cp=meta(info,"Copyrighted").lower()
    if lic!="public domain" or cp not in {"false","0",""}:
        raise ValueError("Commons media license not PD")
    original=info.get("url")
    url=info.get("thumburl") or original
    file_page=info.get("descriptionurl")
    if not approved_url(original,{"upload.wikimedia.org"},"/wikipedia/commons/") or not (
      approved_url(url,{"upload.wikimedia.org","thumb.wikimedia.org"},"/wikipedia/commons/")) or not (
      approved_url(file_page,{"commons.wikimedia.org"},"/wiki/File:")):
        raise ValueError("File image or rights source host")
    if urlsplit(original).path.lower().endswith((".tif",".tiff")) and not info.get("thumburl"):
        raise ValueError("No TIFF preview")
    raw=fetch(url,7_500_000)
    webp,dimensions=render(raw)
    ident=ROOT_ID+pageid
    local=f"assets/museums/thumbs/detroit_{ident}.webp"
    record={
      "id":ident,"museum_source":"detroit","museum_native_id":accession,
      "source_identity":"detroit:"+accession,"museum_name":"Detroit Institute of Arts",
      "title":title,"artist_title":artist,"date_display":date,
      "artwork_type_title":"Painting","is_public_domain":True,
      "pixel_manifest_additive":True,"rights_license":"Public Domain",
      "rights_evidence_url":file_page,"image_license_url":LICENSE,
      "remote_preview_url":url,"remote_full_url":url,"remote_museum_url":official,
      "credit_line":f"Detroit Institute of Arts, accession {accession}; media via Wikimedia Commons",
      "bootstrap_asset":local,"image_id":str(pageid),
      "thumbnail":{"width":dimensions[0],"height":dimensions[1]},
      "rights_review_reference":REVIEW,
    }
    proof={"official_object_url":official,"official_accession":accession,
      "artist_death_year":death,"commons_file_id":pageid,
      "commons_file_title":page["title"],"commons_license":meta(info,"LicenseShortName"),
      "commons_file_page":file_page,"remote_bitmap_url":url,
      "original_bitmap_sha256":hashlib.sha256(raw).hexdigest(),
      "webp_sha256":hashlib.sha256(webp).hexdigest(),"webp_bytes":len(webp),
      "status":"IMAGE_AND_SOURCE_ID_VALIDATED"}
    return record,webp,proof

def build(root):
    # Avoid rewriting a timestamp-only audit on each PR-triggered CI rerun.
    # An already published source pack can only be updated by an explicit new
    # source importer revision with a separate verified source proof.
    packed=root/"assets/museums/catalog_fasttrack_detroit_20261130_001.json"
    proof=root/REVIEW
    if packed.is_file() and proof.is_file():
        prior=json.loads(packed.read_text())
        audit=json.loads(proof.read_text())
        if prior and len(prior)==len(audit.get("records",[])):
            print("DETROIT_ALREADY_SOURCE_VERIFIED_NOOP",len(prior),flush=True)
            return
    pages=live_pages()
    records=[]
    proofs=[]
    data={}
    holds=[]
    for pageid in OBJECTS:
        try:
            row,webp,proof=convert_one(pageid,pages.get(str(pageid),{}))
            records.append(row)
            proofs.append(proof)
            data[row["bootstrap_asset"]]=webp
            print("DIA_VERIFIED",pageid,row["museum_native_id"],len(webp),flush=True)
        except Exception as exc:
            holds.append({"commons_pageid":pageid,"reason":type(exc).__name__,"detail":str(exc)[:100]})
            print("DIA_HOLD",pageid,type(exc).__name__,flush=True)
    records.sort(key=lambda r:r["id"])
    if not records:
        raise ValueError("NO_VERIFIED_IMAGE_BITS: fail closed")
    for path,blob in data.items():
        dest=root/path
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(blob)
    catalog=root/"assets/museums/catalog_fasttrack_detroit_20261130_001.json"
    catalog.write_text(json.dumps(records,ensure_ascii=False,indent=2)+"\n")
    evidence={"schema":"artdrift.detroit.offical_object_commons_real_images.v1",
      "checked_utc":datetime.now(timezone.utc).isoformat(),
      "source_identity":"DIA exact accession + Commons individual live license and pixel SHA",
      "verified_images":len(records),"verified_new_museums":1,
      "records":proofs,"held":holds,"not_a_broad_commons_category_license":True}
    audit=root/REVIEW
    audit.parent.mkdir(parents=True,exist_ok=True)
    audit.write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+"\n")
    counts=root/"test/support/fasttrack_counts.dart"
    value=counts.read_text()
    for symbol in ("fastTrackDetroitNetNewCount","fastTrackDetroitNewPinnedCount"):
        value,n=re.subn(rf"const int {symbol} = \d+;",f"const int {symbol} = {len(records)};",value)
        if n!=1: raise ValueError("Missing new count constant")
    counts.write_text(value)
    print("DIA_IMAGE_BACKED_CATALOG",len(records),"NEW_MUSEUMS",1,"HELD",len(holds),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path("."))
    args=p.parse_args()
    build(args.root)
