#!/usr/bin/env python3
"""Fast Track 4.3: acquire a SECOND real Walters museum image pack.

No guessed pixels, no fabricated rights, no re-import of 100 original Walters
works, no metadata-only or nonpainting admissions. Each record requires its
original museum bitmap, a decoded bounded WebP, SHA256 and origin-linked data.
The first catalog and all Wave 1-B rights HOLD records are immutable.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from PIL import Image, UnidentifiedImageError
import artdrift_fasttrack4_walters as source

CATALOG = "catalog_fasttrack_walters_20261201_002.json"
EVIDENCE = "ARTDRIFT_FASTTRACK43_WALTERS_WAVE2_20261201.json"
MAX_YEAR = 1850
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
Image.MAX_IMAGE_PIXELS = 30_000_000


def require(ok, message):
    if not ok:
        raise ValueError(message)


def strict_image_bytes(url, *, cap=10_000_000):
    require(source.official_image(url), "NONOFFICIAL_WALTERS_IMAGE")
    with urlopen(Request(url, headers={
        "User-Agent": "ArtDrift-Walters-Wave2-SHA256/2026-12-01",
        "Accept": "image/jpeg,image/png",
    }), timeout=23) as response:
        final = urlsplit(response.geturl())
        require(response.status == 200 and final.scheme == "https"
                and final.hostname == "art.thewalters.org"
                and final.port in (None,443)
                and final.username is None and final.password is None,
                "NONOFFICIAL_IMAGE_REDIRECT")
        raw = response.read(cap+1)
        require(100 < len(raw) <= cap, "IMAGE_BYTES_OUT_OF_BOUNDS")
        return raw


def webp_photo(raw):
    with Image.open(BytesIO(raw)) as im:
        im.load()
        w,h=im.size
        require(w >= 360 and h >= 360 and .32 <= w/h <= 3.2,
                "INVALID_MUSEUM_BITMAP_GEOMETRY")
        rgb=im.convert("RGB")
        rgb.thumbnail((480,480),Image.Resampling.LANCZOS)
        for quality in (78,70,60,52,45,38):
            memory=BytesIO()
            rgb.save(memory,format="WEBP",quality=quality,method=5)
            encoded=memory.getvalue()
            if 200 < len(encoded) <= 32000:
                with Image.open(BytesIO(encoded)) as verified:
                    verified.load()
                    require(verified.format == "WEBP"
                            and verified.size == rgb.size,
                            "DECODED_WEBP_MISMATCH")
                require(encoded[:4]==b"RIFF" and encoded[8:12]==b"WEBP",
                        "WEBP_MAGIC_MISMATCH")
                return encoded,{"source_image_sha256":sha256(raw).hexdigest(),
                                "thumbnail_sha256":sha256(encoded).hexdigest(),
                                "thumbnail_bytes":len(encoded),
                                "source_dimensions":[w,h],
                                "webp_dimensions":list(rgb.size)}
    raise ValueError("WEBP_MOBILE_BUDGET_NOT_MET")


def old_painting(row):
    if not source.painting(row):
        return False
    year=str(row.get("DateEndYear","")).strip()
    return bool(re.fullmatch(r"-?[0-9]{1,4}",year)
                and 0 <= int(year) <= MAX_YEAR)


def known_identities(root):
    root=Path(root)
    known=source.load_existing_catalog_keys(root)
    keys=set()
    for path in sorted((root/"assets/museums").glob("catalog*.json")) + [
            root/"assets/gallery/catalog.json"]:
        if not path.is_file():
            continue
        data=json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data,list):
            continue
        for row in data:
            if not isinstance(row,dict):continue
            if row.get("museum_source")=="walters":
                native=str(row.get("museum_native_id",""))
                require(native.isdigit(),"EXISTING_WALTERS_NATIVE_ID_INVALID")
                known.add("walters:"+native)
            key=(str(row.get("museum_source") or "aic"),
                 str(row.get("museum_native_id") or row.get("id")))
            # Historic packs can reference the same native object; retain
            # all identities as a set and block only *new* collisions.
            keys.add(key)
    return known,keys


def acquire(root,output,*,target=20,lookahead=90,workers=6):
    require(1 <= target <= 50 and target <= lookahead <= 250
            and 1 <= workers <= 6, "INVALID_BOUNDED_BATCH")
    root,output=Path(root),Path(output)
    existing,keys=known_identities(root)
    # A completed run is strictly immutable and repeatable: never delete its
    # published catalog just because its identifiers are excluded on a retry.
    previous=root/"assets/museums"/CATALOG
    if previous.is_file():
        prior=json.loads(previous.read_text(encoding="utf-8"))
        if prior:
            raise ValueError("ALREADY_IMPORTED_WAVE2_NO_REWRITE")
    art, h_art=source.official_raw_csv("art.csv")
    media,h_media=source.official_raw_csv("media.csv")
    people,h_people=source.official_raw_csv("creators.csv")
    authors={r["id"].strip():r["name"].strip() for r in people
             if r.get("id") and r.get("name","").strip()}
    candidates=[
        (row,url) for row,url in source.select_rows(art,media,authors,existing)
        if old_painting(row)
    ][:lookahead]
    require(len(candidates)>=target,"TOO_FEW_INDEPENDENT_OLD_PAINTINGS")

    # Image futures complete nondeterministically. Index and rank by input
    # order so the final identities are reproducible, not network-speed based.
    results={}
    reject=Counter()
    def one(index,row,url):
        native=row["ObjectID"].strip()
        require(f"walters:{native}" not in existing,
                "PREVIOUSLY_IMPORTED_NATIVE_ID")
        require(("walters",native) not in keys,"CROSS_CATALOG_SOURCE_DUPLICATE")
        raw=strict_image_bytes(url)
        webp,meta=webp_photo(raw)
        record=source.metadata_record(row,url,{
            "width":meta["source_dimensions"][0],
            "height":meta["source_dimensions"][1],
        },authors)
        record["pixel_manifest_additive"]=True
        require(record["id"]==7_000_000_000+int(native)
                and record["source_identity"]=="walters:"+native
                and record["rights_license"]=="CC0"
                and record["rights_evidence_url"]==source.RIGHTS
                and record["image_license_url"]==CC0
                and record["artwork_type_title"]=="Painting"
                and record["remote_preview_url"]==url,
                "FALSE_OR_UNLINKED_IMAGE_ADMISSION")
        return record,webp,meta

    with ThreadPoolExecutor(max_workers=workers) as pool:
        future_map={
            pool.submit(one,index,row,url):(index,row,url)
            for index,(row,url) in enumerate(candidates)
        }
        for f in as_completed(future_map):
            index,row,url=future_map[f]
            try:
                results[index]=f.result()
            except Exception as exc:
                reject[type(exc).__name__+":"+str(exc)[:65]]+=1
    selected=[(i,*results[i]) for i in sorted(results)[:target]]
    require(len(selected)==target,"NOT_ENOUGH_GENUINE_VERIFIED_IMAGES")
    records,checks=[],[]
    output.mkdir(parents=True,exist_ok=True)
    (output/"thumbs").mkdir(exist_ok=True)
    for index,row,webp,meta in selected:
        native=row["museum_native_id"]
        path=output/"thumbs"/f"walters_{row['id']}.webp"
        require(not path.exists(),"SAME_PREVIEW_FILE_DUPLICATE")
        path.write_bytes(webp)
        require(sha256(path.read_bytes()).hexdigest()==meta["thumbnail_sha256"],
                "SAVED_IMAGE_SHA256_MISMATCH")
        records.append(row)
        checks.append({
            "museum_native_id":native,"source_identity":row["source_identity"],
            "title":row["title"],"date":row["date_display"],
            "official_object_url":row["remote_museum_url"],
            "official_image_url":row["remote_preview_url"],
            "source_csv_art_sha256":h_art,
            "photo_rights_policy":source.RIGHTS,
            "photo_rights":"CC0 for qualified Walters public-domain collection images",
            "underlying_artwork_year_no_later_than":MAX_YEAR,
            "source_image_sha256":meta["source_image_sha256"],
            "thumbnail_sha256":meta["thumbnail_sha256"],
            "thumbnail_bytes":meta["thumbnail_bytes"],
            "source_dimensions":meta["source_dimensions"],
            "decoded_webp_dimensions":meta["webp_dimensions"],
            "status":"SOURCE_IMAGE_AND_ITEM_VALIDATED",
        })
    records.sort(key=lambda r:int(r["museum_native_id"]))
    checks.sort(key=lambda r:int(r["museum_native_id"]))
    require(len({r["id"] for r in records})==target
            and len({r["source_identity"] for r in records})==target
            and all(r["source_identity"] not in existing for r in records)
            and all(("walters",r["museum_native_id"]) not in keys
                    for r in records),
            "NONUNIQUE_OR_OLD_CATALOG_OBJECT")
    manifest={
        "schema":"artdrift.fasttrack43.walters.wave2.realimage.v1",
        "source_provider":"The Walters Art Museum",
        "verified_at_utc":datetime.now(timezone.utc).isoformat(),
        "imported_count":target,"actual_decoded_webps":target,
        "max_underlying_artwork_date":MAX_YEAR,
        "original_existing_walters_count":len(existing),
        "source_csv_sha256":{"art.csv":h_art,"media.csv":h_media,
                             "creators.csv":h_people},
        "source_repository":"https://github.com/WaltersArtMuseum/api-thewalters-org",
        "rights_evidence":source.RIGHTS,
        "new_museum_count":0,"wave1b_52_hold_remain_unchanged":True,
        "catalog_file":"assets/museums/"+CATALOG,
        "rejected_by_cause":dict(sorted(reject.items())),
        "evidence":checks,
    }
    (output/CATALOG).write_text(
        json.dumps(records,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    (output/EVIDENCE).write_text(
        json.dumps(manifest,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print("FASTTRACK43_WALTERS_WAVE2_REAL_IMAGE_BACKED",target,
          "IMAGE_BYTES",sum(x["thumbnail_bytes"] for x in checks),
          "PREVIOUS_WALTERS",len(existing),
          "HOLD_OTHER_WAVE",52,flush=True)
    return manifest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=Path("."))
    parser.add_argument("--out",type=Path,default=Path("build/fasttrack43-walters-wave2"))
    parser.add_argument("--target",type=int,default=20)
    parser.add_argument("--lookahead",type=int,default=90)
    parser.add_argument("--workers",type=int,default=6)
    args=parser.parse_args()
    acquire(args.root,args.out,target=args.target,
            lookahead=args.lookahead,workers=args.workers)


if __name__=="__main__":
    main()
