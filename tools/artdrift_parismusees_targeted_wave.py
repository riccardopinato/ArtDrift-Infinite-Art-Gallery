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
from concurrent.futures import ThreadPoolExecutor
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
              "Delacroix","Caillebotte","Courbet","Manet","Sisley",
              "Vernet","Boudin","Corot","Daubigny","Ingres",
              "Fragonard","Chardin","Cézanne","Ziem","Gauguin")
# Independent second vocabulary for the next legal source-acquisition wave.
# Queries are leads only: official painting IDs, inventory and per-image CC0
# validation remain mandatory before any source is added to the app.
SEARCH_WORDS_NEXT=("nature morte","bouquet","fleurs","marine",
                   "intérieur","scène de genre","mythologie","religieux",
                   "atelier","église","histoire","animaux","cheval",
                   "bataille","Berthe Morisot","Gustave Moreau",
                   "Jean Baptiste Greuze","Rosa Bonheur","Édouard Detaille",
                   "Paul Signac","Henri Rousseau","Henri Le Sidaner",
                   "Édouard Vuillard","Maurice Denis","Nicolas Poussin")

# Official municipal-museum and Old Master search leads, not proof of artwork rights.
# These words target distinct Paris collections missed by the first two waves.
# The same strict fieldMusee, inventory, painting, per-media CC0 and SHA gates
# remain decisive. Search results alone never add a museum or artwork.
SEARCH_WORDS_MUSEUMS=(
    "Cognacq", "Carnavalet", "Cernuschi", "Balzac", "Bourdelle",
    "Zadkine", "Galliera", "Victor Hugo", "Leclerc", "Jean Moulin",
    "Restauration", "Révolution", "Régence", "Rococo", "Rocaille",
    "Watteau", "Boucher", "Nattier", "Lancret", "Oudry",
    "Roslin", "Drouais", "Girodet", "Vigée Le Brun", "Antoine Coypel",
)

def search_words_for_wave(wave):
    if wave == 1: return SEARCH_WORDS
    if wave == 2: return SEARCH_WORDS_NEXT
    if wave == 3: return SEARCH_WORDS_MUSEUMS
    raise ValueError("Unsupported Paris Musées source-search wave")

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
def sanitized_api_failure(exc):
    """Emit only safe HTTP status/class. Never return exception body or token."""
    if isinstance(exc,RuntimeError):
        match=re.fullmatch(r"GraphQL HTTP status ([0-9]{3})",str(exc))
        if match:
            return ("HTTP_"+match.group(1) if match.group(1) in
                    {"400","401","403","404","405","429","500","502","503","504"}
                    else "HTTP_OTHER")
        return "RUNTIME_ERROR"
    return "QUERY_VALIDATION_ERROR"


def ids_from_search(result):
    docs=(result.get("searchAPISearch") or {}).get("documents") or []
    ids=[]
    for d in docs:
        if not isinstance(d,dict):continue
        n=d.get("nid_entier_s")
        if isinstance(n,int) and not isinstance(n,bool) and 0<n<1_000_000_000:
            ids.append(str(n))
    return ids

def source_candidates(token,words=SEARCH_WORDS,limit=3200,pages_per_term=4):
    """Page official CC0 search index in four bounded workers, dedup at source.

    A single page of 100 paintings per keyword starved prior waves. Aggregate
    across offsets to uncover new museums and artists in one CI execution.
    Keep at most ~100 index requests, plus up to 160 hydration requests/day.
    """
    cap=max(1,min(5000,limit))
    pages_per_term=max(1,min(5,pages_per_term))
    phrases=[]
    for word in words:
        if not re.fullmatch(r"[A-Za-zÀ-ÿ ]{3,32}",word):
            raise ValueError("Unsafe search term")
        for page in range(pages_per_term):
            phrases.append((word,page*100))
    ids=[]
    seen=set()
    def search(pair):
        word,offset=pair
        query=(SEARCH_TEMPLATE.replace("__TERM__",word)
               .replace("__OFFSET__",str(offset)))
        try:
            return pair,ids_from_search(graphql(query,token)),None
        except (ValueError,RuntimeError) as exc:
            return pair,[],sanitized_api_failure(exc)
    # Request a bounded 12-page block, not all 100 futures at once.
    # A heavily rejected block is an API availability HOLD, not a 0-artwork
    # success. This protects both the official service and the user's quota.
    with ThreadPoolExecutor(max_workers=3) as pool:
        for start in range(0,len(phrases),12):
            batch=phrases[start:start+12]
            errors=Counter()
            for pair,result,error in pool.map(search,batch):
                if error:
                    errors[error]+=1
                    print("PARISMUSEES_SEARCH_HOLD",pair[0],pair[1],error,flush=True)
                for nid in result:
                    if nid not in seen:
                        seen.add(nid)
                        ids.append(nid)
                if result:
                    print("PARISMUSEES_SEARCH",pair[0],"offset",pair[1],
                          "page",len(result),"distinct",len(ids),flush=True)
            if sum(errors.values())>=max(6,(len(batch)*2+2)//3):
                print("PARISMUSEES_OFFICIAL_SEARCH_API_HOLD",
                      json.dumps(dict(errors),sort_keys=True),flush=True)
                raise RuntimeError("PARISMUSEES_OFFICIAL_SEARCH_API_UNAVAILABLE")
            if len(ids)>=cap:break
    return ids[:cap]

def hydrate(token,ids):
    """Hydrate official CC0 media in 20-ID chunks, four parallel requests."""
    slices=[ids[start:start+20] for start in range(0,len(ids),20)]
    def fetch(args):
        idx,piece=args
        query=(HYDRATE_TEMPLATE.replace("__LIMIT__",str(len(piece)))
               .replace("__IDS__",json.dumps(piece)))
        try:
            obj=graphql(query,token).get("nodeQuery") or {}
            rows=obj.get("entities") or []
            return idx,[r for r in rows if isinstance(r,dict)
                 and isinstance(r.get("entityId"),str)
                 and r.get("entityBundle") in (None,"oeuvre")],None
        except (ValueError,RuntimeError) as exc:
            return idx,[],sanitized_api_failure(exc)
    good=[]
    failures=Counter()
    with ThreadPoolExecutor(max_workers=4) as pool:
        for idx,rows,error in pool.map(fetch,enumerate(slices)):
            if error:
                failures[error]+=1
                print("PARISMUSEES_BATCH_HOLD",idx,error,flush=True)
            good.extend(rows)
    if failures and sum(failures.values())*2>=len(slices):
        print("PARISMUSEES_OFFICIAL_HYDRATE_API_HOLD",
              json.dumps(dict(failures),sort_keys=True),flush=True)
        raise RuntimeError("PARISMUSEES_OFFICIAL_HYDRATE_API_UNAVAILABLE")
    print("PARISMUSEES_TARGETED_GRAPHQL_RECORDS",len(good),flush=True)
    return good

def official_museum_name(row):
    field = row.get("fieldMusee")
    if not isinstance(field, dict): return ""
    entity = field.get("entity")
    if not isinstance(entity, dict): return ""
    return str(entity.get("name") or "").strip()


def prioritize_new_museum_candidates(rows, existing_museums):
    """Round-robin verified rights leads from NEW institutions before older ones.

    Only actual converted objects with independent individual-media CC0 and
    WebP proof can become catalog records. An unfamiliar museum name is not
    a licence or an institution-admission decision.
    """
    existing = {str(n).strip().casefold() for n in existing_museums}
    new_museums = {}
    old = []
    for row in rows:
        museum = official_museum_name(row)
        if museum and museum.casefold() not in existing:
            new_museums.setdefault(museum.casefold(), []).append(row)
        else:
            old.append(row)
    result = []
    waiting = sorted(new_museums.items())
    while waiting:
        another = []
        for museum, works in waiting:
            result.append(works.pop(0))
            if works: another.append((museum, works))
        waiting = another
    return result + old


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

def execute(root,target=125,candidate_limit=3200,workers=8,search_wave=1):
    root=Path(root)
    if not previous(root):raise ValueError("Prior verified Paris Musées pack absent")
    old=json.loads((root/PACK).read_text())
    saved=json.loads((root/AUDIT).read_text())
    if not old or len(saved.get("records",[]))!=len(old):
        raise ValueError("Source evidence inconsistent")
    if len(old)>=250:
        print("PARISMUSEES_TARGETED_PREVIOUSLY_IMPORTED",len(old),flush=True)
        return 0
    token=os.environ.get("PARIS_MUSEES_API_KEY","").strip()
    if not token:raise ValueError("Paris Musées secret absent")
    present={w["image_id"] for w in old}
    inventory_set={(w["museum_name"].casefold(),w["museum_native_id"].casefold()) for w in old}
    names_set={(w["title"].strip().casefold(),w["artist_title"].strip().casefold(),
               w["museum_name"].casefold()) for w in old}
    words=search_words_for_wave(search_wave)
    ids=source_candidates(token,words=words,limit=candidate_limit)
    if not ids:
        print("PARISMUSEES_TARGETED_NO_SEARCH_RESULTS_HOLD",flush=True)
        return 0
    rows=hydrate(token,[nid for nid in ids if nid not in present])
    candidates=[x for x in rows if relevant(x)]
    print("PARISMUSEES_TARGETED_VERIFIED_RIGHTS_PAINTING_CANDIDATES",
          len(candidates),flush=True)
    if not candidates:return 0
    if search_wave == 3:
        candidates = prioritize_new_museum_candidates(
            candidates, {work["museum_name"] for work in old})
        new_museum_leads = {
            official_museum_name(item) for item in candidates
            if official_museum_name(item).casefold() not in
                {work["museum_name"].casefold() for work in old}
        }
        print("PARISMUSEES_WAVE3_UNVERIFIED_NEW_MUSEUM_LEADS",
              len(new_museum_leads), "RIGHTS_AND_PIXELS_STILL_REQUIRED",flush=True)
    # Carry forward the old pack and its independently audited SHA bytes.
    new=[]
    newproof=[]
    media={}
    holds=Counter()
    # Bound download work to target*3 qualifying paintings; no 1250-image fanout.
    candidates=candidates[:max(target*3,80)]
    with ThreadPoolExecutor(max_workers=max(1,min(8,workers))) as pool:
        futures=[pool.submit(convert,row) for row in candidates]
        # Preserve museum-first priority while downloads execute in parallel.
        for task in futures:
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
        "schema":f"artdrift.parismusees.individual_media_cc0.targeted_wave{search_wave}.v1",
        "generated_utc":datetime.now(timezone.utc).isoformat(),
        "auth_token_persisted":False,
        "wave2_search_terms":list(words),
        "wave2_search_wave":search_wave,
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
        counts,n=re.subn(rf"const int {name} = \d+;",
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
    p.add_argument("--target",type=int,default=125)
    p.add_argument("--candidate-limit",type=int,default=3200)
    p.add_argument("--workers",type=int,default=8)
    p.add_argument("--search-wave",type=int,choices=(1,2,3),default=1)
    a=p.parse_args()
    execute(a.root,a.target,a.candidate_limit,a.workers,a.search_wave)
