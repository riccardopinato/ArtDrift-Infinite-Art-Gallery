#!/usr/bin/env python3
"""Read Nationalmuseum Sweden's own CC0 LIDO source archives.

No external repo CSV assumed. Never extract tar paths to disk, crawl private
services or declare public image rights from CC0 metadata alone. Inspect only
the museum-operated 2017 GitHub release pinned to an actual source SHA.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import tarfile
from urllib.parse import urlsplit
from urllib.request import Request,urlopen
import xml.etree.ElementTree as ET

SHA="84ab04e38fb82b459134f6755fa48710c00d43df"
ROOT=f"https://raw.githubusercontent.com/NationalmuseumSWE/WikidataCollection/{SHA}"
ARCHIVES=("valid_items_transform_1618.tgz",
          "valid_items_transform_1677.tgz",
          "valid_items_transform_1821.tgz")
UA="ArtDrift-Nationalmuseum-Official2017/1.0"
MAX_SOURCE_BYTES=5_000_000
MAX_MEMBER_BYTES=900_000
MAX_ARCHIVE_DECOMPRESSED=80_000_000

def get(url):
    p=urlsplit(url)
    if (p.scheme!="https" or p.hostname!="raw.githubusercontent.com" or
        p.username or p.password or not p.path.startswith(
           "/NationalmuseumSWE/WikidataCollection/"+SHA+"/")):
        raise ValueError("Untrusted Nationalmuseum source URL")
    req=Request(url,headers={"User-Agent":UA,"Accept":"application/octet-stream"})
    with urlopen(req,timeout=35) as res:
        if res.status!=200 or res.geturl()!=url:
            raise OSError("Unapproved source response or redirect")
        raw=res.read(MAX_SOURCE_BYTES+1)
        if len(raw)>MAX_SOURCE_BYTES:
            raise ValueError("Source archive exceeds expected byte cap")
    return raw

def local(tag):
    return tag.rpartition("}")[2]

def summarize_archive(blob,archive):
    stats=Counter()
    examples=[]
    sample_xml=[]
    compressed=hashlib.sha256(blob).hexdigest()
    with tarfile.open(fileobj=BytesIO(blob),mode="r:gz") as tar:
        seen=set()
        members=tar.getmembers()
        if len(members)>20000:
            raise ValueError("Oversized official archive member listing")
        decompressed=0
        for member in members:
            if not member.isfile():
                continue
            if (member.name.startswith("/") or ".." in member.name.split("/")
                    or member.size>MAX_MEMBER_BYTES or member.name in seen):
                raise ValueError("Unsafe archive member path/size/duplicate: " +
                                 repr((member.name, member.size)))
            seen.add(member.name)
            decompressed+=member.size
            if decompressed>MAX_ARCHIVE_DECOMPRESSED:
                raise ValueError("Archive expanded above source limit")
            stats["data_files"]+=1
            if len(examples)<8:examples.append(member.name)
            if member.name.endswith((".xml",".rdf")):
                stats["xml_files"]+=1
                if len(sample_xml)<3:
                    data=tar.extractfile(member).read(MAX_MEMBER_BYTES+1)
                    if len(data)>MAX_MEMBER_BYTES:
                        raise ValueError("XML member exceeds bound")
                    root=ET.fromstring(data)
                    tags=Counter(local(e.tag) for e in root.iter())
                    alltext=" ".join(e.text or "" for e in root.iter())
                    urls=re.findall(r"https?://[^\\s\"<>]+",alltext)
                    hosts=Counter(urlsplit(u).hostname for u in urls)
                    sample_xml.append({
                        "path":member.name,"root":local(root.tag),
                        "sample_tags":dict(tags.most_common(45)),
                        "url_hosts":dict(hosts.most_common(15)),
                        "commons_url_examples":[u[:260] for u in urls
                           if "commons.wikimedia.org" in u][:5],
                        "record_text_sample":alltext[:240]
                    })
    return {"archive":archive,"compressed_bytes":len(blob),
            "compressed_sha256":compressed,
            "source_records_examined":stats["data_files"],
            "xml_files":stats["xml_files"],
            "member_names_sample":examples,
            "xml_structure_samples":sample_xml}

def probe(cache_dir: Path | None = None):
    reports=[]
    for archive in ARCHIVES:
        url=ROOT+"/"+archive
        try:
            blob=get(url)
            if cache_dir is not None:
                cache_dir.mkdir(parents=True,exist_ok=True)
                (cache_dir/archive).write_bytes(blob)
            item=summarize_archive(blob,archive)
            item["status"]="SOURCE_ARCHIVE_VERIFIED"
            print("NATIONALMUSEUM_ARCHIVE",archive,"FILES",
                  item["source_records_examined"],"XML",item["xml_files"],flush=True)
        except Exception as exc:
            item={"archive":archive,"status":"HOLD_SOURCE_ARCHIVE",
                  "error_type":type(exc).__name__,"detail":str(exc)[:180]}
            print("NATIONALMUSEUM_ARCHIVE_HOLD",archive,item["error_type"],
                  item["detail"],flush=True)
        reports.append(item)
    return {"schema":"artdrift.nationalmuseum.official_archive_probe.v1",
            "source_repository":"NationalmuseumSWE/WikidataCollection",
            "source_commit_sha":SHA,
            "source_cc0_metadata_only":True,
            "museum_open_image_rights_url":
                "https://www.nationalmuseum.se/en/explore-art-and-design/images",
            "checked_utc":datetime.now(timezone.utc).isoformat(),
            "added_to_app":0,"archives":reports}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    opt=parser.parse_args()
    data=probe(cache_dir=opt.out.parent/'archives')
    opt.out.parent.mkdir(parents=True,exist_ok=True)
    opt.out.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
    print("NATIONALMUSEUM_SOURCE_IMAGES_NOT_YET_PUBLISHED")

if __name__=="__main__":
    main()
