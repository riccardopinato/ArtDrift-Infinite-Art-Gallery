#!/usr/bin/env python3
"""Four new European institutions: official inventory + Commons real PD images.

Museum object identity was manually reconciled with each institution's own
public collection record. Commons filenames are independently resolved each
run and a per-file current PD/CC0 tag, safe source and actual decoded WebP
are compulsory. Unknown/non-PD images remain HOLD. No copyrighted text used.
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

Image.MAX_IMAGE_PIXELS=25_000_000
ImageFile.LOAD_TRUNCATED_IMAGES=False
ROOT=15_000_000_000
API="https://commons.wikimedia.org/w/api.php"
AUDIT="docs/evidence/ARTDRIFT_FOUR_EUROPEAN_MUSEUMS_RIGHTS_20261130.json"
PACK="assets/museums/catalog_fasttrack_eu_four_museums_20261130_001.json"
UA="ArtDrift-European-Museum-Official-Objects/1.0 (github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery)"

# (museum name, official accession, art title, artist, creation, artist death,
#  exact museum object URL, exact file title as published on Commons)
OBJECTS={
 "mauritshuis":(
  "Mauritshuis, The Hague","670","Girl with a Pearl Earring",
  "Johannes Vermeer","c. 1665",1675,
  "https://www.mauritshuis.nl/en/our-collection/artworks/670-girl-with-a-pearl-earring/",
  "File:Johannes Vermeer - Girl with a Pearl Earring - 670 - Mauritshuis.jpg"),
 "brera":(
  "Pinacoteca di Brera, Milan","6335","Il bacio",
  "Francesco Hayez","1859",1882,
  "https://pinacotecabrera.org/collezioni/collezione-on-line/il-bacio/",
  "File:Il Bacio di Francesco Hayez.jpg"),
 "national_gallery_london":(
  "The National Gallery, London","NG524","The Fighting Temeraire",
  "Joseph Mallord William Turner","1839",1851,
  "https://www.nationalgallery.org.uk/paintings/joseph-mallord-william-turner-the-fighting-temeraire",
  "File:Fighting Temeraire.jpg"),
 "khm_vienna":(
  "Kunsthistorisches Museum, Vienna","GG_1026","The Tower of Babel",
  "Pieter Bruegel the Elder","1563",1569,
  "https://www.khm.at/objektdb/detail/323/",
  "File:Pieter Bruegel d. Ä., Kunsthistorisches Museum Wien, Gemäldegalerie - Turmbau zu Babel - GG 1026 - Kunsthistorisches Museum.jpg"),
 "mauritshuis_goldfinch":(
  "Mauritshuis, The Hague","605","The Goldfinch",
  "Carel Fabritius","1654",1654,
  "https://www.mauritshuis.nl/en/our-collection/artworks/605-the-goldfinch",
  "File:Carel Fabritius - The Goldfinch - 605 - Mauritshuis.jpg"),
 "mauritshuis_view_delft":(
  "Mauritshuis, The Hague","92","View of Delft",
  "Johannes Vermeer","c. 1660–1661",1675,
  "https://www.mauritshuis.nl/en/our-collection/artworks/92-view-of-delft",
  "File:Johannes Vermeer - View of Delft - 92 - Mauritshuis.jpg"),
 "national_gallery_arnolfini":(
  "The National Gallery, London","NG186","The Arnolfini Portrait",
  "Jan van Eyck","1434",1441,
  "https://www.nationalgallery.org.uk/paintings/jan-van-eyck-the-arnolfini-portrait",
  "File:Van Eyck - Arnolfini Portrait.jpg"),
 "uffizi_venus":(
  "Uffizi Gallery, Florence","878","The Birth of Venus",
  "Sandro Botticelli","c. 1485",1510,
  "https://www.uffizi.it/en/artworks/birth-of-venus",
  "File:La Venere di Botticelli.jpg"),
}
OFFICIAL={
 "mauritshuis":("www.mauritshuis.nl","/en/our-collection/artworks/"),
 "brera":("pinacotecabrera.org","/collezioni/collezione-on-line/"),
 "national_gallery_london":("www.nationalgallery.org.uk","/paintings/"),
 "khm_vienna":("www.khm.at","/objektdb/detail/"),
 "mauritshuis_goldfinch":("www.mauritshuis.nl","/en/our-collection/artworks/"),
 "mauritshuis_view_delft":("www.mauritshuis.nl","/en/our-collection/artworks/"),
 "national_gallery_arnolfini":("www.nationalgallery.org.uk","/paintings/"),
 "uffizi_venus":("www.uffizi.it","/en/artworks/"),
}

def secure(url,hosts,prefix=None):
    if not isinstance(url,str): return False
    try:
        p=urlsplit(url)
        return (p.scheme=="https" and p.hostname in hosts and
                p.username is None and p.password is None and
                p.port in (None,443) and not p.fragment and
                (prefix is None or p.path.startswith(prefix)))
    except (ValueError,TypeError):
        return False

def fetch(url,limit=7_500_000):
    hosts={"commons.wikimedia.org","upload.wikimedia.org","thumb.wikimedia.org"}
    if not secure(url,hosts): raise ValueError("Untrusted Commons URL")
    req=Request(url,headers={"User-Agent":UA,"Accept":"application/json,image/jpeg,image/png,image/webp,*/*;q=.1"})
    with urlopen(req,timeout=35) as res:
        if res.status!=200 or not secure(res.geturl(),hosts):
            raise ValueError("Untrusted response or redirect")
        data=res.read(limit+1)
        if len(data)>limit: raise ValueError("Image/source byte limit")
        return data

def source_pages():
    titles=[item[-1] for item in OBJECTS.values()]
    args={"action":"query","format":"json","prop":"imageinfo",
         "titles":"|".join(titles),"iiprop":"url|extmetadata|size",
         "iiurlwidth":"480","iiextmetadatafilter":"LicenseShortName|Copyrighted"}
    data=json.loads(fetch(API+"?"+urlencode(args),3_000_000))
    if not isinstance(data,dict) or data.get("error"):
        raise ValueError("No current Commons API file proof")
    return {p.get("title"):p for p in (data.get("query") or {}).get("pages",{}).values()
            if isinstance(p,dict)}

def meta(info,key):
    obj=(info.get("extmetadata") or {}).get(key)
    return re.sub(r"<[^>]*>","",str(obj.get("value",""))).strip() if isinstance(obj,dict) else ""

def render(binary):
    with Image.open(BytesIO(binary)) as img:
        img.load()
        w,h=img.size
        if w<180 or h<180 or not 0.2<=w/h<=5 or w*h>25_000_000:
            raise ValueError("Image failed real bitmap geometry")
        img=img.convert("RGB")
        img.thumbnail((480,480),Image.Resampling.LANCZOS)
        for q in (76,68,58,50,42,34):
            stream=BytesIO()
            img.save(stream,format="WEBP",quality=q,method=5)
            raw=stream.getvalue()
            if 250<=len(raw)<=32000 and raw[:4]==b"RIFF" and raw[8:12]==b"WEBP":
                return raw,(w,h)
        raise ValueError("No 32KB verified WebP")

def convert(key,page):
    # Italy's cultural heritage Code (articles 107-108) can require commercial
    # reproduction concessions even when the underlying painting and Commons
    # bitmap are marked public-domain. Hold until museum authorization reviewed.
    if key in {"brera","uffizi_venus"}:
        raise ValueError("HOLD_ITALIAN_HERITAGE_COMMERCIAL_REUSE_PERMISSION")
    # Mauritshuis limits its own free image downloads to non-commercial reuse,
    # and the National Gallery London publishes image terms with NC restrictions.
    # Require specific independently licensed bitmap provenance before admission.
    if key.startswith("mauritshuis") or key.startswith("national_gallery"):
        raise ValueError("HOLD_MUSEUM_IMAGES_NONCOMMERCIAL_RIGHTS_REVIEW")
    museum,inventory,title,artist,date,death,official,expected=OBJECTS[key]
    host,prefix=OFFICIAL[key]
    if death>1955 or not secure(official,{host},prefix):
        raise ValueError("Official museum collection identity or copyright invalid")
    if page.get("title")!=expected or not isinstance(page.get("pageid"),int):
        raise ValueError("Commons file page ID/title mismatch")
    info=(page.get("imageinfo") or [{}])[0]
    kind=meta(info,"LicenseShortName").lower()
    cp=meta(info,"Copyrighted").lower()
    if kind not in {"public domain","cc0","cc0 1.0"} or cp not in {"false","0",""}:
        raise ValueError("Individual Commons media copyright HOLD")
    original=info.get("url")
    preview=info.get("thumburl") or original
    file_page=info.get("descriptionurl")
    if not (secure(original,{"upload.wikimedia.org"},"/wikipedia/commons/") and
        secure(preview,{"upload.wikimedia.org","thumb.wikimedia.org"},"/wikipedia/commons/") and
        secure(file_page,{"commons.wikimedia.org"},"/wiki/File:")):
        raise ValueError("Invalid source image or Commons file host")
    if urlsplit(original).path.lower().endswith((".tif",".tiff")) and not info.get("thumburl"):
        raise ValueError("Cannot decode TIFF directly")
    raw=fetch(preview)
    webp,dimensions=render(raw)
    ident=ROOT+page["pageid"]
    license_type="CC0" if kind.startswith("cc0") else "Public Domain"
    license_url=("https://creativecommons.org/publicdomain/zero/1.0/" if license_type=="CC0"
                 else "https://creativecommons.org/publicdomain/mark/1.0/")
    record={"id":ident,"museum_source":"europd",
      "museum_native_id":inventory,"source_identity":"europd:"+key+":"+inventory,
      "museum_name":museum,"title":title,"artist_title":artist,
      "date_display":date,"artwork_type_title":"Painting",
      "is_public_domain":True,"pixel_manifest_additive":True,
      "rights_license":license_type,"rights_evidence_url":file_page,
      "image_license_url":license_url,"remote_preview_url":preview,
      "remote_full_url":preview,"remote_museum_url":official,
      "credit_line":museum+"; accession "+inventory+"; Commons source bitmap",
      "bootstrap_asset":f"assets/museums/thumbs/europd_{ident}.webp",
      "image_id":str(page["pageid"]),
      "thumbnail":{"width":dimensions[0],"height":dimensions[1]},
      "rights_review_reference":AUDIT}
    proof={"museum_key":key,"museum_name":museum,"inventory":inventory,
      "official_object_url":official,"commons_page":file_page,
      "commons_file_id":page["pageid"],"commons_file_title":expected,
      "artist_death_year":death,"image_license":license_type,
      "downloaded_bitmap_sha256":hashlib.sha256(raw).hexdigest(),
      "webp_sha256":hashlib.sha256(webp).hexdigest(),
      "webp_bytes":len(webp),"status":"SOURCE_IMAGE_VALIDATED"}
    return record,webp,proof

def build(root):
    p=root/PACK
    proof_path=root/AUDIT
    old=[]
    old_evidence={}
    if p.is_file() and proof_path.is_file():
        prior=json.loads(p.read_text())
        audit=json.loads(proof_path.read_text())
        evidence={r["museum_key"]:r for r in audit.get("records",[])
                  if r.get("status")=="SOURCE_IMAGE_VALIDATED"}
        for row in prior:
            key=row["source_identity"].split(":")[1]
            proof=evidence.get(key)
            raw_file=root/row["bootstrap_asset"]
            if not proof or not raw_file.is_file() or hashlib.sha256(raw_file.read_bytes()).hexdigest()!=proof["webp_sha256"]:
                raise ValueError("Existing European museum file provenance mismatch")
            old.append(row)
            old_evidence[key]=proof
    done={x["source_identity"].split(":")[1] for x in old}
    if len(done)==len(OBJECTS):
        print("EUROPE_FOUR_MUSEUMS_ALREADY_ALL_IMPORTED",len(old),flush=True)
        return
    pages=source_pages()
    records=list(old)
    evidence=list(old_evidence.values())
    assets={}
    holds=[]
    for key,source in OBJECTS.items():
        if key in done: continue
        try:
            row,bits,proof=convert(key,pages.get(source[-1],{}))
            records.append(row)
            evidence.append(proof)
            assets[row["bootstrap_asset"]]=bits
            print("EUROPE_NEW_MUSEUM_PAINTING",key,row["museum_native_id"],len(bits),flush=True)
        except Exception as exc:
            holds.append({"museum":key,"error":type(exc).__name__,"details":str(exc)[:120]})
            print("EUROPE_MUSEUM_HOLD",key,type(exc).__name__,flush=True)
    # Persist the exact reason for every unadmitted object, even when zero
    # images qualify. A previous zero-result run silently discarded HOLD data,
    # leaving no actionable evidence in CI artifacts or the PR.
    proof_path.parent.mkdir(parents=True,exist_ok=True)
    audit_payload={"schema":"artdrift.europe.four_museum_verified.v1",
        "generated_utc":datetime.now(timezone.utc).isoformat(),
        "verified_paintings":len(records),
        "distinct_museums":len({x["museum_name"] for x in records}),
        "records":evidence,"held":holds,
        "newly_integrated_in_run":len(records)-len(old)}
    if len(old)==len(records):
        # A retry with no newly admitted paintings must not create another
        # bot commit solely because the report's timestamp changed. Preserve
        # the original immutable acquisition timestamp and the original
        # newly_integrated_in_run (which describes the acquisition run).
        # Re-write only when substantive rights/HOLD evidence changed.
        if proof_path.is_file():
            previous_audit = json.loads(proof_path.read_text(encoding="utf-8"))
            ignored = {"generated_utc", "newly_integrated_in_run"}
            def substantive(payload):
                return {k: v for k, v in payload.items() if k not in ignored}
            if substantive(previous_audit) == substantive(audit_payload):
                print("EUROPE_FOUR_MUSEUMS_ALREADY_VERIFIED_HOLD_NO_WRITE",
                      "held",len(holds),"existing",len(old),flush=True)
                return
        proof_path.write_text(json.dumps(audit_payload,ensure_ascii=False,indent=2)+"\n")
        print("EUROPE_FOUR_MUSEUMS_NO_NEW_VERIFIED_PAINTINGS",
              "held",len(holds),"existing",len(old),flush=True)
        return
    for key,bits in assets.items():
        dest=root/key
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(bits)
    p.write_text(json.dumps(sorted(records,key=lambda item:item["id"]),ensure_ascii=False,indent=2)+"\n")
    proof_path.parent.mkdir(parents=True,exist_ok=True)
    proof_path.write_text(json.dumps(audit_payload,ensure_ascii=False,indent=2)+"\n")
    cp=root/"test/support/fasttrack_counts.dart"
    text=cp.read_text()
    for symbol in ("fastTrackEuMultiNetNewCount","fastTrackEuMultiPinnedCount"):
        text,n=re.subn(rf"const int {symbol} = \d+;",f"const int {symbol} = {len(records)};",text)
        if n!=1: raise ValueError("Missing new European museum count")
    cp.write_text(text)
    print("EUROPE_FOUR_MUSEUM_APP_SOURCE_IMAGE_VERIFIED",len(records),
          "distinct_museums",len({x["museum_name"] for x in records}),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path("."))
    args=p.parse_args()
    build(args.root)
