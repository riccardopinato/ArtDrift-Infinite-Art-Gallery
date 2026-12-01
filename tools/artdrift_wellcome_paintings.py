#!/usr/bin/env python3
"""Wellcome Collection: open-license, real paintings, official object identity.

Only canonical Wellcome catalogue record + individual image API PD/CC0 license,
paintings made before 1850, downloaded IIIF image and SHA256-checked WebP
can be admitted. Query results, artworks without explicit rights or generic
scans never count. No API key, paid service or unaudited external CDN.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from PIL import Image, ImageFile
Image.MAX_IMAGE_PIXELS=25_000_000
ImageFile.LOAD_TRUNCATED_IMAGES=False
ROOT_ID=14_000_000_000
API="https://api.wellcomecollection.org/catalogue/v2/images"
REVIEW="docs/evidence/ARTDRIFT_WELLCOME_IMAGE_RIGHTS_20261130.json"
PACK="assets/museums/catalog_fasttrack_wellcome_20261130_001.json"
UA="ArtDrift-WellcomePublicDomain/1.0 (github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery)"

def safe(url,hosts,prefix=None):
    if not isinstance(url,str): return False
    try:
        p=urlsplit(url)
        return (p.scheme=="https" and p.hostname in hosts and
                p.username is None and p.password is None and
                p.port in (None,443) and not p.fragment and
                (prefix is None or p.path.startswith(prefix)))
    except (ValueError,TypeError):
        return False

def fetch(url,hosts,limit=5_000_000):
    if not safe(url,hosts):
        raise ValueError("Untrusted external host")
    req=Request(url,headers={"User-Agent":UA,"Accept":"application/json,image/jpeg,image/png,image/webp,*/*;q=.1"})
    with urlopen(req,timeout=32) as res:
        if res.status!=200 or not safe(res.geturl(),hosts):
            raise ValueError("Untrusted redirect or status")
        blob=res.read(limit+1)
        if len(blob)>limit: raise ValueError("Unbounded source size")
        return blob

def json_source(url):
    blob=fetch(url,{"api.wellcomecollection.org"},3_000_000)
    doc=json.loads(blob)
    if not isinstance(doc,dict) or doc.get("type")=="Error":
        raise ValueError("Bad Wellcome source API")
    return doc

def license_of(image):
    locations=[]
    if isinstance(image.get("thumbnail"),dict):
        locations.append(image["thumbnail"])
    locations.extend(x for x in image.get("locations",[]) if isinstance(x,dict))
    for loc in locations:
        lic=loc.get("license")
        if not isinstance(lic,dict): continue
        lid=str(lic.get("id","")).strip().lower()
        link=str(lic.get("url","")).lower().rstrip("/")
        if lid in {"pdm","cc0"} or link in {
          "https://creativecommons.org/publicdomain/mark/1.0",
          "https://creativecommons.org/publicdomain/zero/1.0"}:
            return ("CC0" if lid=="cc0" or "/zero/" in link else "Public Domain",loc)
    return None,None

def work_year(source):
    years=[]
    for event in source.get("production",[]) if isinstance(source.get("production"),list) else []:
        for d in event.get("dates",[]) if isinstance(event.get("dates"),list) else []:
            if not isinstance(d,dict): continue
            end=d.get("to") or d.get("label") or ""
            found=re.findall(r"(?<!\d)(1[0-8]\d{2})(?!\d)",str(end))
            if found: years.extend(map(int,found))
    # Restrict to safely old works instead of guessing an artist death year.
    return max(years) if years else None

def is_painting(source):
    genres=source.get("genres")
    labels=[str(x.get("label","")).strip().lower() for x in genres
            if isinstance(x,dict)] if isinstance(genres,list) else []
    # Exclude photographic reproduction, prints, book plates and manuscripts.
    return any(s in {"paintings","painting","oil paintings","oil painting"} for s in labels)

def iiif_preview(image,location):
    url=location.get("url") or (image.get("thumbnail") or {}).get("url")
    if not safe(url,{"iiif.wellcomecollection.org"}):
        raise ValueError("Unknown image-service origin")
    p=urlsplit(url)
    if not p.path.endswith("/info.json"):
        raise ValueError("Not a canonical IIIF image API")
    return url[:-len("info.json")]+"full/480,/0/default.jpg"

def webp(data):
    with Image.open(BytesIO(data)) as original:
        original.load()
        w,h=original.size
        if w<180 or h<180 or w*h>25_000_000 or not 0.25<=w/h<=4:
            raise ValueError("Invalid painting bitmap geometry")
        img=original.convert("RGB")
        img.thumbnail((480,480),Image.Resampling.LANCZOS)
        for q in (76,68,58,50,42,34):
            out=BytesIO()
            img.save(out,format="WEBP",quality=q,method=5)
            raw=out.getvalue()
            if 250<=len(raw)<=32000 and raw[:4]==b"RIFF" and raw[8:12]==b"WEBP":
                return raw,(w,h)
        raise ValueError("WebP image exceeds 32KB budget")

def convert(image):
    src=image.get("source") or {}
    if not isinstance(src,dict):
        raise ValueError("Not an official Wellcome collection work")
    kind,location=license_of(image)
    if kind not in {"Public Domain","CC0"}:
        raise ValueError("Image-specific public domain rights not recorded")
    source_id=src.get("id")
    media_id=image.get("id")
    if (not isinstance(source_id,str) or not re.fullmatch(r"[a-z0-9]{6,24}",source_id)
       or not isinstance(media_id,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{4,45}",media_id)):
        raise ValueError("No exact Wellcome work/image identity")
    # Image summaries can omit complete work date/genre/artist fields.
    # Read the individual OFFICIAL work record for independent source proof.
    if not is_painting(src) or work_year(src) is None or not src.get("contributors"):
        source_url="https://api.wellcomecollection.org/catalogue/v2/works/"+source_id
        detail=json_source(source_url+"?"+urlencode({"include":"genres,production,contributors"}))
        if detail.get("id") != source_id:
            raise ValueError("Image and museum object source ID mismatch")
        src=detail
    if not is_painting(src):
        raise ValueError("Official work is not a painting")
    year=work_year(src)
    if year is None or year>1849 or year<1400:
        raise ValueError("Creation date not old enough for copyright confidence")
    title=str(src.get("title","")).strip()
    if not title or len(title)>400: raise ValueError("Missing or unusable title")
    artists=[str(x.get("agent",{}).get("label","")).strip() for x in src.get("contributors",[])
             if isinstance(x,dict) and isinstance(x.get("agent"),dict)]
    artist=next((x for x in artists if x),None)
    if not artist: raise ValueError("Missing source-identified artist")
    thumb=iiif_preview(image,location)
    raw=fetch(thumb,{"iiif.wellcomecollection.org"},7_500_000)
    binary,dim=webp(raw)
    number=ROOT_ID+int(hashlib.sha256(source_id.encode()).hexdigest()[:10],16)
    uid=str(number)
    license_url=("https://creativecommons.org/publicdomain/zero/1.0/" if kind=="CC0"
                 else "https://creativecommons.org/publicdomain/mark/1.0/")
    original=f"https://wellcomecollection.org/works/{source_id}"
    row={"id":number,"museum_source":"wellcome",
      "museum_native_id":source_id,"source_identity":"wellcome:"+source_id,
      "museum_name":"Wellcome Collection, London","title":title,"artist_title":artist,
      "date_display":str(year),"artwork_type_title":"Painting",
      "is_public_domain":True,"pixel_manifest_additive":True,
      "rights_license":kind,"rights_evidence_url":f"https://api.wellcomecollection.org/catalogue/v2/images/{media_id}",
      "image_license_url":license_url,"remote_preview_url":thumb,
      "remote_full_url":thumb,"remote_museum_url":original,
      "credit_line":"Wellcome Collection; source object and individual image metadata",
      "bootstrap_asset":f"assets/museums/thumbs/wellcome_{uid}.webp",
      "image_id":str(int(hashlib.sha256(media_id.encode()).hexdigest()[:9],16)),
      "thumbnail":{"width":dim[0],"height":dim[1]},
      "rights_review_reference":REVIEW}
    proof={"source_identity":row["source_identity"],"source_image_id":media_id,
      "source_object":original,"rights_api":row["rights_evidence_url"],
      "work_creation_last_year":year,"image_license":kind,
      "preview_url":thumb,"downloaded_sha256":hashlib.sha256(raw).hexdigest(),
      "webp_sha256":hashlib.sha256(binary).hexdigest(),"webp_bytes":len(binary),
      "status":"SOURCE_IMAGE_VALIDATED"}
    return row,binary,proof

def batches(max_pages=10):
    for page in range(1,max_pages+1):
        params={"query":"painting","pageSize":"100","page":str(page),
                "include":"source.genres,source.contributors",
                "locations.license":"pdm,cc0",
                "source.production.dates.to":"1849-12-31"}
        # Image API returns work source fields in its documented source object.
        url=API+"?"+urlencode(params)
        try:
            data=json_source(url)
        except Exception as exc:
            print("WELLCOME_API_HOLD",page,type(exc).__name__,flush=True)
            return
        rows=data.get("results") or []
        if not isinstance(rows,list): raise ValueError("Invalid official image page")
        print("WELLCOME_IMAGE_SOURCE_PAGE",page,"candidates",len(rows),flush=True)
        for row in rows:
            if isinstance(row,dict): yield row
        if len(rows)<100: break

def build(root,target=80,pages=10,workers=6):
    output=root/PACK
    evidence=root/REVIEW
    if output.is_file() and evidence.is_file():
        prior=json.loads(output.read_text())
        audit=json.loads(evidence.read_text())
        hashes={x["source_identity"]:x["webp_sha256"] for x in audit.get("records",[])
                if x.get("status")=="SOURCE_IMAGE_VALIDATED"}
        if prior and len(prior)==len(hashes):
            for row in prior:
                bitmap=root/row["bootstrap_asset"]
                if not bitmap.is_file() or hashlib.sha256(bitmap.read_bytes()).hexdigest()!=hashes[row["source_identity"]]:
                    raise ValueError("Previously verified Wellcome artwork checksum mismatch")
            print("WELLCOME_ALREADY_VERIFIED",len(prior),flush=True)
            return
    candidates=list(batches(pages))
    if not candidates: raise ValueError("Wellcome returned no source candidates")
    # Avoid blindly downloading thousands of images. Preselect only items
    # already carrying explicit per-file PD/CC0, then process bounded work IDs.
    eligible=[row for row in candidates if license_of(row)[0] in {"Public Domain","CC0"}]
    eligible=eligible[:max(target*4,target+100)]
    print("WELLCOME_LICENSE_PRESELECTION",len(eligible),
          "of",len(candidates),"official_candidates",flush=True)
    accepted,proofs,assets,holds=[],[],{},[]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        future=[pool.submit(convert,row) for row in eligible]
        for task in as_completed(future):
            try:
                row,binary,proof=task.result()
                if len(accepted)>=target: continue
                if any(old["source_identity"]==row["source_identity"] for old in accepted):
                    continue
                accepted.append(row)
                proofs.append(proof)
                assets[row["bootstrap_asset"]]=binary
                print("WELLCOME_SOURCE_WEBP_VERIFIED",row["museum_native_id"],flush=True)
            except Exception as exc:
                holds.append({"type":type(exc).__name__,"detail":str(exc)[:100]})
    if not accepted:
        print("WELLCOME_HOLD_NO_FULLY_LICENSED_PAINTINGS",len(holds),flush=True)
        return
    for path,binary in assets.items():
        dest=root/path
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(binary)
    output.write_text(json.dumps(sorted(accepted,key=lambda row:row["id"]),ensure_ascii=False,indent=2)+"\n")
    evidence.parent.mkdir(parents=True,exist_ok=True)
    evidence.write_text(json.dumps({"schema":"artdrift.wellcome.official_work_media_pdm.v1",
        "date":datetime.now(timezone.utc).isoformat(),"new_museum_count":1,
        "verified_image_count":len(accepted),"records":proofs,
        "held_count":len(holds),"held_samples":holds[:50]},ensure_ascii=False,indent=2)+"\n")
    cf=root/"test/support/fasttrack_counts.dart"
    s=cf.read_text()
    for symbol in ("fastTrackWellcomeNetNewCount","fastTrackWellcomePinnedCount"):
        s,n=re.subn(rf"const int {symbol} = \d+;",f"const int {symbol} = {len(accepted)};",s)
        if n!=1: raise ValueError("Missing Wellcome count")
    cf.write_text(s)
    print("WELLCOME_APP_SOURCE_LICENSED_PAINTINGS",len(accepted),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path("."))
    p.add_argument("--target",type=int,default=80)
    p.add_argument("--pages",type=int,default=10)
    p.add_argument("--workers",type=int,default=6)
    a=p.parse_args()
    build(a.root,a.target,a.pages,a.workers)
