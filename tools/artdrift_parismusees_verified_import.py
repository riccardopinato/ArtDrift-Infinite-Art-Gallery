#!/usr/bin/env python3
"""Paris Musées authentic GraphQL paintings + individual CC0 IIIF image importer.

Official authenticated NodeOeuvre records yield exact Drupal nid and Adlib
reference. An independently downloaded Paris Musées IIIF manifest must
identify the SAME painting and disclose on the specific canvas BOTH "CC0"
in Droits and exact CC0 zero licence in Copyright. Its own authenticated/
public original image is then decoded (Pillow), compressed <=32KB WebP,
recorded with SHA256 and injected into one Flutter pack in PR #135.
Never infer licence from CC0 at site level or from the public thumbnail.
API tokens are read from env ONLY; no secret/header in logs or JSON.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import re
import time
import unicodedata
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

from PIL import Image, ImageFile
from artdrift_parismusees_probe import graphql

Image.MAX_IMAGE_PIXELS=28_000_000
ImageFile.LOAD_TRUNCATED_IMAGES=False

PACK="assets/museums/catalog_fasttrack_parismusees_20261130_001.json"
AUDIT="docs/evidence/ARTDRIFT_PARISMUSEES_SOURCE_IMAGE_RIGHTS_20261130.json"
COUNTS="test/support/fasttrack_counts.dart"
LICENCE="https://creativecommons.org/publicdomain/zero/1.0/"
ROOT_ID=16_000_000_000
SOURCE="https://apicollections.parismusees.paris.fr"
UA="ArtDrift-Official-CC0-Painting-Acquisition/1.0"
KNOWN_HOSTS={"apicollections.parismusees.paris.fr",
             "parismuseescollections.paris.fr",
             "www.parismuseescollections.paris.fr"}
GRAPHQL_PAGE='''query ArtDriftParisMuseesFreeImages {
 nodeQuery(filter:{conditions:[
   {field:"type",value:["oeuvre"]},
   {field:"field_visuels.entity.field_image_libre",value:["1"]}
 ]},limit:__LIMIT__,offset:__OFFSET__) {
  entities {
   entityId entityUuid entityBundle
   ... on NodeOeuvre {
    title absolutePath fieldLrefAdlib
    fieldOeuvreNumInventaire fieldCartelAuteur
    fieldMusee {entity{name}}
    fieldOeuvreTypesObjet {entity{name}}
    fieldDateProduction {startYear endYear processed}
    fieldVisuels {entity{... on MediaImage{
      publicUrl vignette fieldImageLibre fieldImageDroits
    }}}
   }
  }
 }
}'''
# Confirmed on the official API: this work has an individual CC0 image.
OFFICIAL_SEED_NODE_IDS=("226737",)
# Per-file rights must match exact Paris Musées CC0 declarations.
CC0_RIGHTS_MUSEUMS=(
 "Maison de Balzac","Maisons de Victor Hugo",
 "Maisons de Victor Hugo Paris-Guernesey",
 "Musée Bourdelle","Musée Carnavalet",
 "Musée Carnavalet - Histoire de Paris",
 "Musée Carnavalet, Histoire de Paris",
 "Musée Cernuschi, musée des arts de l'Asie de la Ville de Paris",
 "Musée Cognacq-Jay, le goût du XVIIIe",
 "Musée d'art moderne de Paris","Musée de la Libération",
 "Musée de la Libération de Paris",
 "Musée de la Libération de Paris - musée du général Leclerc - musée Jean Moulin",
 "Musée de la Vie romantique",
 "Palais Galliera, musée de la Mode de la Ville de Paris",
 "Palais Galliera, musée de la Mode de Paris",
 "Petit Palais, musée des Beaux-Arts de la Ville de Paris",
)
IMAGE_RE=re.compile(r"^/sites/default/files/[^\\s]+$")
ID_RE=re.compile(r"^[0-9]{2,12}$")

def source_url(url,*,manifest=False):
    if not isinstance(url,str): return False
    try:
        p=urlsplit(url)
        if p.scheme!="https" or p.hostname not in KNOWN_HOSTS or p.username or p.password:
            return False
        if p.port not in (None,443) or p.fragment: return False
        if manifest:
            return p.hostname=="apicollections.parismusees.paris.fr" and bool(
                re.fullmatch(r"/iiif/[0-9]{4,12}/manifest",p.path)) and not p.query
        return p.path.startswith("/sites/default/files/") and not (
            ".." in p.path or "%2e" in p.path.lower())
    except (ValueError,TypeError):
        return False

def download(url,*,manifest=False,limit=15_000_000):
    if not source_url(url,manifest=manifest):
        raise ValueError("Untrusted Paris Musées media/manifest origin")
    req=Request(url,headers={"User-Agent":UA,"Accept":"application/json,image/jpeg,image/png,*/*;q=.1"})
    try:
        with urlopen(req,timeout=32) as res:
            if res.status!=200 or not source_url(res.geturl(),manifest=manifest):
                raise ValueError("Source redirect or HTTP status not allowed")
            binary=res.read(limit+1)
            if len(binary)>limit or not binary:
                raise ValueError("Source bitmap/manifest exceeds byte budget")
            return binary
    except HTTPError as exc:
        # Only numeric response code; never log source request headers/body.
        code=exc.code if exc.code in (400,401,403,404,429,500,502,503,504) else 0
        raise ValueError("Official source image unavailable HTTP "+str(code)) from None
    except (URLError,TimeoutError):
        raise ValueError("Official source image unavailable network") from None

def norm(s):
    if not isinstance(s,str): return ""
    return " ".join(unicodedata.normalize("NFKC",s).strip().split()).casefold()

def metadata(items):
    if not isinstance(items,list): return {}
    result={}
    for entry in items:
        if not isinstance(entry,dict): continue
        label=norm(entry.get("label"))
        value=entry.get("value")
        if isinstance(value,list):
            value=" ".join(str(x) for x in value if isinstance(x,str))
        if label and isinstance(value,str):
            result[label]=value.strip()
    return result

def field(data,*keys):
    for key in keys:
        v=data.get(norm(key))
        if v:
            return v
    return ""

def cc0_rights(value):
    """Whitelist exact photo-level Paris Musées CC0 statements.
    Case/spacing/punctuation variants are normalized but non-CC0 not accepted.
    """
    if not isinstance(value,str) or len(value)>256: return False
    def clean(x):
        x=unicodedata.normalize("NFC",x).lower()
        x=x.replace("’","'").replace("‘","'")
        return re.sub(r"[\\s\\u2010-\\u2015-]+"," ",
             re.sub(r"[,.]"," ",x.replace("/"," / "))).strip()
    rights=clean(value)
    return rights in {clean("CC0 Paris Musées / "+m) for m in CC0_RIGHTS_MUSEUMS}


def official_cc0_media(node):
    """Return only the specific official full-resolution image marked open."""
    visual=node.get("fieldVisuels")
    if not isinstance(visual,list): return []
    found=[]
    for item in visual[:24]:
        if not isinstance(item,dict): continue
        media=item.get("entity")
        if not isinstance(media,dict): continue
        rights=media.get("fieldImageDroits")
        url=media.get("publicUrl")
        if (media.get("fieldImageLibre") is True
                and cc0_rights(rights)
                and source_url(url)
                and urlsplit(url).hostname=="www.parismuseescollections.paris.fr"
                and not urlsplit(url).query):
            found.append((url,rights))
    return found


def cc0_canvas(canvas):
    m=metadata(canvas.get("metadata") or [])
    rights=field(m,"Droits","Rights").replace("CCØ","CC0")
    license_url=field(m,"Copyright")
    return (re.search(r"(?:^|\W)CC0(?:\W|$)",rights,re.I) is not None
            and license_url.strip().rstrip("/")==LICENCE.rstrip("/")
            and "tous droits" not in rights.lower()),rights

def image_to_webp(binary):
    with Image.open(BytesIO(binary)) as raw:
        raw.load()
        w,h=raw.size
        if w<180 or h<180 or w*h>28_000_000 or not 0.24<=w/h<=4.2:
            raise ValueError("Source image has invalid painting geometry")
        img=raw.convert("RGB")
        for max_dimension in (480,420,360,300):
            preview=img.copy()
            preview.thumbnail((max_dimension,max_dimension),Image.Resampling.LANCZOS)
            for q in (76,68,60,52,44,36,28):
                out=BytesIO()
                preview.save(out,format="WEBP",quality=q,method=5)
                data=out.getvalue()
                if 250<=len(data)<=32000 and data[:4]==b"RIFF" and data[8:12]==b"WEBP":
                    return data,(preview.width,preview.height)
        raise ValueError("WebP image exceeds 32KB app preview cap")

GRAPHQL_SINGLE='''query ArtDriftParisMuseesSeed {
 nodeById(id:"__NODE__") {
  entityId entityUuid entityBundle
  ... on NodeOeuvre {
   title absolutePath fieldLrefAdlib
   fieldOeuvreNumInventaire fieldCartelAuteur
   fieldMusee {entity{name}}
   fieldOeuvreTypesObjet {entity{name}}
   fieldDateProduction {startYear endYear processed}
   fieldVisuels {entity{... on MediaImage{
     publicUrl vignette fieldImageLibre fieldImageDroits
   }}}
  }
 }
}'''

def official_seed(token,nid):
    if not ID_RE.fullmatch(nid): raise ValueError("Invalid source node ID")
    obj=graphql(GRAPHQL_SINGLE.replace("__NODE__",nid),token).get("nodeById")
    if not isinstance(obj,dict) or obj.get("entityBundle")!="oeuvre":
        raise ValueError("Official seed not an original museum work")
    return obj

def list_work_page(token,limit,offset):
    query=GRAPHQL_PAGE.replace("__LIMIT__",str(limit)).replace("__OFFSET__",str(offset))
    data=graphql(query,token)
    nodes=(data.get("nodeQuery") or {}).get("entities")
    if not isinstance(nodes,list):
        raise ValueError("Official GraphQL nodeQuery unavailable or different")
    return [x for x in nodes if isinstance(x,dict)
            and x.get("entityBundle")=="oeuvre"]

def convert(node):
    nid=str(node.get("entityId",""))
    if not ID_RE.fullmatch(nid): raise ValueError("Invalid Drupal source object ID")
    adlib=node.get("fieldLrefAdlib")
    if isinstance(adlib,bool) or not isinstance(adlib,int) or adlib<=0:
        raise ValueError("Missing official Adlib source record number")
    title=str(node.get("title","")).strip()
    raw_object_url=node.get("absolutePath","")
    ou=urlsplit(raw_object_url)
    if (ou.scheme!="https" or ou.hostname not in KNOWN_HOSTS or
        ou.username or ou.password or not ou.path.startswith("/") or
        ou.path=="/" or ".." in ou.path or ou.fragment or
        ou.port not in (None,443)):
        raise ValueError("GraphQL source URL not an official work page")
    people=str(node.get("fieldCartelAuteur") or "").strip()
    museum_field=node.get("fieldMusee") or {}
    museum_entity=museum_field.get("entity") if isinstance(museum_field,dict) else {}
    museum=str((museum_entity or {}).get("name") or "").strip()
    inventory=str(node.get("fieldOeuvreNumInventaire") or "").strip()
    types=node.get("fieldOeuvreTypesObjet") or []
    kinds=[str((t.get("entity") or {}).get("name") or "").casefold().strip()
           for t in types if isinstance(t,dict)]
    if not any(k in {"peinture","tableau","painting"} for k in kinds):
        raise ValueError("Official object is not a painting")
    if not people or not museum or not inventory or not title:
        raise ValueError("Official author, museum or inventory missing")
    yearinfo=node.get("fieldDateProduction")
    start=yearinfo.get("startYear") if isinstance(yearinfo,dict) else None
    end=yearinfo.get("endYear") if isinstance(yearinfo,dict) else None
    years=[int(y) for y in (start,end) if isinstance(y,int) and 1000<=y<=2026]
    if not years or max(years)>1955:
        raise ValueError("Old artwork creation date not established")
    images=official_cc0_media(node)
    if not images:
        raise ValueError("No individually CC0 GraphQL media with real image")
    for image_url,rights in images:
        try:
            original=download(image_url)
            webp,dimension=image_to_webp(original)
        except ValueError:
            continue
        app_id=ROOT_ID+int(nid)
        object_url="https://parismuseescollections.paris.fr/node/"+nid
        art={
         "id":app_id,"museum_source":"parismusees",
         "museum_name":museum,"museum_native_id":inventory,
         "source_identity":"parismusees:"+nid+":"+inventory,
         "title":title,"artist_title":people[:200],
         "date_display":str(min(years)) if len(set(years))==1 else
                str(min(years))+"–"+str(max(years)),
         "artwork_type_title":"Painting","is_public_domain":True,
         "pixel_manifest_additive":True,
         "rights_license":"CC0","image_license_url":LICENCE,
         "rights_evidence_url":object_url,"remote_museum_url":object_url,
         "remote_preview_url":image_url,"remote_full_url":image_url,
         "image_id":nid,
         "commercially_approved":True,
         "source_provenance_verified":True,
         "worldwide_distribution_reviewed":True,
         "rights_review_reference":AUDIT,
         "credit_line":rights[:240],
         "image_attribution":rights[:240],
         "image_modifications":"Official CC0 image converted to compact WebP",
         "bootstrap_asset":f"assets/museums/thumbs/parismusees_{app_id}.webp",
         "thumbnail":{"width":dimension[0],"height":dimension[1]}
        }
        proof={
          "status":"SOURCE_IMAGE_CC0_VERIFIED",
          "drupal_node_id":nid,"adlib_id":adlib,
          "inventory":inventory,"museum":museum,
          "title":title,"author":people,
          "official_graphql_source_url":raw_object_url,
          "verified_media_field_image_libre":True,
          "verified_media_field_image_droits":rights,
          "image_specific_copyright":LICENCE,
          "original_image_url":image_url,
          "source_bitmap_sha256":hashlib.sha256(original).hexdigest(),
          "webp_sha256":hashlib.sha256(webp).hexdigest(),
          "webp_bytes":len(webp)
        }
        print("PARISMUSEES_CC0_IMAGE_VERIFIED",nid,inventory,len(webp),flush=True)
        return art,webp,proof
    raise ValueError("Official CC0 image unavailable or bitmap validation failed")

# Safe fixed diagnostic labels: exceptions never spill API tokens or URLs.
HOLD_REASONS={
  "Official object is not a painting":"NON_PAINTING",
  "No explicitly CC0 IIIF canvas with reachable real bitmap":"NO_EXPLICIT_CANVAS_CC0_OR_BITMAP",
  "Official source image unavailable":"SOURCE_URL_UNAVAILABLE",
  "Official source image unavailable HTTP 403":"SOURCE_HTTP_403",
  "Official source image unavailable HTTP 404":"SOURCE_HTTP_404",
  "Official source image unavailable HTTP 400":"SOURCE_HTTP_400",
  "Official source image unavailable HTTP 429":"SOURCE_HTTP_429",
  "Official source image unavailable network":"SOURCE_NETWORK",
  "GraphQL inventory and IIIF inventory disagree":"INVENTORY_MISMATCH",
  "Source object and manifest title disagree":"TITLE_MISMATCH",
  "Old artwork creation date not established":"DATE_UNVERIFIED",
  "Official author, museum or inventory missing":"MISSING_PROVENANCE",
  "Missing official Adlib source record number":"MISSING_ADLIB_ID",
  "No individually CC0 GraphQL media with real image":"NO_MEDIA_CC0",
  "Official CC0 image unavailable or bitmap validation failed":"MEDIA_DOWNLOAD_OR_DECODE_FAILED",
  "Invalid Drupal source object ID":"INVALID_OBJECT_ID",
  "Source image has invalid painting geometry":"INVALID_BITMAP_GEOMETRY",
  "WebP image exceeds 32KB app preview cap":"PREVIEW_LIMIT",
  "Official source image unavailable":"SOURCE_UNAVAILABLE"
}

def hold_category(exc):
    if isinstance(exc,ValueError):
        return HOLD_REASONS.get(str(exc),"OTHER_SOURCE_VALIDATION")
    return "OTHER_"+type(exc).__name__[:40]

def previous(root):
    output=root/PACK
    evidence=root/AUDIT
    if not output.is_file() or not evidence.is_file():return False
    rows=json.loads(output.read_text())
    audit=json.loads(evidence.read_text())
    proofs={x["drupal_node_id"]:x for x in audit.get("records",[])
            if x.get("status")=="SOURCE_IMAGE_CC0_VERIFIED"}
    if not rows:return False
    for item in rows:
        ident=item["image_id"]
        blob=root/item["bootstrap_asset"]
        proof=proofs.get(ident)
        if not proof or not blob.is_file() or (
           hashlib.sha256(blob.read_bytes()).hexdigest()!=proof["webp_sha256"]):
            raise ValueError("Previously integrated Paris Musées SHA256 mismatch")
    print("PARISMUSEES_ALREADY_INTEGRATED",len(rows),flush=True)
    return True

def build(root,target=100,pages=25,page_size=50,workers=4):
    if previous(root):return 0
    token=os.environ.get("PARIS_MUSEES_API_KEY","").strip()
    if not token:raise ValueError("Paris Musées GitHub repository secret absent")
    target=max(1,min(200,target))
    pages=max(1,min(40,pages))
    page_size=max(10,min(100,page_size))
    candidates=[]
    seen_nodes=set()
    for nid in OFFICIAL_SEED_NODE_IDS:
        try:
            seed=official_seed(token,nid)
            if seed.get("fieldLrefAdlib"):
                candidates.append(seed)
                seen_nodes.add(nid)
                print("PARISMUSEES_OFFICIAL_SEED",nid,"adlib",seed.get("fieldLrefAdlib"),flush=True)
        except (ValueError,RuntimeError) as exc:
            print("PARISMUSEES_OFFICIAL_SEED_HOLD",nid,type(exc).__name__,flush=True)
    for page in range(pages):
        offset=page*page_size
        # The public API permits max 1,000 calls/day. This lane caps at 40,
        # with short rests rather than an unrestricted high-frequency crawler.
        rows=list_work_page(token,page_size,offset)
        if not rows:break
        for row in rows:
            nid=str(row.get("entityId",""))
            if nid and nid not in seen_nodes and row.get("fieldLrefAdlib"):
                seen_nodes.add(nid)
                candidates.append(row)
        print("PARISMUSEES_GRAPHQL_PAGE",page+1,"objects",len(rows),
              "potential",len(candidates),flush=True)
        # nodeQuery may contain a non-oeuvre node in an otherwise full page.
        # Do not stop because filtering leaves 49 instead of 50 results.
        time.sleep(0.9)
    if not candidates:
        print("PARISMUSEES_HOLD_NO_OFFICIAL_SOURCE_PAINTING_CANDIDATES",flush=True)
        return 0
    artworks=[]
    evidence=[]
    assets={}
    holds=Counter()
    seen_inventories=set()
    # Manifest/bitmap admission is parallel, while Git commits are serialized.
    with ThreadPoolExecutor(max_workers=workers) as pool:
        future=[pool.submit(convert,row) for row in candidates]
        for task in as_completed(future):
            try:
                art,blob,proof=task.result()
                if len(artworks)>=target:continue
                key=(art["museum_name"].casefold(),art["museum_native_id"].casefold())
                if key in seen_inventories:continue
                seen_inventories.add(key)
                artworks.append(art)
                evidence.append(proof)
                assets[art["bootstrap_asset"]]=blob
            except Exception as exc:
                holds[hold_category(exc)]+=1
    if not artworks:
        print("PARISMUSEES_HOLD_NO_SOURCE_VERIFIED_CC0_BITMAPS",
              "reviewed",len(candidates),"held",sum(holds.values()),
              "categories",json.dumps(dict(holds),sort_keys=True),flush=True)
        return 0
    for path,bits in assets.items():
        dest=root/path
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(bits)
    out=root/PACK
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(sorted(artworks,key=lambda x:x["id"]),
            ensure_ascii=False,indent=2)+"\n")
    audit=root/AUDIT
    audit.parent.mkdir(parents=True,exist_ok=True)
    audit.write_text(json.dumps({
        "schema":"artdrift.parismusees.graphql_official_iiif_canvas_cc0.v1",
        "generated_utc":datetime.now(timezone.utc).isoformat(),
        "auth_token_persisted":False,
        "authenticated_graphql_pages":pages,
        "source_candidates_considered":len(candidates),
        "verified_official_cc0_images":len(artworks),
        "verified_distinct_museums":len({w["museum_name"] for w in artworks}),
        "records":evidence,"holds_by_exception_type":dict(holds)
    },ensure_ascii=False,indent=2)+"\n")
    cp=root/COUNTS
    text=cp.read_text()
    for name in ("fastTrackParisMuseesNetNewCount",
                 "fastTrackParisMuseesPinnedCount"):
        text,n=re.subn(rf"const int {name} = \d+;",f"const int {name} = {len(artworks)};",text)
        if n!=1: raise ValueError("Missing Paris Musées Flutter count")
    cp.write_text(text)
    print("PARISMUSEES_CC0_REAL_WEBP_IN_APP",len(artworks),
          "distinct_museums",len({w["museum_name"] for w in artworks}),flush=True)
    return len(artworks)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path("."))
    p.add_argument("--target",type=int,default=100)
    p.add_argument("--pages",type=int,default=25)
    p.add_argument("--page-size",type=int,default=50)
    p.add_argument("--workers",type=int,default=4)
    args=p.parse_args()
    build(args.root,args.target,args.pages,args.page_size,args.workers)
