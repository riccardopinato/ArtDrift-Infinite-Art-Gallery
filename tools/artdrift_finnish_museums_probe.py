#!/usr/bin/env python3
"""Source-only Finnish National Gallery CC0 image candidate discovery.

Explore two actual museum categories, Ateneum and Sinebrychoff, but NEVER
claim museum object cross-validation or publish candidate files as app art.
Only CC0 / PD file-level licensing, original Commons page, exact accession
string in a museum-export-looking filename and official Wikimedia hosts.
External API key access, image pixels, museum object ID and underlying
author copyright remain independent HOLD gates.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from urllib.parse import urlsplit, urlencode
from urllib.request import Request, urlopen

API="https://commons.wikimedia.org/w/api.php"
UA="ArtDrift-FinnishMuseums-SourceRights/1.0"
MUSEUMS={
    "ateneum_helsinki": (
        "Ateneum Art Museum, Helsinki",
        "Category:Paintings in the Ateneum",
    ),
    "sinebrychoff_helsinki": (
        "Sinebrychoff Art Museum, Helsinki",
        "Category:Paintings in the Sinebrychoff Art Museum",
    ),
}
FILENAME=re.compile(
    r"^File:.+ - ([A-Z][A-Z0-9 .\\-]{2,45}) - Finnish National Gallery\\.(?:jpg|jpeg|png)$",
    re.I,
)

def safe_https(url,hosts):
    try:
        p=urlsplit(url)
        return (p.scheme=="https" and p.hostname in hosts and
                p.userInfo is None)
    except (ValueError,TypeError):
        return False

def host_safe(url,allowed):
    try:
        p=urlsplit(url)
        return (p.scheme=="https" and p.hostname in allowed and
                p.username is None and p.password is None and
                p.port in (None,443) and not p.fragment)
    except (ValueError,TypeError):
        return False

def value(info,key):
    ext=info.get("extmetadata")
    item=ext.get(key) if isinstance(ext,dict) else None
    return str(item.get("value","")).strip()[:250] if isinstance(item,dict) else ""

def candidate(page,museum,museum_key):
    if not isinstance(page,dict):
        return None
    title=page.get("title","")
    found=FILENAME.fullmatch(title) if isinstance(title,str) else None
    if not found or not isinstance(page.get("pageid"),int):
        return None
    info=(page.get("imageinfo") or [{}])[0]
    if not isinstance(info,dict):
        return None
    license_=value(info,"LicenseShortName").lower()
    copyrighted=value(info,"Copyrighted").lower()
    if license_ not in {"cc0","cc0 1.0","public domain"} or copyrighted not in {"false","0",""}:
        return None
    page_url=info.get("descriptionurl")
    thumbnail=info.get("thumburl") or info.get("url")
    original=info.get("url")
    if not (
        isinstance(page_url,str) and host_safe(page_url,{"commons.wikimedia.org"})
        and "/wiki/File:" in page_url
        and isinstance(thumbnail,str) and host_safe(thumbnail,{
            "upload.wikimedia.org","thumb.wikimedia.org"})
        and urlsplit(thumbnail).path.startswith("/wikipedia/commons/")
        and isinstance(original,str) and host_safe(original,{"upload.wikimedia.org"})
        and urlsplit(original).path.startswith("/wikipedia/commons/")
    ):
        return None
    return {
        "source_file_id":"commons:"+str(page["pageid"]),
        "museum_claim":museum,
        "museum_key":museum_key,
        "museum_accession_candidate":found.group(1).strip(),
        "commons_file_title":title,
        "commons_file_page":page_url,
        "file_license":value(info,"LicenseShortName"),
        "image_url_candidate":thumbnail,
        "original_image_source_url":original,
        "status":"HOLD_OFFICIAL_MUSEUM_OBJECT_ID_AUTHOR_COPYRIGHT_AND_IMAGE_PIXELS",
        "museum_record_verified":False,
        "underlying_artwork_copyright_checked":False,
        "physical_image_verified":False,
        "commercial_release_approved":False,
    }

def request_json(url):
    if not url.startswith(API+"?") or not host_safe(url,{"commons.wikimedia.org"}):
        raise ValueError("Untrusted Commons API")
    req=Request(url,headers={"User-Agent":UA,"Accept":"application/json"})
    with urlopen(req,timeout=25) as response:
        if response.status!=200 or not host_safe(response.geturl(),{"commons.wikimedia.org"}):
            raise ValueError("Untrusted HTTP/redirect")
        raw=response.read(5_000_001)
        if len(raw)>5_000_000:
            raise ValueError("Upstream exceeded response cap")
    obj=json.loads(raw)
    if not isinstance(obj,dict) or obj.get("error"):
        raise ValueError("Commons API returned error")
    return obj

def gather(museum_key,*,target=100,pages=4,request=request_json):
    if museum_key not in MUSEUMS or not 1<=target<=100 or not 1<=pages<=8:
        raise ValueError("Invalid museum query or unbounded wave")
    museum,category=MUSEUMS[museum_key]
    results={}
    evidence=[]
    continuation={}
    seen_tokens=set()
    for page_num in range(pages):
        args={"action":"query","format":"json","generator":"categorymembers",
              "gcmtitle":category,"gcmtype":"file","gcmlimit":"100",
              "prop":"imageinfo","iiprop":"url|extmetadata|size",
              "iiurlwidth":"480",
              "iiextmetadatafilter":"LicenseShortName|Copyrighted"}
        args.update(continuation)
        try:
            payload=request(API+"?"+urlencode(args))
            items=(payload.get("query") or {}).get("pages") or {}
            if not isinstance(items,dict):
                raise ValueError("Malformed Commons pages")
            scanned=0
            valid=0
            for item in items.values():
                scanned+=1
                obj=candidate(item,museum,museum_key)
                if obj:
                    results.setdefault(obj["source_file_id"],obj)
                    valid+=1
            evidence.append({"page":page_num,"scanned":scanned,
                             "source_file_license_candidates":valid,
                             "status":"SOURCE_RESPONSE"})
            continuation={key:v for key,v in (payload.get("continue") or {}).items()
                           if key in {"continue","gcmcontinue","iicontinue"}
                           and isinstance(v,str) and len(v)<=800}
            marker=json.dumps(continuation,sort_keys=True)
            if not continuation or marker in seen_tokens or len(results)>=target:
                break
            seen_tokens.add(marker)
        except Exception as exc:
            evidence.append({"page":page_num,"status":"HOLD_ACCESS",
                             "error_type":type(exc).__name__})
            break
    accepted=list(results.values())[:target]
    assert len({x["source_file_id"] for x in accepted})==len(accepted)
    return {
        "schema":"artdrift.fng_commons_source_only.v1",
        "generated_utc":datetime.now(timezone.utc).isoformat(),
        "museum":museum,"museum_key":museum_key,
        "museum_category":category,
        "license_matched_file_candidates":len(accepted),
        "app_visible_artworks_added":0,
        "source_pages":evidence,"candidates":accepted,
        "note":"Commons category and filename are NOT official museum object "
               "verification. Separate official accession/artist/actual-image "
               "rights validation is required for a monetized application."
    }

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--museum",required=True,choices=sorted(MUSEUMS))
    parser.add_argument("--out",required=True,type=Path)
    opt=parser.parse_args()
    report=gather(opt.museum)
    opt.out.parent.mkdir(parents=True,exist_ok=True)
    opt.out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\\n")
    print("FINNISH_MUSEUM_FILE_CANDIDATES",opt.museum,
          report["license_matched_file_candidates"],
          "app_integrated",report["app_visible_artworks_added"])

if __name__=="__main__":
    main()
