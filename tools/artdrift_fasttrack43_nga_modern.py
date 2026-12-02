#!/usr/bin/env python3
"""NGA official Open Access modern paintings: CC0 CSV joins and real WebP pixels.
Art-only incremental lane. Pinned official opendata SHA, explicit per-image
openaccess=1; original underlying artists' verified recorded death <=1955.
No Walt/Cleveland/Paris and no auto-release without tests. Not Qwen inference.
"""
from __future__ import annotations
import argparse,csv,hashlib,io,json,re,shutil,tempfile
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request,urlopen
from PIL import Image
from artdrift_fasttrack43_walters_wave2 import webp_photo
from artdrift_fasttrack43_color_massive import inventory,pixel_score,semantic

SOURCE_COMMIT="c9bedb4c3d639ac12bd0aeeb8a510e9295ee69fd"
OPENDATA="https://github.com/NationalGalleryOfArt/opendata/tree/"+SOURCE_COMMIT+"/data"
POLICY="https://www.nga.gov/artworks/free-images-and-open-access"
CC0="https://creativecommons.org/publicdomain/zero/1.0/"
PACK="catalog_fasttrack_modern_nga_20261202.json"
AUDIT="ARTDRIFT_FT43_NGA_MODERN_20261202.json"
ARTIST_SAFETY_YEAR=1955
BASE_ID=18_000_000_000
IMAGE_HOSTS={"api.nga.gov","media.nga.gov"}
CSV_LIMITS={"constituents.csv":12_000_000,"objects_constituents.csv":65_000_000,
            "objects.csv":120_000_000,"published_images.csv":150_000_000}
SUBJECTS=re.compile(r"landscape|garden|flower|still life|seascape|harbo[u]?r|coast|river|mountain|forest|village|view of|birds|sea|water|trees|winter|summer|spring|autumn|orchard",re.I)
PORTRAIT=re.compile(r"portrait|madonna|saint|virgin|self-portrait|woman in black",re.I)
def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok,code):
    if not ok:raise ValueError(code)
def get(r,k):
    return next((str(v or "").strip() for key,v in r.items() if key and key.casefold()==k.casefold()),"")
def num(x):
    return int(x) if re.fullmatch(r"[0-9]{1,10}",str(x).strip()) else None
def official_iiif(base):
    p=urlsplit(str(base or ""))
    require(p.scheme=="https" and p.hostname in IMAGE_HOSTS and
            not p.username and not p.password and p.port in (None,443) and
            not p.query and not p.fragment,"NGA_MEDIA_ORIGIN_UNTRUSTED")
    require(bool(re.fullmatch(r"/iiif/[0-9a-fA-F-]{32,40}/?",p.path)),
            "NGA_IIIF_BASE_UNTRUSTED")
    return base.rstrip("/")+"/full/!480,480/0/default.jpg"
def fetch_csv(name,out):
    require(name in CSV_LIMITS,"UNAPPROVED_SOURCE_FILE")
    url="https://raw.githubusercontent.com/NationalGalleryOfArt/opendata/"+SOURCE_COMMIT+"/data/"+name
    req=Request(url,headers={"User-Agent":"ArtDrift-NGA-Modern-Official-CSV/1.0"})
    limit=CSV_LIMITS[name]
    h=hashlib.sha256();size=0
    with urlopen(req,timeout=45) as response:
        redir=urlsplit(response.geturl())
        require(response.status==200 and redir.scheme=="https" and
                redir.hostname=="raw.githubusercontent.com" and
                redir.path.endswith("/"+SOURCE_COMMIT+"/data/"+name),
                "UNAPPROVED_OFFICIAL_GIT_REDIRECT")
        with out.open("wb") as file:
            while True:
                block=response.read(65536)
                if not block:break
                size+=len(block)
                require(size<=limit,"SOURCE_CSV_TOO_LARGE")
                h.update(block);file.write(block)
    require(size>100,"SOURCE_CSV_EMPTY")
    return {"source_uri":url,"sha256":h.hexdigest(),"bytes":size}
def rows(path):
    with path.open("r",encoding="utf-8-sig",newline="") as f:
        yield from csv.DictReader(f)
def modern_date(r):
    a=num(get(r,"beginYear"));b=num(get(r,"endYear"))
    date=get(r,"displayDate")
    # NGA warns that begin/end year may default to artist's lifespan.
    # Require an explicit four-digit date in the human-readable display.
    years=[int(y) for y in re.findall(r"(?<!\d)(?:18|19)\d{2}(?!\d)",date)]
    if not a or not b or not years or not 1870<=a<=b<=1955:return None
    if not all(1870<=y<=1955 for y in years):return None
    return b
def select_records(data,known):
    stats=Counter()
    people={}
    for r in rows(data/"constituents.csv"):
        key=num(get(r,"constituentID"));end=num(get(r,"endYear"))
        start=num(get(r,"beginYear"))
        if key and end and start and 1700<=start<=end<=ARTIST_SAFETY_YEAR:
            name=get(r,"forwardDisplayName") or get(r,"preferredDisplayName")
            if name:people[key]={"name":name,"birth":start,"death":end}
    artworks={}
    for r in rows(data/"objects.csv"):
        ident=num(get(r,"objectID"))
        if not ident or get(r,"classification").casefold() not in ("painting","paintings"):
            continue
        if not modern_date(r):continue
        if get(r,"accessioned")!="1" or not get(r,"accessionNum") or not get(r,"title"):
            continue
        artworks[ident]=r
    memberships=defaultdict(list)
    for r in rows(data/"objects_constituents.csv"):
        native=num(get(r,"objectID"))
        if native not in artworks or get(r,"roleType").casefold()!="artist":continue
        contributor=num(get(r,"constituentID"))
        memberships[native].append(contributor)
    permitted={}
    for ident,row in artworks.items():
        ids=memberships.get(ident,[])
        if not ids or any(i not in people for i in ids):
            stats["artist_rights_unverified"]+=1;continue
        # Apply permission per contributor; a joint painting requires all.
        names=[people[i]["name"] for i in ids]
        if len(set(names))>3:continue
        artist=get(row,"attribution") or " / ".join(names)
        if not artist.strip():continue
        permitted[ident]=(row,artist,[people[i] for i in ids])
    images={}
    for r in rows(data/"published_images.csv"):
        if get(r,"openaccess")!="1":continue
        if get(r,"viewtype").casefold()!="primary":continue
        ident=num(get(r,"depictstmsobjectid"))
        if ident not in permitted or ident in images:continue
        try:url=official_iiif(get(r,"iiifURL"))
        except (ValueError,TypeError):stats["invalid_official_iiif"]+=1;continue
        uuid=get(r,"uuid").lower()
        if not re.fullmatch(r"[0-9a-f]{8}-[0-9a-f-]{27,32}",uuid) or uuid not in url.lower():
            stats["uuid_image_mismatch"]+=1;continue
        images[ident]=(r,url)
    eligible=[]
    native,identifiers,urls,labels,hashes=known
    for ident,(obj,author,creators) in permitted.items():
        if ident not in images:continue
        r,url=images[ident]
        title=get(obj,"title").replace("_","").strip()
        key=("ngamodern",str(ident));label=semantic({"artist_title":author,"title":title})
        if (key in native or ("nga",str(ident)) in native or
                BASE_ID+ident in identifiers or url in urls or label in labels):
            stats["source_duplicate"]+=1;continue
        date=get(obj,"displayDate");year=modern_date(obj)
        if not year:continue
        priority=2*bool(SUBJECTS.search(title))-bool(PORTRAIT.search(title))
        # Historical accession+NGA source identity, not Wikimedia category.
        eligible.append((priority,year,ident,obj,author,creators,r,url))
    eligible.sort(key=lambda t:(-t[0],-t[1],t[2]))
    stats["openaccess_modern_eligible"]=len(eligible)
    return eligible,dict(stats)
def get_image(url):
    require(official_iiif(url.split("/full/")[0])==url,"INVALID_IIIF_IMAGE_PATH")
    req=Request(url,headers={"User-Agent":"ArtDrift-Modern-NGA-OpenAccess/1.0",
                              "Accept":"image/jpeg"})
    with urlopen(req,timeout=22) as response:
        p=urlsplit(response.geturl())
        require(response.status==200 and p.scheme=="https" and
                p.hostname in IMAGE_HOSTS and not p.username and not p.password and
                p.port in (None,443) and p.path.startswith("/iiif/"),
                "UNAPPROVED_IMAGE_REDIRECT")
        raw=response.read(12_000_001)
    require(250<len(raw)<=12_000_000,"INVALID_IMAGE_DOWNLOAD_SIZE")
    return raw
NGA_MEDIA_RIGHTS_HOLD_IDS = frozenset({'46631', '46615', '46616', '76206', '52350', '195681', '57652'})
NGA_MEDIA_RIGHTS_HOLD_SLUGS = {'46631': 'nude-seated', '46615': 'judgment-paris', '46616': 'still-life', '76206': 'two-girls-under-umbrella', '52350': 'ailsa-mellon-bruce', '195681': 'life-east-side', '57652': 'requisition'}
# Canonical paths independently identified from the NGA's artwork pages.
NGA_VERIFIED_CANONICAL_SLUGS = {
    "157928":"village-sea-brittany",
    "164923":"still-life-oranges-and-lemons-blue-gloves",
    "46573":"woman-sunflower",
    "130841":"still-life-bottles-and-fruit",
    "54131":"murnau",
    "71239":"visit-couple-and-newcomer",
    "3238":"sketch-woman",
    "46542":"corner-moulin-de-la-galette",
    "46622":"basket-flowers",
    "46627":"olive-orchard",
    "52397":"political-drama",
    "56662":"baby-cradle",
    "61370":"landscape-le-pouldu",
    "71556":"large-vase-flowers",
    "72165":"chaperone",
    "92988":"nude",
    "108617":"bathers",
    "195704":"safe-money",
}

def acquire(root,out,target=150,lookahead=320,workers=8):
    require(1<=target<=200 and target<=lookahead<=480 and 1<=workers<=8,
            "UNBOUNDED_BATCH")
    root,out=Path(root),Path(out);out.mkdir(parents=True,exist_ok=True)
    (out/"thumbs").mkdir(exist_ok=True)
    current=root/"assets/museums"/PACK
    require(current.is_file() and json.loads(current.read_text())==[],
            "NONEMPTY_OR_MISSING_NEW_PACK")
    existing=inventory(root)
    with tempfile.TemporaryDirectory() as td:
        folder=Path(td);source={}
        for name in CSV_LIMITS:
            source[name]=fetch_csv(name,folder/name)
            print("NGA_PINNED_OFFICIAL_CSV",name,source[name]["bytes"],flush=True)
        eligible,scan=select_records(folder,existing)
    print("NGA_MODERN_ELIGIBLE",scan,flush=True)
    require(eligible,"NO_NGA_PD_MODERN_CANDIDATES")
    # Round robin artists/eras before downloading so a dominant painter cannot
    # occupy the first 300 image requests and crowd out modern movements.
    pool=[];author=Counter();decade=Counter()
    for item in eligible:
        a=item[4].casefold();d=item[1]//10
        if author[a]>=20 or decade[d]>=85:continue
        pool.append(item);author[a]+=1;decade[d]+=1
        if len(pool)>=lookahead:break
    def one(candidate):
        priority,year,ident,obj,artist,creators,image,url=candidate
        try:
            original=get_image(url)
            blob,proof=webp_photo(original)
            require(proof["thumbnail_sha256"] not in existing[4],
                    "DUPLICATE_EXISTING_BITMAP")
            return candidate,blob,{**proof,**pixel_score(blob)}
        except Exception as e:
            return type(e).__name__+":"+str(e)[:75]
    with ThreadPoolExecutor(max_workers=workers) as executor:
        output=list(executor.map(one,pool))
    accepted=[];audit=[];holds=Counter();used_hash=set(existing[4])
    used_artist=Counter();hues=Counter();used_urls=set(existing[2]);labels=set(existing[3])
    pending=[v for v in output if not isinstance(v,str)]
    for v in output:
        if isinstance(v,str):holds[v]+=1
    # Balance real decoded HSV hue bins, artist, and source-date cohorts;
    # never recolor an artist's original image.
    while pending and len(accepted)<target:
        pending.sort(key=lambda v:(
          -(v[2]["score"]+8*v[0][0]-2*hues[v[2]["dominant_hue"]]
            -4*used_artist[v[0][4].casefold()]),v[0][2]))
        (priority,year,ident,obj,artist,creators,img,url),blob,ev=pending.pop(0)
        digest=ev["thumbnail_sha256"];label=semantic({"artist_title":artist,"title":get(obj,"title")})
        if (digest in used_hash or url in used_urls or label in labels or
                used_artist[artist.casefold()]>=8):
            holds["duplicate_or_artist_cap"]+=1;continue
        native=str(ident);uuid=get(img,"uuid").lower()
        mid=BASE_ID+ident
        path="assets/museums/thumbs/ngamodern_"+str(mid)+".webp"
        row={"id":mid,"museum_source":"ngamodern","museum_name":"National Gallery of Art, Washington",
             "museum_native_id":native,"source_identity":"ngamodern:"+native,
             "image_id":uuid,"title":get(obj,"title").strip(),"artist_title":artist,
             "date_display":get(obj,"displayDate"),"medium_display":get(obj,"medium"),
             "credit_line":get(obj,"creditLine") or "National Gallery of Art, Washington",
             "artwork_type_title":"Painting","is_public_domain":True,
             "pixel_manifest_additive":True,"rights_license":"CC0",
             "image_license_url":CC0,"rights_evidence_url":POLICY,
             "remote_museum_url":"https://www.nga.gov/artworks/"+native+
                 ("-"+NGA_VERIFIED_CANONICAL_SLUGS[native]
                  if native in NGA_VERIFIED_CANONICAL_SLUGS else ""),
             "remote_preview_url":url,"remote_full_url":url.replace("!480,480","!1200,1200"),
             "commercially_approved":native not in NGA_MEDIA_RIGHTS_HOLD_IDS,
             "source_provenance_verified":True,
             "worldwide_distribution_reviewed":native not in NGA_MEDIA_RIGHTS_HOLD_IDS,
             "rights_review_reference":"docs/evidence/"+AUDIT,
             "image_creator":"National Gallery of Art, Washington",
             "image_attribution":artist+" — "+get(obj,"title")+" — National Gallery of Art (CC0)",
             "image_modifications":"Official IIIF JPEG converted to compact WebP",
             "bootstrap_asset":path,
             "thumbnail":{"width":ev["source_dimensions"][0],"height":ev["source_dimensions"][1]}}
        if native in NGA_MEDIA_RIGHTS_HOLD_IDS:
            row["rights_hold_reason"]="NGA_OFFICIAL_OBJECT_PAGE_MEDIA_UNAVAILABLE_IN_2026_SOURCE_SNAPSHOT"
            row["remote_museum_url"]="https://www.nga.gov/artworks/"+native+"-"+NGA_MEDIA_RIGHTS_HOLD_SLUGS[native]
            row["bootstrap_asset"]=""  # Evidence-only: not an app-distributed image.
        else:
            (out/"thumbs"/Path(path).name).write_bytes(blob)
        proof=dict(ev,source_identity=row["source_identity"],nga_native_id=native,
                   image_uuid=uuid,official_accession=get(obj,"accessionNum"),
                   official_image_url=url,official_iiif_base=get(img,"iiifURL"),
                   openaccess_flag=get(img,"openaccess"),
                   viewtype=get(img,"viewtype"),artist_lifespans=creators,
                   object_metadata_sha256=sha(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()),
                   image_metadata_sha256=sha(json.dumps(img,sort_keys=True,ensure_ascii=False).encode()))
        accepted.append(row);audit.append(proof)
        used_hash.add(digest);used_urls.add(url);labels.add(label)
        used_artist[artist.casefold()]+=1;hues[ev["dominant_hue"]]+=1
    report={"schema":"artdrift.ft43.nga_openaccess_modern_v1",
            "created_utc":datetime.now(timezone.utc).isoformat(),
            "official_dataset_commit":SOURCE_COMMIT,"official_opendata":OPENDATA,
            "source_csv":source,"rights_policy_url":POLICY,
            "requested":target,"lookahead":lookahead,"downloaded":len(pending)+len(audit),
            "candidate_count":len(eligible),"admitted":len(accepted),"held":dict(holds),
            "new_museums":0 if len(accepted)==0 else 1,
            "bytes":sum(p["thumbnail_bytes"] for p in audit),
            "exact_natives_unique":len({r["museum_native_id"] for r in accepted})==len(accepted),
            "per_image_openaccess_1":True,"other_museums_unchanged":True,
            "image_evidence":audit}
    (out/PACK).write_text(json.dumps(accepted,indent=2,ensure_ascii=False)+"\n")
    (out/AUDIT).write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    print("NGA_MODERN_REAL_CC0_IMPORT",json.dumps({"new":len(accepted),"source_eligible":len(eligible),
       "images_attempted":len(output),"bytes":report["bytes"],"held":len(output)-len(audit)},
       ensure_ascii=False),flush=True)
    require(accepted,"NO_OPENACCESS_NGA_IMAGE_SUCCEEDED")
    return report
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--root",type=Path,default=Path("."))
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--target",type=int,default=150)
    p.add_argument("--lookahead",type=int,default=320)
    p.add_argument("--workers",type=int,default=8)
    a=p.parse_args();acquire(a.root,a.out,a.target,a.lookahead,a.workers)
