#!/usr/bin/env python3
"""Check CURRENT official Mia collection HTML for licensed painting image delivery.

The metadata repository's old api.artsmia.org image URLs are unresponsive as
of live November 2026 source check. This probe uses only the official current
museum object page. It never uses unofficial image mirrors or copies pixels
to the app without rights and actual decoded image verification.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from html.parser import HTMLParser
import html
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urljoin,urlsplit
from urllib.request import Request,urlopen

UA="ArtDrift-MIA-OfficialImageResearch/1.0"
ROOT="https://collections.artsmia.org"
ALLOWED={"collections.artsmia.org","images.artsmia.org",
         "api.artsmia.org","media.artsmia.org","cdn.artsmia.org"}

def safe(url):
    try:
        p=urlsplit(url)
        return (p.scheme=="https" and p.hostname in ALLOWED and
                p.username is None and p.password is None and
                p.port in (None,443) and not p.fragment)
    except (ValueError,TypeError):
        return False

class ImageAttributes(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.urls=[]
    def handle_starttag(self,tag,attrs):
        values=dict(attrs)
        if tag=="meta" and values.get("property","").lower() in {
            "og:image","og:image:url","og:image:secure_url","twitter:image"
        }:
            self.urls.append(values.get("content",""))
        elif tag in {"img","source","link"}:
            for field in ("src","data-src","srcset","imagesrcset","href"):
                value=values.get(field,"")
                if not value:
                    continue
                if field.endswith("srcset"):
                    self.urls.extend(item.strip().split(" ")[0]
                                     for item in value.split(","))
                elif value.split("?")[0].lower().endswith((".jpg",".jpeg",".png",".webp")):
                    self.urls.append(value)

def candidates(page,body):
    parser=ImageAttributes()
    parser.feed(body)
    # Exact URLs in structured hydration JSON can bypass HTML <img> tags.
    for value in re.findall(r'https?:[^"<>\\s]+',html.unescape(body)):
        value=value.replace(r"\\u002F","/").replace(r"\\/","/")
        if any(s in value.lower() for s in (
            ".jpg",".jpeg",".png",".webp","/images/","/image/","/iiif/")):
            parser.urls.append(value)
    selected=[]
    for raw in parser.urls:
        resolved=urljoin(page,html.unescape(raw).replace(r"\\/","/"))
        if safe(resolved) and resolved not in selected and len(resolved)<=700:
            selected.append(resolved)
    return selected[:40]

def fetch(url,max_bytes=2_000_000,timeout=22):
    if not safe(url):
        raise ValueError("Untrusted image source")
    req=Request(url,headers={"User-Agent":UA,"Accept":"text/html,image/jpeg,image/png,image/webp,*/*;q=.1"})
    with urlopen(req,timeout=timeout) as response:
        payload=response.read(max_bytes+1)
        if len(payload)>max_bytes:
            raise ValueError("Response size limit exceeded")
        final=response.geturl()
        if not safe(final):
            raise ValueError("Image redirected to unapproved host")
        return {"requested_url":url,"resolved_url":final,"status":response.status,
                "content_type":response.headers.get("Content-Type",""),
                "bytes":len(payload),"sha256":hashlib.sha256(payload).hexdigest(),
                "jpeg_magic":payload.startswith(bytes.fromhex("ffd8ff")),
                "png_magic":payload.startswith(bytes.fromhex("89504e47")),
                "webp_magic":payload[:4]==b"RIFF" and payload[8:12]==b"WEBP"},payload

def probe(ids=(1218,10436,1413)):
    results=[]
    for ident in ids:
        item={"native_museum_id":ident,"page":f"{ROOT}/art/{ident}",
              "metadata_verified_by_museum":False,
              "app_works_added":0}
        try:
            event,raw=fetch(item["page"],max_bytes=3_000_000)
            item["html"]=event
            urls=candidates(item["page"],raw.decode("utf-8","replace"))
            item["official_image_candidates"]=urls[:20]
            item["html_photo_candidates"]=len(urls)
            deliveries=[]
            for url in urls[:5]:
                try:
                    ev,payload=fetch(url,max_bytes=6_000_000,timeout=14)
                    deliveries.append(ev)
                except Exception as exc:
                    deliveries.append({"requested_url":url,
                                       "error_type":type(exc).__name__})
            item["deliveries"]=deliveries
        except Exception as exc:
            item["source_error_type"]=type(exc).__name__
        results.append(item)
    return {"schema":"artdrift.mia.current_site_image_probe.v1",
            "checked_utc":datetime.now(timezone.utc).isoformat(),
            "official_museum_site":ROOT,
            "app_visible_artworks_added":0,
            "results":results}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",required=True,type=Path)
    opt=parser.parse_args()
    result=probe()
    opt.out.parent.mkdir(parents=True,exist_ok=True)
    opt.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    for x in result["results"]:
        print("MIA_CURRENT_SITE",x["native_museum_id"],
              "image_urls",x.get("html_photo_candidates",0),
              "deliveries",[(d.get("content_type",""),d.get("bytes",0),
                              d.get("jpeg_magic",False),d.get("png_magic",False),
                              d.get("webp_magic",False),d.get("error_type",""))
                             for d in x.get("deliveries",[])],flush=True)

if __name__=="__main__":
    main()
