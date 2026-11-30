#!/usr/bin/env python3
"""Belvedere Vienna: independently identified early-1900s Klimt paintings.

Exact accession from the Belvedere's own catalogue + live individual Commons
file PD license + real decoded bitmap are required. No generic Commons category
can certify collection identity; unknown provenance or file license stays HOLD.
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
ROOT_ID = 13_000_000_000
UA = "ArtDrift-Belvedere-SourceVerified/1.0 (github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery)"
API = "https://commons.wikimedia.org/w/api.php"
LICENSE = "https://creativecommons.org/publicdomain/mark/1.0/"
REVIEW = "docs/evidence/ARTDRIFT_BELVEDERE_SOURCE_IMAGE_RIGHTS_20261130.json"

# Museum's published collection identity and inventory manually cross-checked.
# Commons filename remains an independently checked *file* source.
OBJECTS = {
  "File:Klimt - Der Kuss.jpeg": ("912", "The Kiss (Lovers)", "Gustav Klimt",
     "1907–1909", 1918, "https://sammlung.belvedere.at/objects/6678/der-kuss-liebespaar"),
  "File:Gustav Klimt - Dame am Kamin - 5434 - Österreichische Galerie Belvedere.jpg":
     ("5434", "Dusk (Lady at the Fireplace)", "Gustav Klimt",
      "1897–1898", 1918, "https://sammlung.belvedere.at/objects/4185/dammerung-dame-am-kamin"),
  "File:Adam and Eve Gustav Klimt.jpg":
     ("4402", "Adam and Eve", "Gustav Klimt",
      "1916–1918", 1918, "https://sammlung.belvedere.at/objects/3196/adam-und-eva"),
  "File:Gustav Klimt - Sonnenblume - 10500 - Österreichische Galerie Belvedere.jpg":
     ("10500", "Sunflower", "Gustav Klimt",
      "1907–1908", 1918, "https://sammlung.belvedere.at/objects/21865/sonnenblume"),
}

def secure(url,hosts,prefix=None):
    if not isinstance(url,str): return False
    try:
        p=urlsplit(url)
        return p.scheme=="https" and p.hostname in hosts and not p.username and not p.password and p.port in (None,443) and not p.fragment and (prefix is None or p.path.startswith(prefix))
    except (TypeError,ValueError):
        return False

def fetch(url,limit=7_500_000):
    if not secure(url,{"commons.wikimedia.org","upload.wikimedia.org","thumb.wikimedia.org"}):
        raise ValueError("Untrusted Commons URL")
    req=Request(url,headers={"User-Agent":UA,"Accept":"application/json,image/jpeg,image/png,image/webp,*/*;q=.1"})
    with urlopen(req,timeout=32) as res:
        if res.status!=200 or not secure(res.geturl(),{"commons.wikimedia.org","upload.wikimedia.org","thumb.wikimedia.org"}):
            raise ValueError("Invalid source redirect")
        data=res.read(limit+1)
        if len(data)>limit: raise ValueError("Unbounded source response")
        return data

def lookup():
    params={"action":"query","format":"json","prop":"imageinfo",
      "titles":"|".join(OBJECTS),"iiprop":"url|extmetadata|size",
      "iiurlwidth":"480","iiextmetadatafilter":"LicenseShortName|Copyrighted"}
    data=json.loads(fetch(API+"?"+urlencode(params),3_000_000))
    if not isinstance(data,dict) or data.get("error"):
        raise ValueError("Commons imageinfo failed")
    return {(page.get("title")):page for page in ((data.get("query") or {}).get("pages") or {}).values() if isinstance(page,dict)}

def meta(info,key):
    item=(info.get("extmetadata") or {}).get(key)
    return re.sub(r"<[^>]*>","",str(item.get("value",""))).strip() if isinstance(item,dict) else ""

def render(data):
    with Image.open(BytesIO(data)) as img:
        img.load()
        w,h=img.size
        if w<140 or h<140 or w*h>25_000_000 or not 0.2<=w/h<=5:
            raise ValueError("Image geometry not a verified painting")
        canvas=img.convert("RGB")
        canvas.thumbnail((480,480),Image.Resampling.LANCZOS)
        for q in (76,68,58,50,42,34):
            out=BytesIO()
            canvas.save(out,format="WEBP",quality=q,method=5)
            raw=out.getvalue()
            if 250<=len(raw)<=32000 and raw[:4]==b"RIFF" and raw[8:12]==b"WEBP":
                return raw,(w,h)
        raise ValueError("Could not encode small real WebP")

def convert(title,page):
    accession,name,artist,date,death,official=OBJECTS[title]
    if death>1955 or not secure(official,{"sammlung.belvedere.at"},"/objects/"):
        raise ValueError("Unverified underlying object")
    if page.get("title")!=title or not isinstance(page.get("pageid"),int):
        raise ValueError("Wrong Commons file identity")
    info=(page.get("imageinfo") or [{}])[0]
    lic=meta(info,"LicenseShortName").lower()
    cp=meta(info,"Copyrighted").lower()
    if lic!="public domain" or cp not in {"false","0",""}:
        raise ValueError("Commons image file is not PD")
    original=info.get("url")
    preview=info.get("thumburl") or original
    pageurl=info.get("descriptionurl")
    if not (secure(original,{"upload.wikimedia.org"},"/wikipedia/commons/") and
        secure(preview,{"upload.wikimedia.org","thumb.wikimedia.org"},"/wikipedia/commons/") and
        secure(pageurl,{"commons.wikimedia.org"},"/wiki/File:")):
        raise ValueError("Commons media host or license URI mismatch")
    if urlsplit(original).path.lower().endswith((".tif",".tiff")) and not info.get("thumburl"):
        raise ValueError("No TIFF preview")
    raw=fetch(preview)
    webp,dim=render(raw)
    fileid=page["pageid"]
    ident=ROOT_ID+fileid
    key="belvedere:"+accession
    path=f"assets/museums/thumbs/belvedere_{ident}.webp"
    record={"id":ident,"museum_source":"belvedere","museum_native_id":accession,
      "source_identity":key,"museum_name":"Belvedere, Vienna",
      "title":name,"artist_title":artist,"date_display":date,
      "artwork_type_title":"Painting","is_public_domain":True,
      "pixel_manifest_additive":True,"rights_license":"Public Domain",
      "rights_evidence_url":pageurl,"image_license_url":LICENSE,
      "remote_preview_url":preview,"remote_full_url":preview,
      "remote_museum_url":official,"credit_line":f"Belvedere Vienna, inventory {accession}; media via Commons",
      "bootstrap_asset":path,"image_id":str(fileid),
      "thumbnail":{"width":dim[0],"height":dim[1]},
      "rights_review_reference":REVIEW}
    proof={"source_identity":key,"official_inventory":accession,
      "official_object_url":official,"artist_death_year":death,
      "commons_file_title":title,"commons_file_id":fileid,
      "commons_license":meta(info,"LicenseShortName"),
      "commons_file_page":pageurl,"webp_sha256":hashlib.sha256(webp).hexdigest(),
      "original_image_sha256":hashlib.sha256(raw).hexdigest(),
      "webp_bytes":len(webp),"status":"SOURCE_IMAGE_VALIDATED"}
    return record,webp,proof

def build(root):
    # An existing verified WebP must never disappear because Commons is down,
    # its transient thumbnail endpoint fails, or a new candidate stays HOLD.
    packed=root/"assets/museums/catalog_fasttrack_belvedere_20261130_001.json"
    proof_path=root/REVIEW
    older=[]
    old_evidence={}
    if packed.is_file() and proof_path.is_file():
        prior=json.loads(packed.read_text())
        audit=json.loads(proof_path.read_text())
        verified={x.get("source_identity"):x for x in audit.get("records",[])
                  if x.get("status")=="SOURCE_IMAGE_VALIDATED"}
        for row in prior:
            source=row["source_identity"]
            doc=verified.get(source)
            bitmap=root/row["bootstrap_asset"]
            if not doc or not bitmap.is_file() or (
              hashlib.sha256(bitmap.read_bytes()).hexdigest()!=doc["webp_sha256"]):
                raise ValueError("Existing verified Belvedere image audit/hash mismatch")
            if row["museum_source"]!="belvedere" or row["museum_native_id"] not in (
              x[0] for x in OBJECTS.values()):
                raise ValueError("Unknown existing Belvedere source identity")
            older.append(row)
            old_evidence[source]=doc
    # Nothing to rediscover if all named objects already have real image bytes.
    if len(older)==len(OBJECTS) and older:
        print("BELVEDERE_ALL_SOURCES_ALREADY_VERIFIED_NOOP",len(older),flush=True)
        return
    pages=lookup()
    records=list(older)
    proofs=list(old_evidence.values())
    assets={}
    holds=[]
    existing_ids={x["source_identity"] for x in older}
    for title,details in OBJECTS.items():
        accession=details[0]
        if "belvedere:"+accession in existing_ids: continue
        try:
            row,bits,proof=convert(title,pages.get(title,{}))
            if row["source_identity"] in existing_ids:
                raise ValueError("Duplicate museum accession")
            existing_ids.add(row["source_identity"])
            records.append(row)
            proofs.append(proof)
            assets[row["bootstrap_asset"]]=bits
            print("BELVEDERE_VERIFIED",row["museum_native_id"],len(bits),flush=True)
        except Exception as exc:
            holds.append({"file_title":title,"reason":type(exc).__name__,"detail":str(exc)[:120]})
            print("BELVEDERE_HOLD",title,type(exc).__name__,flush=True)
    if not records: raise ValueError("NO_BELVEDERE_LICENSED_REAL_IMAGES")
    if len(records)==len(older):
        print("BELVEDERE_NO_NEW_VERIFIED_PAINTINGS",len(older),"HOLD",len(holds),flush=True)
        return
    for path,bits in assets.items():
        dest=root/path
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(bits)
    packed.write_text(json.dumps(sorted(records,key=lambda r:r["id"]),ensure_ascii=False,indent=2)+"\n")
    proof_path.parent.mkdir(parents=True,exist_ok=True)
    proof_path.write_text(json.dumps({"schema":"artdrift.belvedere.official_accession_commons_images.v1",
        "checked_utc":datetime.now(timezone.utc).isoformat(),
        "verified_image_count":len(records),"verified_new_museums":1,
        "records":proofs,"held":holds},ensure_ascii=False,indent=2)+"\n")
    cp=root/"test/support/fasttrack_counts.dart"
    txt=cp.read_text()
    for symbol in ("fastTrackBelvedereNetNewCount","fastTrackBelvedereNewPinnedCount"):
        txt,n=re.subn(rf"const int {symbol} = \\d+;",f"const int {symbol} = {len(records)};",txt)
        if n!=1: raise ValueError("Missing Belvedere count")
    cp.write_text(txt)
    print("BELVEDERE_APP_SOURCE_REAL_IMAGES",len(records),"HOLD",len(holds),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path("."))
    args=p.parse_args()
    build(args.root)
