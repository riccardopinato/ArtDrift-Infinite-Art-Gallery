#!/usr/bin/env python3
"""Read-only authenticated GraphQL author-relationship type audit, no writes."""
import os,json,re
from artdrift_parismusees_probe import graphql

def typename(t):
    for _ in range(8):
        if not isinstance(t,dict):return ""
        if isinstance(t.get("name"),str):return t["name"]
        t=t.get("ofType")
    return ""
FIELD="name type { kind name ofType { kind name ofType { kind name ofType {kind name} } } }"
def describe(token,name):
    assert re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,80}",name)
    query='{ __type(name:"'+name+'") { name kind fields { '+FIELD+' } } }'
    result=graphql(query,token).get("__type") or {}
    fields={f["name"]:typename(f["type"]) for f in result.get("fields") or [] if isinstance(f,dict) and isinstance(f.get("name"),str)}
    print("PARIS_SCHEMA_TYPE",json.dumps({"type":name,"fields":fields},ensure_ascii=False),flush=True)
    return fields
def main():
    token=os.environ.get("PARIS_MUSEES_API_KEY","").strip()
    if not token:raise RuntimeError("SECRET_ABSENT")
    top=describe(token,"NodeOeuvre")
    names=[k for k in top if "auteur" in k.casefold() or "artiste" in k.casefold() or "creator" in k.casefold()]
    print("PARIS_AUTHOR_FIELD_PATHS",json.dumps(names),flush=True)
    types=set()
    for name in names:
        ref=top[name]
        if ref not in ("String","Int","ID","Boolean","Float") and ref!="NodeOeuvre":types.add(ref)
    for name in sorted(types):
        fields=describe(token,name)
        for key in ("entity","target","reference"):
            ref=fields.get(key)
            if ref and ref not in ("String","Int","ID","Boolean","Float") and ref not in types:
                describe(token,ref)
    deeper=describe(token,"FieldAuteurFieldAuteurAuteur")
    if deeper.get("entity"):
        try:
            describe(token,deeper["entity"])
        except RuntimeError:
            print("PARIS_NESTED_AUTHOR_DETAIL_HOLD_HTTP",flush=True)
    query='''query ArtDriftOfficialMAMAuthorRelation {
      nodeById(id:"205906") {
        ... on NodeOeuvre {
          entityId title fieldAuteurNotice { value }
          fieldOeuvreAuteurs { entity {
            ... on Auteur {
              fieldAuteurAttribution
              fieldAuteurAuteur { entity { entityLabel } }
            }
          } }
        }
      }
    }'''
    try:
        data=graphql(query,token).get("nodeById") or {}
        print("PARIS_OFFICIAL_AUTHOR_SAMPLE",json.dumps(data,ensure_ascii=False)[:1500],flush=True)
    except (ValueError,RuntimeError) as e:
        print("PARIS_OFFICIAL_AUTHOR_SAMPLE_HOLD",type(e).__name__,flush=True)
    print("PARIS_AUTHOR_SCHEMA_SOURCE_ONLY_COMPLETE",len(names),flush=True)
if __name__=="__main__":main()
