#!/usr/bin/env python3
"""Source-only Belvedere 6051/6642 official object rights probe.

Uses an unverified candidate URL clue from Wikidata for inventory 6051 and an
official-site search for 6642. A generic Open Content policy is never an
individual artwork/image CC0 license. Nothing is published or downloaded.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

HOST="sammlung.belvedere.at"
CANDIDATES={
    "Q28005530":{"accession":"6051","title_hint":"Washerwomen on the Nile","url":"https://sammlung.belvedere.at/objects/4801","source":"Wikidata object-link hypothesis"},
    "Q28005918":{"accession":"6642","title_hint":"Manfred's Death","url":"https://sammlung.belvedere.at/search?query=6642","source":"official-site search, not an object ID"}
}
SCHEMA="artdrift.fasttrack4.wave1b.belvedere_official_probe.v1"

def get(url):
    p=urlsplit(url)
    if p.scheme!="https" or p.hostname!=HOST or p.username or p.password or p.port not in (None,443):
        raise ValueError("Nonofficial Belvedere URL")
    request=Request(url,headers={"User-Agent":"ArtDrift-Belvedere-RightsProbe/2026-12-01",
                                 "Accept":"text/html"})
    with urlopen(request,timeout=22) as response:
        final=urlsplit(response.geturl())
        if response.status!=200 or final.scheme!="https" or final.hostname!=HOST:
            raise ValueError("Invalid official response or redirect")
        raw=response.read(700_001)
        if len(raw)>700_000: raise ValueError("Unbounded source response")
        return raw,final.geturl()

def evidence(html,accession,title_hint):
    plain=re.sub(r"<[^>]+>"," ",html)
    plain=" ".join(plain.split())
    index=plain.find(accession)
    snippet=plain[max(0,index-130):index+180] if index>=0 else ""
    terms=(
        "Wäscherinnen am Nil", "Washerwomen on the Nile",
        "Manfreds Tod", "Manfred's Death",
    )
    title_hit=any(t.casefold() in plain.casefold() for t in terms)
    marker=re.search(r"creativecommons\.org/publicdomain/zero/1\.0|CC0",html,re.I)
    links=re.findall(r"""<a[^>]+href=["\']([^"\']+)["\'][^>]*>""", html, re.I)
    downloads=[x[:240] for x in links if "download" in x.casefold() or "iiif" in x.casefold()]
    return {"inventory_token_present": bool(re.search(r"(?<![0-9])"+re.escape(accession)+r"(?![0-9])",plain)),
            "any_candidate_title_present":title_hit,
            "source_context":snippet[:280],
            "cc0_token_in_page":marker is not None,
            "iiif_or_download_links":list(dict.fromkeys(downloads))[:12],
            "individual_CC0_image_rights_verified":False,
            "image_downloaded":False}

def run(queue):
    if queue.get("schema")!="artdrift.fasttrack4.wave1.official_review_queue.v1":
        raise ValueError("Invalid source queue")
    by_qid={r["wikidata_item"]:r for r in queue.get("review_items",[])}
    if len(by_qid)!=52: raise ValueError("Incomplete source queue")
    result=[]
    for qid, candidate in CANDIDATES.items():
        row=by_qid[qid]
        if candidate["accession"] not in row["inventory_number_hints"] or row["museum_category_hints"]!=["belvedere_vienna"]:
            raise ValueError("Incorrect accession/museum match")
        observation={"wikidata_item":qid,"provisional_accession":candidate["accession"],
                     "source_url":candidate["url"],"url_origin":candidate["source"],
                     "official_object_identity_confirmed":False,
                     "individual_CC0_image_rights_verified":False,
                     "image_downloaded":False,"app_artworks_added":0}
        try:
            raw,url=get(candidate["url"])
            observations=evidence(raw.decode("utf-8","replace"),candidate["accession"],candidate["title_hint"])
            observation.update(observations)
            observation["http_status"]="OFFICIAL_RESPONSE"
            observation["official_response_url"]=url
            observation["response_sha256"]=sha256(raw).hexdigest()
            observation["official_object_identity_confirmed"]=(urlsplit(url).path.startswith("/objects/")
                and observations["inventory_token_present"] and observations["any_candidate_title_present"])
            # Positive page tokens alone are not item-specific CC0 image rights.
            observation["admission_status"]="HOLD_INDIVIDUAL_MEDIA_LICENSE_AND_REAL_WEBP"
        except Exception as exc:
            observation["http_status"]="HOLD_SOURCE_ACCESS"
            observation["access_error"]=type(exc).__name__+": "+str(exc)[:160]
            observation["admission_status"]="HOLD_OFFICIAL_OBJECT_AND_MEDIA"
        result.append(observation)
    return {"schema":SCHEMA,"source_only":True,"probed_at":datetime.now(timezone.utc).isoformat(),
            "official_hypotheses_probed":len(result),"licensed_photographs":0,
            "app_artworks_added":0,"museum_additions":0,"results":result}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    result=run(json.loads(args.queue.read_text()))
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    for row in result["results"]:
        print("BELVEDERE_LIVE",row["wikidata_item"],row["http_status"],
              "official",row["official_object_identity_confirmed"],
              "cc0_token",row.get("cc0_token_in_page",False),
              "inventory",row.get("inventory_token_present",False),
              "context",row.get("source_context","")[:110],flush=True)

if __name__=="__main__":
    main()
