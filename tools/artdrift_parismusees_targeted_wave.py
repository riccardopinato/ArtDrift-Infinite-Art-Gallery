#!/usr/bin/env python3
"""Paris Musées incremental CC0 old-master paintings from official search index.

The original 1250-row generic nodeQuery returned 1206 non-paintings.
This targeted wave asks the official full-text API for French painting terms,
hydrates only objects with an explicitly free individual image, then requires
the same strict CC0 per-media gate, true decoded WebP, SHA256, inventory,
dated painting and official museum identity as the first verified wave.

All credentials stay exclusively in GitHub Actions' secret environment.
No source access through third-party proxies, image mirrors or guessed licences.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import time
from artdrift_parismusees_probe import graphql
from artdrift_parismusees_verified_import import (
    PACK,AUDIT,COUNTS,previous,convert,official_cc0_media,hold_category
)

SEARCH_WORDS=("peinture","tableau","portrait","paysage",
              "huile","aquarelle","Monet","Renoir","Pissarro",
              "Delacroix","Caillebotte","Courbet","Manet","Sisley")
SEARCH_TEMPLATE='''query ArtDriftParisMuseesCC0PaintingSearch {
 searchAPISearch(index_id:"collections"
    fulltext:{keys:["__TERM__"],conjunction:"AND"}
    conditions:[
      {name:"type_contenu_chaine_s",value:"oeuvre"},
      {name:"image_libre_bool_s",value:"true"}
    ]
    range:{offset:__OFFSET__,limit:100}) {
   documents {... on CollectionsDoc {nid_entier_s}}
 }
}'''
HYDRATE_TEMPLATE='''query ArtDriftParisMuseesCC0Hydrate {
 nodeQuery(limit:__LIMIT__,filter:{conditions:[
   {field:"type",value:["oeuvre"]},
   {field:"nid",value:__IDS__,operator:IN},
   {field:"field_visuels.entity.field_image_libre",value:["1"]}
 ]}) {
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
def ids_from_search(result):
    docs=(result.get("searchAPISearch") or {}).get("documents") or []
    ids=[]
    for d in docs:
        if not isinstance(d,dict):continue
        n=d.get("nid_entier_s")
        if isinstance(n,int) and not isinstance(n,bool) and 0<n<1_000_000_000:
            ids.append(str(n))
    return ids

def source_candidates(token,words=SEARCH_WORDS,limit=800):
    ids=[]
    for word in words:
        if not re.fullmatch(r"[A-Za-zÀ-ÿ ]{3,32}",word):
            raise ValueError("Unsafe search term")
        query=SEARCH_TEMPLATE.replace("__TERM__",word).replace("__OFFSET__","0")
        try:
            candidate=ids_from_search(graphql(query,token))
            for nid in candidate:
                if nid not in ids:ids.append(nid)
            print("PARISMUSEES_SEARCH",word,"new_candidates",len(candidate),
                  "distinct",len(ids),flush=True)
        except (ValueError,RuntimeError) as exc:
            print("PARISMUSEES_SEARCH_HOLD",word,type(exc).__name__,flush=True)
        if len(ids)>=limit:break
        time.sleep(0.6)
    return ids[:limit]

def hydrate(token,ids):
    good=[]
    for start in range(0,len(ids),20):
        piece=ids[start:start+20]
        query=(HYDRATE_TEMPLATE.replace("__LIMIT__",str(len(piece)))
               .replace("__IDS__",json.dumps(piece)))
        try:
            obj=graphql(query,token).get("nodeQuery") or {}
            rows=obj.get("entities") or []
            good.extend([r for r in rows if isinstance(r,dict) and
                isinstance(r.get("entityId"),str) and
                r.get("entityBundle") in (None,"oeuvre")])
        except (ValueError,RuntimeError) as exc:
            print("PARISMUSEES_BATCH_HOLD",start//20,type(exc).__name__,flush=True)
        time.sleep(0.3)
    print("PARISMUSEES_TARGETED_GRAPHQL_RECORDS",len(good),flush=True)
    return good

def relevant(row):
    if not official_cc0_media(row):return False
    types=row.get("fieldOeuvreTypesObjet") or []
    kinds=[str((t.get("entity") or {}).get("name") or "").strip().casefold()
           for t in types if isinstance(t,dict)]
    if not any(k in {"peinture","tableau","painting"} for k in kinds):
        return False
    d=row.get("fieldDateProduction") or {}
    y=d.get("startYear") if isinstance(d,dict) else None
    if not isinstance(y,int) or y<1000 or y>1955:return False
    if not row.get("fieldOeuvreNumInventaire"):return False
    return True

def execute(root,target=50,candidate_limit=800,workers=4):
    root=Path(root)
    if not previous(root):raise ValueError("Prior verified Paris Musées pack absent")
    old=json.loads((root/PACK).read_text())
    saved=json.loads((root/AUDIT).read_text())
    if not old or len(saved.get("records",[]))!=len(old):
        raise ValueError("Source evidence inconsistent")
    if len(old)>=target+1:
        print("PARISMUSEES_TARGETED_PREVIOUSLY_IMPORTED",len(old),flush=True)
        return 0
    token=os.environ.get("PARIS_MUSEES_API_KEY","").strip()
    if not token:raise ValueError("Paris Musées secret absent")
    present={w["image_id"] for w in old}
    inventory_set={(w["museum_name"].casefold(),w["museum_native_id"].casefold()) for w in old}
    names_set={(w["title"].strip().casefold(),w["artist_title"].strip().casefold(),
               w["museum_name"].casefold()) for w in old}
    ids=source_candidates(token,limit=candidate_limit)
    if not ids:
        print("PARISMUSEES_TARGETED_NO_SEARCH_RESULTS_HOLD",flush=True)
        return 0
    rows=hydrate(token,[nid for nid in ids if nid not in present])
    candidates=[x for x in rows if relevant(x)]
    print("PARISMUSEES_TARGETED_VERIFIED_RIGHTS_PAINTING_CANDIDATES",
          len(candidates),flush=True)
    if not candidates:return 0
    # Carry forward the old pack and its independently audited SHA bytes.
    new=[]
    newproof=[]
    media={}
    holds=Counter()
    # Bound download work to target*3 qualifying paintings; no 1250-image fanout.
    candidates=candidates[:max(target*3,80)]
    with ThreadPoolExecutor(max_workers=max(1,min(4,workers))) as pool:
        futures=[pool.submit(convert,row) for row in candidates]
        for task in as_completed(futures):
            try:
                art,blob,proof=task.result()
                if len(new)>=target:continue
                nid=art["image_id"]
                pair=(art["museum_name"].casefold(),art["museum_native_id"].casefold())
                same=(art["title"].strip().casefold(),art["artist_title"].strip().casefold(),
                      art["museum_name"].casefold())
                if nid in present or pair in inventory_set or same in names_set:
                    holds["ALREADY_PRESENT"]+=1
                    continue
                present.add(nid)
                inventory_set.add(pair)
                names_set.add(same)
                new.append(art)
                newproof.append(proof)
                media[art["bootstrap_asset"]]=blob
            except Exception as exc:
                holds[hold_category(exc)]+=1
    if not new:
        print("PARISMUSEES_TARGETED_NO_NEW_VERIFIED_REAL_IMAGES_HOLD",
              "hold_categories",json.dumps(dict(holds),sort_keys=True),flush=True)
        return 0
    combined=sorted(old+new,key=lambda w:w["id"])
    all_proofs=saved["records"]+newproof
    if len({x["source_identity"] for x in combined})!=len(combined):
        raise ValueError("Duplicate museum source identities")
    for path,bits in media.items():
        dest=root/path
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(bits)
        if hashlib.sha256(dest.read_bytes()).digest()!=hashlib.sha256(bits).digest():
            raise ValueError("Source-backed WebP bytes changed after write")
    saved.update({
        "schema":"artdrift.parismusees.individual_media_cc0.targeted_wave2.v1",
        "generated_utc":datetime.now(timezone.utc).isoformat(),
        "auth_token_persisted":False,
        "wave2_search_terms":list(SEARCH_WORDS),
        "wave2_candidate_ids":len(ids),
        "wave2_rights_painting_candidates":len(candidates),
        "wave2_net_new":len(new),
        "verified_official_cc0_images":len(combined),
        "verified_distinct_museums":len({w["museum_name"] for w in combined}),
        "records":all_proofs,
        "wave2_hold_categories":dict(holds),
    })
    # Write catalog+proofs after every actual binary has been verified.
    (root/PACK).write_text(json.dumps(combined,ensure_ascii=False,indent=2)+"\n")
    (root/AUDIT).write_text(json.dumps(saved,ensure_ascii=False,indent=2)+"\n")
    cp=root/COUNTS
    counts=cp.read_text()
    for name in ("fastTrackParisMuseesNetNewCount",
                 "fastTrackParisMuseesPinnedCount"):
        counts,n=re.subn(rf"const int {name} = \\d+;",
                         f"const int {name} = {len(combined)};",counts)
        if n!=1: raise ValueError("Missing or repeated cumulative Flutter count")
    cp.write_text(counts)
    print("PARISMUSEES_TARGETED_NEW_CC0_WEBP_IN_APP",len(new),
          "cumulative",len(combined),"institutions",saved["verified_distinct_museums"],
          flush=True)
    return len(new)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path("."))
    p.add_argument("--target",type=int,default=50)
    p.add_argument("--candidate-limit",type=int,default=800)
    p.add_argument("--workers",type=int,default=4)
    a=p.parse_args()
    execute(a.root,a.target,a.candidate_limit,a.workers)
