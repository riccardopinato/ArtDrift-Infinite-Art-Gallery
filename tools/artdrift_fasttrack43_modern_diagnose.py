#!/usr/bin/env python3
"""Read-only live object-page structure and Paris CC0 source diagnostics.
No license guessed, images downloaded, assets modified, or user credentials printed.
"""
from collections import Counter
import os,json,re
from urllib.parse import urljoin,urlsplit
from bs4 import BeautifulSoup
import artdrift_fasttrack43_modern as m
import artdrift_parismusees_targeted_wave as paris
from artdrift_parismusees_verified_import import official_cc0_media
def page(slug):
    url=m.BASE+slug
    try:
        raw=m.fetch(url)
        soup=BeautifulSoup(raw,"html.parser")
        h=soup.find("h1")
        print("LENBACH_SOURCE_PAGE",json.dumps({"slug":slug,"bytes":len(raw),"h1":h.get_text(" ",strip=True)[:170] if h else None,"CC0_links":[{"host":urlsplit(a.get("href","")).hostname,"path":urlsplit(a.get("href","")).path[:100],"text":a.get_text(" ",strip=True)[:80]} for a in soup.select("a[href]") if "creativecommons" in a.get("href","")][:3],"image_link_anchors":[{"path":urlsplit(urljoin(url,a.get("href",""))).path[:150],"text":a.get_text(" ",strip=True)[:80],"download":a.has_attr("download")} for a in soup.select("a[href]") if "fileadmin/" in a.get("href","") or "Bild speichern" in a.get_text(" ",strip=True)][:6],"image_elements":[{"src":(im.get("src") or "")[:160],"data-src":(im.get("data-src") or "")[:160]} for im in soup.select("img")[:4]],"headings":[(x.name,x.get_text(" ",strip=True)[:80]) for x in soup.select("h2")[:8]],"has_cc0":b"CC0 1.0" in raw},ensure_ascii=False),flush=True)
        try:
            r=m.parse_page(raw,url)
            print("LENBACH_PARSE_ACCEPT",slug,r[0],r[6][:160],flush=True)
        except Exception as e:
            print("LENBACH_PARSE_HOLD",slug,str(e)[:120],flush=True)
    except Exception as e:
        print("LENBACH_FETCH_HOLD",slug,type(e).__name__,str(e)[:110],flush=True)
def par():
    token=os.environ.get("PARIS_MUSEES_API_KEY","").strip()
    if not token:return print("PARIS_STATUS","MISSING_REPOSITORY_SECRET",flush=True)
    ids=paris.source_candidates(token,words=("Dufy","Matisse","Derain"),limit=180,pages_per_term=1)
    rows=paris.hydrate(token,ids)
    museums=Counter(paris.official_museum_name(r) for r in rows)
    mam=[r for r in rows if "art moderne" in paris.official_museum_name(r).casefold()]
    rights=Counter()
    for r in mam:
        v=r.get("fieldDateProduction") or {}
        d=v.get("startYear")
        right=bool(official_cc0_media(r))
        rights[f"year_{'ok' if isinstance(d,int) and 1870<=d<=1955 else 'hold'}_media_{right}"]+=1
    relevant=[r for r in mam if paris.relevant(r)]
    attempts=[]
    import artdrift_parismusees_verified_import as core
    for r in relevant[:4]:
        try:
            record,blob,proof=core.convert(r)
            attempts.append({"id":r.get("entityId"),"status":"ADMITTED","bytes":len(blob)})
        except Exception as e:
            attempts.append({"id":r.get("entityId"),"status":core.hold_category(e)})
    availability=Counter()
    examples=[]
    for r in relevant:
        fields={
            "title":bool(r.get("title")),
            "artist":bool(r.get("fieldCartelAuteur")),
            "inventory":bool(r.get("fieldOeuvreNumInventaire")),
            "adlib":bool(r.get("fieldLrefAdlib")),
            "image_cc0":bool(official_cc0_media(r)),
        }
        availability[tuple((k,v) for k,v in fields.items())]+=1
        if len(examples)<8:examples.append({"nid":r.get("entityId"),"flags":fields,"adlib_type":type(r.get("fieldLrefAdlib")).__name__,"inventory_prefix":str(r.get("fieldOeuvreNumInventaire") or "")[:45],"author_prefix":str(r.get("fieldCartelAuteur") or "")[:45]})
    print("PARIS_DIAGNOSTIC",json.dumps({"search_ids":len(ids),"hydrated":len(rows),"museums":museums.most_common(12),"mam_all":len(mam),"mam_rights":rights,"relevant_paintings":len(relevant),"convert_samples":attempts,"field_matrix":[{"flags":dict(k),"count":v} for k,v in availability.items()],"record_examples":examples},ensure_ascii=False),flush=True)
if __name__=="__main__":
    for slug in (m.SEEDS[2],m.SEEDS[11],m.SEEDS[18]):page(slug)
    par()
