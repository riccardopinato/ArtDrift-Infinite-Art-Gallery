#!/usr/bin/env python3
"""Fast Track 4.3: two independent official museum lanes; real color-ranked WebP.
Preserves historical catalog IDs and pixel manifests; no changes to artwork colors.
No claim of human curation or legal certification; ambiguous objects remain HOLD.
"""
import argparse, hashlib, json, re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from PIL import Image
import artdrift_fasttrack4_walters as w
import artdrift_fasttrack43_walters_wave2 as prior
import artdrift_fasttrack2_cleveland as c

PACK="catalog_fasttrack_color_20261201_001.json"
AUDIT="ARTDRIFT_FASTTRACK43_COLOR_MASSIVE_20261201.json"
CC0="https://creativecommons.org/publicdomain/zero/1.0/"
SUBJECTS=re.compile(r"landscape|garden|flower|still life|seascape|coast|river|mountain|forest|village|harbo[u]?r|view of|birds|animals|lake|spring|summer|sunset",re.I)
OBJECTS=re.compile(r"snuffbox|watch case|box with|fan with|plate with|porcelain|vase with|pendant|brooch|medallion",re.I)
PORTRAIT=re.compile(r"portrait|madonna|crucifix|saint|christ|gentleman|lady|virgin",re.I)

def digest(b):return hashlib.sha256(b).hexdigest()
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
def normalized(s):return re.sub(r"\W+"," ",str(s or "").casefold()).strip()
def semantic(r):return normalized(r.get("artist_title")),normalized(r.get("title"))
def inventory(root):
    native=set(); ids=set(); urls=set(); labels=set(); hashes=set()
    for p in list((root/"assets/museums").glob("catalog*.json"))+[root/"assets/gallery/catalog.json"]:
        rows=json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(rows,list):raise ValueError("Malformed catalog "+str(p))
        for r in rows:
            native.add((r.get("museum_source","aic"),str(r.get("museum_native_id") or r["id"])))
            ids.add(r["id"])
            if r.get("remote_preview_url"):urls.add(r["remote_preview_url"])
            a,t=semantic(r)
            if a and len(t)>12:labels.add((a,t))
    for folder in (root/"assets/museums/thumbs",root/"assets/gallery/thumbs",root/"web/museum_thumbs"):
        if folder.is_dir():
            for p in folder.glob("*.webp"):hashes.add(digest(p.read_bytes()))
    return native,ids,urls,labels,hashes

def pixel_score(data):
    with Image.open(BytesIO(data)) as im:
        im.load()
        px=list(im.convert("RGB").resize((64,64)).convert("HSV").getdata())
    n=len(px); hue=Counter(min(11,h*12//256) for h,s,v in px if s>=58 and v>=70)
    bright=sum(v>=130 for h,s,v in px)/n
    vivid=sum(s>=80 and v>=90 for h,s,v in px)/n
    dark=sum(v<55 for h,s,v in px)/n
    diversity=len([k for k,v in hue.items() if v>=n*.035])
    score=round(100*(.44*bright+.46*vivid+.10*diversity/12-.15*dark),3)
    return dict(score=score,bright_fraction=round(bright,4),vivid_fraction=round(vivid,4),dark_fraction=round(dark,4),hue_bins=diversity,dominant_hue=hue.most_common(1)[0][0] if hue else -1)

def get_cleveland(url):
    if not c.valid_https(url,{"openaccess-cdn.clevelandart.org"},".jpg"):raise ValueError("image host")
    req=Request(url,headers={"User-Agent":c.UA,"Accept":"image/jpeg"})
    with urlopen(req,timeout=18) as response:
        p=urlsplit(response.geturl())
        if response.status!=200 or p.scheme!="https" or p.hostname!="openaccess-cdn.clevelandart.org" or p.username or p.password or p.port not in (None,443):raise ValueError("image redirect")
        raw=response.read(10_000_001)
        if not 200<len(raw)<=10_000_000:raise ValueError("image size")
        return raw

def source_pool(provider,known):
    native,ids,urls,labels,hashes=known
    rows={}; evidence={}; errors=Counter()
    if provider=="walters":
        art,ha=w.official_raw_csv("art.csv"); media,hm=w.official_raw_csv("media.csv"); people,hp=w.official_raw_csv("creators.csv")
        evidence={"art.csv":ha,"media.csv":hm,"creators.csv":hp}
        authors={x["id"].strip():x["name"].strip() for x in people if x.get("id") and x.get("name","").strip()}
        for raw,url in w.select_rows(art,media,authors,{f"walters:{n}" for p,n in native if p=="walters"}):
            title=raw.get("Title",""); typ=raw.get("ObjectName","")
            if not prior.old_painting(raw) or OBJECTS.search(title+" "+typ):continue
            if not re.search(r"painting|watercolor|miniature",typ,re.I):continue
            row=w.metadata_record(raw,url,{"width":480,"height":480},authors)
            rows[row["source_identity"]]=(row,{"source":evidence,"date_end_year":raw.get("DateEndYear"),"object_name":typ})
    else:
        lanes=[("colour_"+str(i),term,0) for i,term in enumerate(("landscape","flowers","garden","still life","sea","mountain","village","river","forest","birds","animals","painting"))]
        with ThreadPoolExecutor(max_workers=4) as pool:
            for lane,future in zip(lanes,[pool.submit(c.fetch_lane,l) for l in lanes]):
                try: name,items,url=future.result()
                except Exception as exc:errors[type(exc).__name__]+=1;continue
                for item in items:
                    row,reason=c.normalize(item)
                    if reason:errors[reason]+=1;continue
                    if OBJECTS.search(row["title"]):continue
                    # Older works only, in addition to the provider's explicit CC0 image designation.
                    end=item.get("creation_date_latest")
                    try: year=int(end)
                    except (ValueError,TypeError):continue
                    if not -5000<=year<=1925 or not row.get("date_display"):continue
                    row["image_license_url"]=CC0
                    rows.setdefault(row["source_identity"],(row,{"source_api_url":row["rights_evidence_url"],"source_record_sha256":digest(json.dumps(item,sort_keys=True,ensure_ascii=False).encode()),"share_license_status":item["share_license_status"],"accession_number":item["accession_number"],"date_end_year":year}))
    pool=[]
    for row,ev in rows.values():
        key=(provider,str(row["museum_native_id"]))
        if key in native or row["id"] in ids or row["remote_preview_url"] in urls or semantic(row) in labels:errors["known_identity_or_probable_duplicate"]+=1;continue
        row["pixel_manifest_additive"]=True
        title=row["title"]
        # Priority only; title matching does not prove subject or quality.
        priority=2*bool(SUBJECTS.search(title))-bool(PORTRAIT.search(title))
        pool.append((priority,row,ev))
    pool.sort(key=lambda x:(-x[0],x[1]["source_identity"]))
    return pool,evidence,errors

def acquire(provider,known,target,lookahead):
    candidates,source,errors=source_pool(provider,known)
    def one(candidate):
        priority,row,ev=candidate
        try:
            raw=(prior.strict_image_bytes if provider=="walters" else get_cleveland)(row["remote_preview_url"])
            blob,metrics=prior.webp_photo(raw)
            if digest(blob) in known[4]:raise ValueError("exact_existing_image")
            score=pixel_score(blob)
            row["thumbnail"]={"width":metrics["source_dimensions"][0],"height":metrics["source_dimensions"][1]}
            row["bootstrap_asset"]="assets/museums/thumbs/"+provider+"_"+str(row["id"])+".webp"
            return (row,blob,dict(ev,**metrics,**score,subject_priority=priority))
        except Exception as exc:
            return type(exc).__name__+":"+str(exc)[:65]
    results=[]
    with ThreadPoolExecutor(max_workers=6) as pool:
        for result in pool.map(one,candidates[:lookahead]):
            if isinstance(result,str):errors[result]+=1
            else:results.append(result)
    selected=[]; artist=Counter(); hues=Counter(); seen=set(); seen_urls=set(); seen_labels=set()
    while results and len(selected)<target:
        results.sort(key=lambda x:(-(x[2]["score"]+8*x[2]["subject_priority"]-1.6*hues[x[2]["dominant_hue"]]),x[0]["source_identity"]))
        row,blob,ev=results.pop(0)
        a,t=semantic(row); h=ev["thumbnail_sha256"]
        if h in seen or row["remote_preview_url"] in seen_urls or (a,t) in seen_labels or artist[a]>=8:
            errors["duplicate_or_artist_cap"]+=1;continue
        selected.append((row,blob,ev));seen.add(h);seen_urls.add(row["remote_preview_url"]);seen_labels.add((a,t));artist[a]+=1;hues[ev["dominant_hue"]]+=1
    return selected,{"eligible":len(candidates),"attempted":min(len(candidates),lookahead),"accepted_before_cross_lane_dedup":len(selected),"rejected":dict(errors),"source_checksums":source}

def run(root,out,target=100,lookahead=180):
    if not 1<=target<=100 or not target<=lookahead<=240:raise ValueError("unbounded batch")
    known=inventory(root);out.mkdir(parents=True,exist_ok=True);(out/"thumbs").mkdir(exist_ok=True)
    records=[];evidence=[];report={}; hashes=set(known[4]); labels=set(known[3]); urls=set(known[2]);counts=Counter()
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs={p:pool.submit(acquire,p,known,target,lookahead) for p in ("walters","cleveland")}
        for provider in jobs:
            try:items,stats=jobs[provider].result()
            except Exception as exc:items=[];stats={"provider_error":type(exc).__name__+":"+str(exc)[:180]}
            report[provider]=stats
            for row,blob,ev in items:
                h=digest(blob); label=semantic(row)
                if h in hashes or row["remote_preview_url"] in urls or label in labels:continue
                hashes.add(h);labels.add(label);urls.add(row["remote_preview_url"])
                path=out/"thumbs"/Path(row["bootstrap_asset"]).name
                if path.exists():raise ValueError("asset collision")
                path.write_bytes(blob)
                evidence.append(dict(ev,source_identity=row["source_identity"],museum_source=provider,image_url=row["remote_preview_url"],rights_url=row["rights_evidence_url"],title=row["title"]))
                records.append(row);counts[provider]+=1
    report={"schema":"artdrift.fasttrack43.massive.color.v1","created_utc":datetime.now(timezone.utc).isoformat(),"target":target*2,"counts":dict(counts),"providers":report,"import_ready":len(records),"bytes":sum(x["thumbnail_bytes"] for x in evidence),"evidence":evidence,"historical_52_holds_unchanged":True,"pixel_metric_is_heuristic":True}
    write(out/PACK,records);write(out/AUDIT,report)
    print("MASSIVE_COLOR_ACQUIRED",json.dumps({"counts":dict(counts),"bytes":report["bytes"],"lanes":{k:{a:b for a,b in v.items() if a!="rejected"} for k,v in report["providers"].items()}},ensure_ascii=False),flush=True)
    if not records:raise SystemExit("No qualifying source images")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,default=Path("."));p.add_argument("--out",type=Path,required=True);p.add_argument("--target",type=int,default=100);p.add_argument("--lookahead",type=int,default=180);a=p.parse_args();run(a.root,a.out,a.target,a.lookahead)
