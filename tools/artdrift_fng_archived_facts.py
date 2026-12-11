#!/usr/bin/env python3
"""Read just the factual fields of 17 identified FNG museum object records.

A match in an archived Finnish National Gallery Dublin Core export does not
give rights to the underlying painting or reproduced image. No publication.
"""
import argparse
import hashlib
import json
from pathlib import Path
from artdrift_fng_archived_crosswalk import canon, ARCHIVE_COMMIT

FACT_FIELDS=("title","creator","date","type","identifier","rights","language")
def small_values(value,limit=5):
    out=[]
    def visit(x,depth=0):
        if len(out)>=limit or depth>3:
            return
        if isinstance(x,str):
            if 0<len(x)<=240:
                out.append(x)
        elif isinstance(x,(int,float)):
            out.append(str(x))
        elif isinstance(x,list):
            for item in x[:limit]:
                visit(item,depth+1)
        elif isinstance(x,dict):
            preferred=("value","id","name","label","text","title",
                       "fi","sv","en","content","date","when")
            for key in preferred:
                if key in x:
                    visit(x[key],depth+1)
                    if len(out)>=limit: break
            if len(out)<limit:
                for key,child in x.items():
                    if key not in preferred and key not in {"uri","si","@id","href"}:
                        visit(child,depth+1)
                        if len(out)>=limit: break
    visit(value)
    return list(dict.fromkeys(out))[:limit]

def facts(document,crosswalk):
    if not isinstance(document,dict) or not isinstance(document.get("descriptionSet"),list):
        raise ValueError("Unexpected archived museum metadata schema")
    series=document["descriptionSet"]
    report=[]
    for match in crosswalk.get("matches",[]):
        acc=match["key"]
        indexes=set()
        for occurrence in match.get("archived_metadata_occurrences",[]):
            path=occurrence.get("source_path","").split("/")
            if len(path)>=3 and path[0]=="descriptionSet" and (
                    "identifier" in path) and path[1].isdigit():
                indexes.add(int(path[1]))
        filtered=[]
        for index in sorted(indexes)[:8]:
            if index>=len(series) or not isinstance(series[index],dict):
                raise ValueError("Archived source record reference invalid")
            item=series[index]
            ids=small_values(item.get("identifier"))
            if not any(canon(v)==acc for v in ids):
                continue
            row={key:small_values(item.get(key)) for key in FACT_FIELDS if key in item}
            filtered.append({"record_index":index,"source_fields":row,
                             "original_record_field_names":sorted(map(str,item.keys()))[:80],
                             "field_type_shapes":{key:type(item.get(key)).__name__
                                                   for key in FACT_FIELDS if key in item},
                             "id_exactly_verified":True})
        if not filtered:
            raise ValueError("Crosswalk cannot reproduce original accession")
        report.append({
            "inventory_number":match["claims"][0]["source_accession"],
            "museum_file_claims":match["claims"],
            "archival_object_records":filtered,
            "status":"HOLD_CURRENT_OFFICIAL_OBJECT_AND_ARTWORK_IMAGE_LICENSE",
        })
    return {
        "schema":"artdrift.fng.archived_factual_objects.v1",
        "archive_commit":ARCHIVE_COMMIT,
        "distinct_inventory_records":len(report),
        "rows":report,
        "app_visible_artworks_added":0,
        "image_bytes_downloaded":0,
        "commercial_release_approved":False,
    }

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",required=True,type=Path)
    parser.add_argument("--crosswalk",required=True,type=Path)
    parser.add_argument("--out",required=True,type=Path)
    opt=parser.parse_args()
    raw=opt.archive.read_bytes()
    cross=json.loads(opt.crosswalk.read_text())
    if cross["schema"]!="artdrift.fng.archived_accession_crosswalk.v1":
        raise ValueError("Wrong pinned source crosswalk")
    if hashlib.sha256(raw).hexdigest()!=cross["archived_source_sha256"]:
        raise ValueError("Archived data changed since source matching")
    results=facts(json.loads(raw),cross)
    if results["distinct_inventory_records"]!=cross["accession_keys_matched"]:
        raise ValueError("Unexpected FNG accession crosswalk drift")
    opt.out.parent.mkdir(parents=True,exist_ok=True)
    opt.out.write_text(json.dumps(results,indent=2,ensure_ascii=False)+"\n")
    print("FNG_OBJECT_FACTS",results["distinct_inventory_records"],
          "app_integrated",results["app_visible_artworks_added"])

if __name__=="__main__":
    main()
