#!/usr/bin/env python3
"""Modern art only: Lenbachhaus CC0 object/download pairs and Paris MAM CC0 media.
Independent bounded lanes, actual decoded WebPs, no changes to historical packs.
"""
import argparse, json, os, re, hashlib, unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin,urlsplit
from urllib.request import Request,urlopen
from bs4 import BeautifulSoup
from artdrift_fasttrack43_walters_wave2 import webp_photo
from artdrift_fasttrack43_color_massive import inventory,pixel_score,semantic
import artdrift_parismusees_verified_import as paris
import artdrift_parismusees_targeted_wave as targeted

ROOT_ID=17000000000
CC0="https://creativecommons.org/publicdomain/zero/1.0/"
HOST="www.lenbachhaus.de"
BASE="https://www.lenbachhaus.de/en/digital/collection-online/detail/"
POLICY="https://www.lenbachhaus.de/en/sharing-and-adapting"
PACK="assets/museums/catalog_fasttrack_modern_lenbachhaus_20261201.json"
AUDIT="docs/evidence/ARTDRIFT_FASTTRACK43_MODERN_20261201.json"
SEEDS=(
"muenchen-englischer-garten-30013450","murnau-schloss-und-kirche-30003895",
"murnau-haeusergruppe-30004374","kochel-verschneite-baeume-30004016",
"murnau-garten-30018589","murnau-landschaft-mit-kahlem-baum-30017617",
"murnau-gruengasse-30003783","improvisation-sintflut-30012094",
"unbenannte-improvisation-30012564","improvisation-klamm-30012318",
"kochel-gerade-strasse-30017628","entwurf-3-zu-komposition-vii-30012463",
"die-kuh-30018706","entwurf-2-zu-komposition-vii-30018582",
"unbenannte-improvisation-i-30012337","rapallo-bucht-30012522",
"im-park-von-st-cloud-herbst-ii-30003127","zubovsky-platz-30031711",
"portraet-einer-malerin-mit-palette-maria-marc-beim-malen-im-schnee-30020402",
"aeffchen-und-mensch-30020403","im-regen-30019619","rehe-in-der-daemmerung-30011568",
"reh-im-walde-ii-30019618","eichbaeumchen-30011570","reh-im-klostergarten-30019620",
"das-aeffchen-30005065","senner-in-der-almhuette-30016957",
"unsere-strasse-in-grau-30021122","gartentor-30031549","hutladen-30021123",
"spaziergang-auf-der-bruecke-30021121","st-germain-bei-tunis-30005067",
"zoologischer-garten-i-30021117","der-bucklige-30011697","liebe-30012028",
"spanierin-30019092","reife-30010471","meditation-auf-goldgrund-30019476",
"skizze-aus-murnau-30012460","fuessen-30031548","stillleben-mit-fruechten-30012464",
"sommerabend-in-murnau-30011699","meditation-das-gebet-30019479",
"bildnis-des-taenzers-alexander-sacharoff-30018179",
"prerowstrom-30006219","bildnis-alexej-von-jawlensky-30017499","in-die-nacht-hinein-30036494",
)
ARTISTS={"Wassily Kandinsky":1944,"Franz Marc":1916,"August Macke":1914,
"Alexej von Jawlensky":1941,"Marianne von Werefkin":1938,"Paul Klee":1940}
WORDS=("Matisse","Derain","Vlaminck","Dufy","Marquet","Friesz","Bonnard","Vuillard","Signac","Delaunay","Valadon","Modigliani","Fauvisme","Cubisme","Kandinsky","Léger","Braque","Picabia","Rouault","Peinture moderne")
def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok,reason):
    if not ok:raise ValueError(reason)
def safe(url,image=False):
    p=urlsplit(url)
    return p.scheme=="https" and p.hostname==HOST and not p.username and not p.password and p.port in (None,443) and not p.fragment and (p.path.startswith("/fileadmin/") if image else "/detail/" in p.path)
def fetch(url,image=False):
    require(safe(url,image),"BAD_SOURCE_HOST")
    cap=15_000_000 if image else 3_000_000
    with urlopen(Request(url,headers={"User-Agent":"ArtDrift-ModernOpenAccess/1.0","Accept":"image/jpeg,image/png" if image else "text/html"}),timeout=22) as r:
        require(r.status==200 and safe(r.geturl(),image),"BAD_SOURCE_REDIRECT")
        data=r.read(cap+1)
        require(0<len(data)<=cap,"SOURCE_SIZE")
        return data
def text(s):return " ".join(s.split())
def field(soup,names,following):
    # Work-page labels are actual rendered fields; reject unbounded prose guesses.
    for el in soup.find_all(string=True):
        if text(str(el)).rstrip(":") not in names:continue
        parent=el.parent
        for anchor in (parent,parent.parent):
            sib=anchor.find_next_sibling()
            if sib:
                v=text(sib.get_text(" ",strip=True))
                if v and len(v)<=300 and v not in following:return v
    raw="\n".join(text(s) for s in soup.stripped_strings)
    for name in names:
        m=re.search(r"(?:^|\n)"+re.escape(name)+r":?\n([^\n]+)",raw)
        if m and m.group(1) not in following:return m.group(1)
    return ""
def parse_page(html,url):
    soup=BeautifulSoup(html,"html.parser")
    h=soup.find("h1");require(h is not None,"NO_OBJECT_TITLE")
    heading=text(h.get_text(" ",strip=True))
    author=next((x for x in ARTISTS if heading.endswith("by "+x) or heading.endswith("von "+x)),None)
    require(author is not None,"UNVERIFIED_ARTIST")
    title=re.sub(r"\s+(?:by|von)\s+"+re.escape(author)+r"$","",heading).strip()
    require(bool(title),"NO_TITLE")
    # Only the main work's license and download, before its Details heading.
    license_ok=False; download=[]
    for el in h.find_all_next(["a","h2"]):
        if el.name=="h2" and text(el.get_text(" ",strip=True)).lower() in ("details","detailinformationen"):break
        if el.name!="a":continue
        href=urljoin(url,el.get("href",""))
        label=text(el.get_text(" ",strip=True))
        if href in (CC0,CC0+"deed.de",CC0+"deed.en") and label.startswith("CC0 1.0"):license_ok=True
        if safe(href,True) and ("Bild speichern" in label or "Download" in label or el.has_attr("download") or "Bild speichern" in str(el.get("title",""))):download.append(href)
    require(license_ok,"NO_INDIVIDUAL_CC0")
    require(len(set(download))==1,"NO_UNAMBIGUOUS_LICENSED_DOWNLOAD")
    date=field(soup,{"Date","Datierung"},{"Classification","Klassifikation","Medium"})
    classification=field(soup,{"Classification","Klassifikation"},{"Medium","Material / Technik","Dimensions"})
    medium=field(soup,{"Medium","Material / Technik","Material/Technik"},{"Dimensions","Maße","Signature and inscriptions"})
    accession=field(soup,{"Inventory number","Inventarnummer"},{"Acquisition","Erwerb"})
    credit=field(soup,{"Credit line","Creditline"},{"Citation / Permalink","Tags"})
    years=[int(y) for y in re.findall(r"\b(?:18[7-9]\d|19[0-5]\d)\b",date)]
    require(years and max(years)<=min(1955,ARTISTS[author]),"MODERN_DATE_NOT_VERIFIED")
    require(classification.casefold() in ("gemälde","painting"),"NOT_PAINTING")
    require(accession and medium and len(accession)<=80,"MISSING_OBJECT_FIELDS")
    require(not re.search(r"©|copyright|rechtsnachfolge",credit,re.I),"AMBIGUOUS_CREDIT_RIGHTS")
    native=re.search(r"-(\d+)$",urlsplit(url).path).group(1)
    return title,author,date,medium,accession,credit,download[0],native

def lenbach(known):
    def one(slug):
        url=BASE+slug
        try:
            html=fetch(url);title,author,date,medium,accession,credit,image,native=parse_page(html,url)
            app_id=ROOT_ID+int(native)
            row={"id":app_id,"museum_source":"lenbachhaus","museum_name":"Lenbachhaus",
                 "museum_native_id":native,"source_identity":"lenbachhaus:"+native,"image_id":native,
                 "title":title,"artist_title":author,"date_display":date,"medium_display":medium,
                 "credit_line":credit or "Städtische Galerie im Lenbachhaus und Kunstbau München",
                 "artwork_type_title":"Painting","is_public_domain":True,"pixel_manifest_additive":True,
                 "rights_license":"CC0","image_license_url":CC0,"rights_evidence_url":url,
                 "remote_museum_url":url,"remote_preview_url":image,"remote_full_url":image,
                 "rights_review_reference":AUDIT,"image_attribution":author+" — "+title+" — Lenbachhaus (CC0)",
                 "image_modifications":"Resized and encoded as WebP",
                 "bootstrap_asset":"assets/museums/thumbs/lenbachhaus_"+str(app_id)+".webp"}
            raw=fetch(image,True);blob,ev=webp_photo(raw)
            row["thumbnail"]={"width":ev["source_dimensions"][0],"height":ev["source_dimensions"][1]}
            return row,blob,dict(ev,**pixel_score(blob),official_page_sha256=sha(html),official_image_url=image,official_object_url=url,accession=accession,artist_death_year=ARTISTS[author],photo_license=CC0,source_policy=POLICY)
        except Exception as e:return type(e).__name__+":"+str(e)[:90]
    with ThreadPoolExecutor(max_workers=4) as pool:out=list(pool.map(one,SEEDS))
    return [x for x in out if not isinstance(x,str)],{"leads":len(SEEDS),"holds":dict(Counter(x for x in out if isinstance(x,str)))}

def paris_modern(root,known):
    token=os.environ.get("PARIS_MUSEES_API_KEY","").strip()
    if not token:return [],{"blocked":"PARIS_MUSEES_API_KEY_UNAVAILABLE"}
    try:
        ids=targeted.source_candidates(token,words=WORDS,limit=800,pages_per_term=1)
        old_ids={str(r["image_id"]) for r in json.loads((root/paris.PACK).read_text())}
        candidates=targeted.hydrate(token,[x for x in ids if x not in old_ids])
    except Exception as e:return [],{"blocked":type(e).__name__}
    selected=[]
    for x in candidates:
        name=targeted.official_museum_name(x).casefold().replace("’","'")
        d=x.get("fieldDateProduction") or {};start=d.get("startYear");end=d.get("endYear") or start
        if "musée d'art moderne" not in name or not isinstance(start,int) or not isinstance(end,int) or not 1870<=start<=end<=1955 or not targeted.relevant(x):continue
        selected.append(x)
    def one(node):
        try:
            row,blob,ev=paris.convert(node)
            return row,blob,dict(ev,thumbnail_sha256=sha(blob),thumbnail_bytes=len(blob),**pixel_score(blob))
        except Exception as e:return paris.hold_category(e)
    with ThreadPoolExecutor(max_workers=4) as pool:out=list(pool.map(one,selected[:200]))
    return [x for x in out if not isinstance(x,str)],{"search_ids":len(ids),"hydrated":len(candidates),"modern_museum_candidates":len(selected),"holds":dict(Counter(x for x in out if isinstance(x,str)))}

def integrate(root):
    root=Path(root);known=inventory(root)
    with ThreadPoolExecutor(max_workers=2) as pool:
        a=pool.submit(lenbach,known);b=pool.submit(paris_modern,root,known)
        lanes=[("lenbachhaus",*a.result()),("parismusees",*b.result())]
    counts=Counter();audit=[];selected={};stats={}
    natives,ids,urls,labels,hashes=known
    for provider,items,report in lanes:
        stats[provider]=report
        for row,blob,ev in sorted(items,key=lambda z:(-z[2]["score"],z[0]["id"])):
            key=(provider,str(row["museum_native_id"]))
            label=semantic(row);dest=root/row["bootstrap_asset"];h=sha(blob)
            if key in natives or row["id"] in ids or row["remote_preview_url"] in urls or label in labels or h in hashes or dest.exists():continue
            if counts[provider]>=100:break
            require(row["rights_license"]=="CC0" and row["image_license_url"]==CC0 and h==ev["thumbnail_sha256"],"RIGHTS_OR_HASH")
            natives.add(key);ids.add(row["id"]);urls.add(row["remote_preview_url"]);labels.add(label);hashes.add(h)
            dest.write_bytes(blob);selected.setdefault(provider,[]).append(row);counts[provider]+=1
            audit.append(dict(ev,source_identity=row["source_identity"],title=row["title"],museum=row["museum_name"],asset=row["bootstrap_asset"]))
    print("MODERN_LANE_SOURCE_AUDIT",json.dumps({"counts":dict(counts),"lanes":stats},ensure_ascii=False),flush=True)
    require(sum(counts.values())>0,"NO_MODERN_IMAGES_VERIFIED")
    def write(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    if counts["parismusees"]:
        old=json.loads((root/paris.PACK).read_text());old_ev=json.loads((root/paris.AUDIT).read_text())
        require(len(old)+counts["parismusees"]<=200,"PARIS_PACK_LIMIT")
        write(root/paris.PACK,old+selected["parismusees"])
        old_ev["records"]+= [x for x in audit if x["museum"]!="Lenbachhaus"]
        old_ev["verified_official_cc0_images"]=len(old)+counts["parismusees"]
        old_ev["verified_distinct_museums"]=len({r["museum_name"] for r in old+selected["parismusees"]})
        write(root/paris.AUDIT,old_ev)
    if counts["lenbachhaus"]:write(root/PACK,selected["lenbachhaus"])
    write(root/AUDIT,{"schema":"artdrift.fasttrack43.modern.v1","created_utc":datetime.now(timezone.utc).isoformat(),"counts":dict(counts),"lanes":stats,"records":audit,"webp_bytes":sum(x["thumbnail_bytes"] for x in audit),"walters_cleveland_added":0,"wave1b_52_hold_unchanged":True})
    print("MODERN_REAL_IMPORT",dict(counts),"bytes",sum(x["thumbnail_bytes"] for x in audit),flush=True)
    return counts

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,default=Path("."));a=p.parse_args();integrate(a.root)
