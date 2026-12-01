#!/usr/bin/env python3
"""Nationalmuseum Stockholm: import only museum-ID-matched public-domain paintings.

The museum's own CC0 LIDO record (pinned NationalmuseumSWE repo commit) and the
museum-contributed Commons file's independent Public Domain/CC0 image rights
MUST agree on an exact, decimal museum-native record ID. The TIFF source is
never bundled. Genuine 480px bytes decoded as real image, converted to WebP,
stored with SHA256. No claims of metadata-only files, paid images, image
mirrors, guessed IDs, or rewritten museum prose. Source windows capped to 100.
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
import tarfile
import time
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

from PIL import Image
from artdrift_nationalmuseum_source_probe import (
    SHA, ROOT, get as museum_source_bytes, local
)

Image.MAX_IMAGE_PIXELS = 26_000_000
UA = "ArtDrift-Nationalmuseum-Paintings/1.0 (github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery)"
API = "https://commons.wikimedia.org/w/api.php"
COMMONS_CATEGORY = "Category:Images from the Nationalmuseum Stockholm"
MUSEUM = "Nationalmuseum, Stockholm"
POLICY = "https://www.nationalmuseum.se/en/explore-art-and-design/images"
ARCHIVE = "valid_items_transform_1677.tgz"
PDM = "http://creativecommons.org/publicdomain/mark/1.0/"
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
NS = {"l": "http://www.lido-schema.org"}
ROOT_ID = 10_000_000_000
FILE_ID = re.compile(r" - Nationalmuseum - ([1-9][0-9]{1,8})[.](?:tif|tiff|jpg|jpeg|png)$", re.I)


def clean(text, maximum=400):
    return re.sub(r"\\s+", " ", str(text or "").strip())[:maximum]


def safe(url, host):
    try:
        p = urlsplit(url)
        return (p.scheme == "https" and p.hostname == host and
                p.username is None and p.password is None and
                p.port in (None, 443) and not p.fragment)
    except (ValueError,TypeError):
        return False


def source_records(blob):
    """Museum identity and resource rights from primary XML, never Commons titles."""
    output = {}
    with tarfile.open(fileobj=BytesIO(blob), mode="r:gz") as tar:
        seen_bytes = 0
        for member in tar:
            if not member.isfile() or not member.name.endswith(".xml"):
                continue
            if (member.name.startswith("/") or ".." in member.name.split("/")
                    or member.size > 900_000):
                raise ValueError("Untrusted LIDO path/size")
            seen_bytes += member.size
            if seen_bytes > 85_000_000:
                raise ValueError("Unbounded source archive")
            data = tar.extractfile(member).read(900_001)
            if len(data) > 900_000:
                raise ValueError("Oversized LIDO member")
            root = ET.fromstring(data)
            native = root.findtext(".//l:recordWrap/l:recordID",namespaces=NS)
            if not native or not native.isdecimal() or int(native) < 1:
                continue
            if native in output:
                raise ValueError("Duplicate museum source ID")
            name = root.findtext(".//l:repositoryName//l:appellationValue",namespaces=NS)
            object_type = root.findtext(".//l:objectWorkType/l:term",namespaces=NS)
            rights = root.findtext(".//l:resourceSet/l:rightsResource/l:rightsType/l:term",namespaces=NS)
            record_rights = root.findtext(".//l:recordWrap/l:recordRights/l:rightsType/l:term",namespaces=NS)
            if name != "Nationalmuseum, Sweden" or object_type != "Målningar (Måleri)":
                continue
            if rights != PDM or record_rights != "CC0":
                continue
            titles = []
            for item in root.findall(".//l:objectIdentificationWrap/l:titleWrap/l:titleSet/l:appellationValue", NS):
                value = clean(item.text)
                if value:
                    titles.append((item.attrib.get("{http://www.w3.org/XML/1998/namespace}lang", "sv"),value))
            title = next((v for lang,v in titles if lang == "en"), None) or (
                next((v for lang,v in titles if lang == "sv"), None))
            if not title:
                continue
            artist = ""
            date = ""
            latest = None
            for event in root.findall(".//l:eventWrap/l:eventSet/l:event", NS):
                ev_type = clean(event.findtext(".//l:eventType/l:term",namespaces=NS))
                if ev_type.lower() == "creation":
                    date = clean(event.findtext(".//l:eventDate/l:displayDate",namespaces=NS))
                    raw_date = event.findtext(".//l:eventDate/l:date/l:latestDate",namespaces=NS)
                    if raw_date and re.fullmatch(r"[0-9]{4}",raw_date):
                        latest = int(raw_date)
                    for actor in event.findall(".//l:eventActor",NS):
                        role = clean(actor.findtext(".//l:roleActor/l:term",namespaces=NS))
                        if role in {"Konstnär","Komp. och utförd av","Utförd av"}:
                            artist = clean(actor.findtext(".//l:actor/l:nameActorSet/l:appellationValue",namespaces=NS)) or artist
                            if artist and artist != "Okänd":
                                break
                    break
            # Public-domain file declaration alone is not used to invent a
            # copyright expiration date. Require explicit old creation period.
            if latest is None or latest > 1900 or latest < 1000:
                continue
            if not artist:
                artist = "Unknown artist"
            medium = clean(root.findtext(".//l:objectMaterialsTechWrap/l:objectMaterialsTechSet/l:materialsTech/l:termMaterialsTech", namespaces=NS))
            output[native] = {
                "museum_native_id":native, "museum_name":MUSEUM,
                "title":title,"artist_title":artist,"date_display":date or str(latest),
                "creation_latest_year":latest, "medium_display":medium,
                "source_lido_sha256":hashlib.sha256(data).hexdigest(),
                "source_lido_path":member.name,
                "museum_work_accession":clean(root.findtext(".//l:repositorySet/l:workID",namespaces=NS),100),
            }
    return output


def commons_query(url):
    if not safe(url, "commons.wikimedia.org") or not url.startswith(API+"?"):
        raise ValueError("Untrusted Commons JSON API URL")
    request = Request(url,headers={"User-Agent":UA,"Accept":"application/json"})
    with urlopen(request,timeout=27) as response:
        if response.status != 200 or not safe(response.geturl(),"commons.wikimedia.org"):
            raise ValueError("Commons source redirect or status")
        raw=response.read(5_000_001)
        if len(raw)>5_000_000:
            raise ValueError("Commons response too large")
    doc=json.loads(raw)
    if not isinstance(doc,dict) or doc.get("error"):
        raise ValueError("Bad Commons API response")
    return doc


def meta(info,key):
    obj=info.get("extmetadata") or {}
    item=obj.get(key) if isinstance(obj,dict) else None
    return clean(item.get("value",""),100) if isinstance(item,dict) else ""


def commons_candidate(page,official):
    if not isinstance(page,dict):
        return None
    title=page.get("title","")
    if not isinstance(title,str) or not title.startswith("File:"):
        return None
    match=FILE_ID.search(title)
    if not match:
        return None
    ident=match.group(1)
    if ident not in official:
        return None
    if not isinstance(page.get("pageid"),int):
        return None
    info=(page.get("imageinfo") or [{}])[0]
    if not isinstance(info,dict):
        return None
    license_=meta(info,"LicenseShortName").lower()
    copyrighted=meta(info,"Copyrighted").lower()
    if license_ not in {"public domain","cc0","cc0 1.0"} or copyrighted not in {"false","0",""}:
        return None
    preview=info.get("thumburl") or info.get("url")
    source_image=info.get("url")
    page_url=info.get("descriptionurl")
    if not (isinstance(preview,str) and (safe(preview,"upload.wikimedia.org") or
            safe(preview,"thumb.wikimedia.org")) and
            isinstance(source_image,str) and safe(source_image,"upload.wikimedia.org") and
            isinstance(page_url,str) and safe(page_url,"commons.wikimedia.org") and
            "/wiki/File:" in page_url and
            urlsplit(preview).path.startswith("/wikipedia/commons/")):
        return None
    # TIFFs without Commons-generated thumbnail are deliberately not fetched.
    if source_image.lower().split("?")[0].endswith((".tif",".tiff")) and not info.get("thumburl"):
        return None
    return {
        **official[ident],
        "commons_pageid":page["pageid"],
        "commons_file_title":title,
        "commons_file_page":page_url,
        "commons_preview_url":preview,
        "commons_source_image_url":source_image,
        "file_license":meta(info,"LicenseShortName"),
    }


def discover(official,max_pages=25,target=100,fetch=commons_query,excluded_ids=frozenset()):
    if not 1<=target<=100 or not 1<=max_pages<=40:
        raise ValueError("Unbounded source batch")
    found,seen={},set()
    continuation={}
    previous_tokens=set()
    evidence=[]
    for page_index in range(max_pages):
        params={"action":"query","format":"json",
                "generator":"categorymembers","gcmtitle":COMMONS_CATEGORY,
                "gcmtype":"file","gcmlimit":"100","prop":"imageinfo",
                "iiprop":"url|extmetadata|size","iiurlwidth":"480",
                "iiextmetadatafilter":"LicenseShortName|Copyrighted"}
        if continuation:
            params.update(continuation)
        url=API+"?"+urlencode(params)
        try:
            doc=fetch(url)
        except Exception as exc:
            evidence.append({"page":page_index,"status":"HOLD_API",
                             "error_type":type(exc).__name__,
                          "http_status":getattr(exc,"code",None),
                          "reason_code":str(exc)[:180] if isinstance(exc,(ValueError,RuntimeError)) else None})
            break
        pages=(doc.get("query") or {}).get("pages") or {}
        if not isinstance(pages,dict):
            raise ValueError("Bad Commons file page structure")
        count=0
        filename_ids=0
        museum_matched=0
        license_hist=Counter()
        examples=[]
        for page in pages.values():
            title=page.get("title","") if isinstance(page,dict) else ""
            file_match=FILE_ID.search(title) if isinstance(title,str) else None
            if file_match:
                filename_ids+=1
                if file_match.group(1) in official:
                    museum_matched+=1
                    if len(examples)<7:
                        info=(page.get("imageinfo") or [{}])[0]
                        preview=info.get("thumburl") or info.get("url")
                        original=info.get("url")
                        pageurl=info.get("descriptionurl")
                        examples.append({"title":title[:145],
                            "license":meta(info,"LicenseShortName"),
                            "copyrighted":meta(info,"Copyrighted"),
                            "preview":bool(info.get("thumburl")),
                            "official_id":file_match.group(1),
                            "image_hosts": [urlsplit(str(x)).hostname
                                for x in (preview,original,pageurl)],
                            "image_paths": [urlsplit(str(x)).path[:90]
                                for x in (preview,original,pageurl)],
                            "image_url_approved": (safe(preview,"upload.wikimedia.org") or safe(preview,"thumb.wikimedia.org")),
                            "source_url_approved": safe(original,"upload.wikimedia.org"),
                            "description_approved":safe(pageurl,"commons.wikimedia.org"),
                            "file_page_prefix":"/wiki/File:" in str(pageurl),
                            "thumbnail_source":info.get("thumburl") is not None})
                info=(page.get("imageinfo") or [{}])[0]
                license_hist[meta(info,"LicenseShortName")]+=1
            item=commons_candidate(page,official)
            if item and item["museum_native_id"] not in seen and item["museum_native_id"] not in excluded_ids:
                seen.add(item["museum_native_id"])
                found[item["museum_native_id"]]=item
                count+=1
        evidence.append({"page":page_index,"response_files":len(pages),
                         "exact_source_file_titles":filename_ids,
                         "exact_source_museum_ID_matches":museum_matched,
                         "source_file_license_names":dict(license_hist),
                         "sample_exact_museum_matches":examples,
                         "api_response_keys":sorted(doc),
                         "api_continuation_keys":sorted((doc.get("continue") or {})),
                         "exact_source_rights_matched":count,
                         "status":"SOURCE_RESPONSE"})
        print("NATIONALMUSEUM_COMMONS_PAGE",page_index,"files",len(pages),
              "file_id_titles",filename_ids,"lido_id_matches",museum_matched,
              "admitted",count,"continuation",sorted((doc.get("continue") or {})),flush=True)
        next_tokens=(doc.get("continue") or {})
        continuation={k:v for k,v in next_tokens.items()
                       if k in {"gcmcontinue","iicontinue","continue"}
                       and isinstance(v,str) and len(v)<=800}
        digest=json.dumps(continuation,sort_keys=True)
        if not continuation or digest in previous_tokens:
            break
        previous_tokens.add(digest)
        if len(found)>=target:
            break
        time.sleep(0.25)
    return list(found.values())[:target],evidence


def image_bytes(url):
    """Retry transient Commons throttling without weakening source-host checks."""
    if not (safe(url,"upload.wikimedia.org") or safe(url,"thumb.wikimedia.org")) or not urlsplit(url).path.startswith("/wikipedia/commons/"):
        raise ValueError("Untrusted image source")
    from urllib.error import HTTPError, URLError
    last=None
    for attempt in range(4):
        try:
            request=Request(url,headers={"User-Agent":UA,"Accept":"image/jpeg,image/png,image/webp,image/tiff"})
            with urlopen(request,timeout=24) as response:
                if response.status!=200 or not (safe(response.geturl(),"upload.wikimedia.org") or safe(response.geturl(),"thumb.wikimedia.org")):
                    raise ValueError("Image redirect/status not official Commons")
                data=response.read(7_500_001)
                if len(data)>7_500_000:
                    raise ValueError("Preview bytes exceed bounded image budget")
                return data
        except HTTPError as exc:
            last=exc
            if exc.code not in {429,500,502,503,504}:
                raise
        except (URLError,TimeoutError) as exc:
            last=exc
        if attempt<3:
            time.sleep(min(2**attempt,4))
    raise RuntimeError("Commons image temporarily unavailable after 4 attempts: "+type(last).__name__) from last


def render_image(data):
    with Image.open(BytesIO(data)) as original:
        original.load()
        w,h=original.size
        if w<220 or h<200 or not 0.30<=w/h<=3.35:
            raise ValueError(f"Image geometry not a visible painting {w}x{h}")
        img=original.convert("RGB")
        img.thumbnail((480,480),Image.Resampling.LANCZOS)
        webp=None
        for quality in (76,67,58,50,42,34):
            dest=BytesIO()
            img.save(dest,format="WEBP",quality=quality,method=5)
            if dest.tell()<=32_000:
                webp=dest.getvalue()
                break
        if not webp or webp[:4]!=b"RIFF" or webp[8:12]!=b"WEBP":
            raise ValueError("Could not encode 32KB verified WebP")
    # The source bitmap and encoded 32KB local preview can have different sizes.
    return webp,(w,h),(img.width,img.height)


def acquire_one(candidate,downloader=image_bytes):
    ident=candidate["museum_native_id"]
    try:
        preview=candidate["commons_preview_url"]
        try:
            raw=downloader(preview)
            webp,(w,h),(tw,th)=render_image(raw)
        except (ValueError,RuntimeError,OSError) as first_error:
            # Fallback ONLY to the exact already-rights-verified Commons file.
            # TIFF originals are potentially huge and never fetched here.
            original=candidate["commons_source_image_url"]
            suffix=urlsplit(original).path.lower()
            if (original==preview or not suffix.endswith((".jpg",".jpeg",".png",".webp"))
                    or not safe(original,"upload.wikimedia.org")):
                raise
            try:
                raw=downloader(original)
                webp,(w,h),(tw,th)=render_image(raw)
                preview=original
            except (ValueError,RuntimeError,OSError):
                raise first_error
        
        app_id=ROOT_ID+int(ident)
        image_url=preview
        row={
            "id":app_id, "museum_source":"nationalmuseum",
            "museum_native_id":ident,"source_identity":"nationalmuseum:"+ident,
            "museum_name":MUSEUM,
            "title":candidate["title"],
            "artist_title":candidate["artist_title"],
            "date_display":candidate["date_display"],
            "medium_display":candidate["medium_display"],
            "artwork_type_title":"Painting",
            "is_public_domain":True,"pixel_manifest_additive":True,
            "rights_license":"Public Domain",
            "rights_evidence_url":candidate["commons_file_page"],
            "image_license_url":"https://creativecommons.org/publicdomain/mark/1.0/",
            "remote_preview_url":image_url,"remote_full_url":image_url,
            "remote_museum_url":candidate["commons_file_page"],
            "credit_line":"Nationalmuseum Stockholm; image donated to Wikimedia Commons (Public Domain)",
            "bootstrap_asset":f"assets/museums/thumbs/nationalmuseum_{app_id}.webp",
            "thumbnail":{"width":tw,"height":th},
        }
        evidence={
            "source_id":"nationalmuseum:"+ident,
            "status":"SOURCE_IMAGE_VALIDATED","commons_pageid":candidate["commons_pageid"],
            "commons_file":candidate["commons_file_title"],
            "official_lido_member":candidate["source_lido_path"],
            "official_lido_sha256":candidate["source_lido_sha256"],
            "official_lido_creation_latest_year":candidate["creation_latest_year"],
            "official_museum_accession":candidate["museum_work_accession"],
            "image_file_license":candidate["file_license"],
            "image_license_evidence":candidate["commons_file_page"],
            "museum_original_image_policy":POLICY,
            "image_bytes_sha256":hashlib.sha256(raw).hexdigest(),
            "webp_sha256":hashlib.sha256(webp).hexdigest(),
            "webp_bytes":len(webp),"original_width":w,"original_height":h,
            "webp_width":tw,"webp_height":th,
        }
        return row,webp,evidence
    except Exception as exc:
        return None,None,{"source_id":"nationalmuseum:"+ident,
                          "status":"HOLD_IMAGE_ERROR",
                          "error_type":type(exc).__name__,
                          "http_status":getattr(exc,"code",None),
                          "reason_code":str(exc)[:180] if isinstance(exc,(ValueError,RuntimeError)) else None}


def build(output,*,target=100,max_pages=25,workers=6,excluded_ids=frozenset()):
    if not 1<=workers<=8:
        raise ValueError("Unbounded image acquisition workers")
    blob=museum_source_bytes(ROOT+"/"+ARCHIVE)
    original=source_records(blob)
    print("NATIONALMUSEUM_LIDO_VERIFIED",len(original),
          "PINNED_SOURCE_COMMIT",SHA,flush=True)
    candidates,pages=discover(original,max_pages=max_pages,target=target,excluded_ids=excluded_ids)
    print("NATIONALMUSEUM_LIDO_COMMONS_MATCHES",len(candidates),
          "SOURCE_PAGES",len(pages),flush=True)
    accepted,images,logs=[],{},[]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures=[pool.submit(acquire_one,x) for x in candidates]
        for task in as_completed(futures):
            row,binary,evidence=task.result()
            logs.append(evidence)
            if row:
                if row["id"] in images:
                    raise ValueError("Repeated LIDO record identity")
                images[row["id"]]=binary
                accepted.append(row)
            print("NATIONALMUSEUM_RIGHTS_IMAGE",evidence["source_id"],
                  evidence["status"],flush=True)
    accepted.sort(key=lambda x:x["id"])
    output.mkdir(parents=True,exist_ok=True)
    (output/"thumbs").mkdir(exist_ok=True)
    for row in accepted:
        (output/"thumbs"/f"nationalmuseum_{row['id']}.webp").write_bytes(images[row["id"]])
    (output/"nationalmuseum_verified_paintings.json").write_text(json.dumps(
        accepted,ensure_ascii=False,indent=2)+"\n")
    report={
        "schema":"artdrift.nationalmuseum.lido_commons_verified.v1",
        "source_commit":SHA, "source_archive":ARCHIVE,
        "source_archive_sha256":hashlib.sha256(blob).hexdigest(),
        "lido_pdm_paintings_with_conservative_creation_year":len(original),
        "commons_pages":pages,
        "source_lido_commons_matched":len(candidates),
        "verified_webp_paintings":len(accepted),
        "source_statuses":dict(Counter(x["status"] for x in logs)),
        "records":sorted(logs,key=lambda x:x["source_id"]),
        "app_publication":"HOLD_APP_QA_AND_EXACT_ASSET_INTEGRATION",
        "built_utc":datetime.now(timezone.utc).isoformat(),
    }
    (output/"nationalmuseum_source_image_audit.json").write_text(json.dumps(
        report,ensure_ascii=False,indent=2)+"\n")
    print("NATIONALMUSEUM_VERIFIED_SOURCE_WEBPS",len(accepted),
          "SOURCE_HOLDS",report["source_statuses"],flush=True)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",required=True,type=Path)
    parser.add_argument("--target",type=int,default=100)
    parser.add_argument("--max-pages",type=int,default=25)
    parser.add_argument("--workers",type=int,default=6)
    opts=parser.parse_args()
    build(opts.out,target=opts.target,max_pages=opts.max_pages,workers=opts.workers)

if __name__=="__main__":
    main()
