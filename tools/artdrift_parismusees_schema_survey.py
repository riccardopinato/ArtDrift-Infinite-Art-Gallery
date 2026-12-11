#!/usr/bin/env python3
"""Read official authenticated GraphQL schema to design a CC0-only paintings importer.

No artworks downloaded, no guessed licence fields, no secrets written.
Three bounded batches of introspection from own Paris Musées account. Source
schema names/types are public and can safely be persisted to Actions artifact.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import time
from artdrift_parismusees_probe import graphql

TYPE='''kind name ofType { kind name ofType { kind name ofType {
kind name ofType { kind name } } } }'''
FIELDS='''name type { KIND }'''.replace('KIND',TYPE)
INTROSPECT='''{ __schema {queryType{name}} oeuvre:__type(name:"NodeOeuvre") {
  name kind fields { FIELDS } } }'''.replace('FIELDS',FIELDS)
DETAIL='''{ %s }'''
DEF='''%s:__type(name:"%s") { name kind fields {
  name type { TYPE } }
}'''.replace('TYPE',TYPE)
SEE=('fieldMusee','fieldVisuels','fieldHdVisuel','fieldOeuvreNumInventaire',
     'fieldOeuvreAuteurs','fieldOeuvreTypesObjet','fieldDateProduction',
     'fieldMateriauxTechnique','fieldOeuvreTitres','fieldLrefAdlib',
     'fieldCartelAuteur','fieldCartelDatation','fieldCartelDenominationTitre')
INCLUDE_HINT=('entity','name','url','credit','copyright','licence','license',
              'file','uri','image','visuel','date','year','musee','title','nid',
              'id','filename','public','rights','field','fichier','cc0','vignette')

def unwrap(t):
    current=t
    for _ in range(7):
        if not isinstance(current,dict): return None
        name=current.get('name')
        if name: return name
        current=current.get('ofType')
    return None

def compact(t,limit=90):
    name=t.get('name')
    fields=t.get('fields') or []
    return {'name':name,'kind':t.get('kind'),
            'fields':{f['name']:{'type':unwrap(f.get('type')),
                    'args':{a['name']:unwrap(a.get('type')) for a in f.get('args') or []}}
                      for f in fields[:limit] if isinstance(f,dict) and f.get('name')},
            'enum_values':[z['name'] for z in (t.get('enumValues') or [])
                           if isinstance(z,dict) and 'name' in z][:80]}

def run(out):
    token=os.environ.get('PARIS_MUSEES_API_KEY','').strip()
    if not token:
        raise ValueError('Paris Musées GitHub secret not configured')
    first=graphql(INTROSPECT,token)
    initial=first.get('oeuvre')
    if not isinstance(initial,dict) or not initial.get('fields'):
        raise ValueError('Authenticated official NodeOeuvre GraphQL schema unavailable')
    root=first.get('__schema',{}).get('queryType',{}).get('name')
    if not isinstance(root,str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,80}',root):
        raise ValueError('No valid GraphQL Query type')
    known={'NodeOeuvre':compact(initial,300)}
    seeds={root}
    fields=known['NodeOeuvre']['fields']
    for key in SEE:
        if key in fields and fields[key]['type'] not in {None,'String','Int','Boolean','Float','ID'}:
            seeds.add(fields[key]['type'])
    def batch(names):
        valid=[x for x in sorted(names) if re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,80}',x)]
        # Paris Musées GraphQL may reject multi-alias introspection:
        # isolate each safe type lookup, and keep the first confirmed schema.
        # At most 35 additional authenticated POSTs in this one-time survey.
        for name in valid[:22]:
            query=DETAIL % (DEF % ('only',name))
            for attempt in range(2):
                try:
                    result=graphql(query,token)
                    value=result.get('only')
                    if isinstance(value,dict):
                        known[name]=compact(value,150)
                    break
                except (ValueError,RuntimeError):
                    if attempt==0:
                        time.sleep(6)
                    else:
                        print('PARISMUSEES_SCHEMA_FIELD_HOLD',name,flush=True)
            time.sleep(2)
    time.sleep(3)
    batch(seeds)
    # Go one more level for media/image entities and field relations.
    more=set()
    for name,item in list(known.items()):
        for field,info in item.get('fields',{}).items():
            if name==root and field not in {'nodeQuery','nodeById'}: continue
            if name!='NodeOeuvre' and name!=root and not any(
                 hint in field.lower() for hint in INCLUDE_HINT): continue
            ref=info.get('type')
            if ref and ref not in known and len(more)<32:
                more.add(ref)
    time.sleep(3)
    batch(more)
    report={'schema':'artdrift.parismusees.authenticated_collection_schema.v1',
           'date':datetime.now(timezone.utc).isoformat(),
           'token_stored':False,
           'api_authorization':'AUTHENTICATED_GRAPHQL_POST',
           'source':'https://apicollections.parismusees.paris.fr/graphql',
           'source_query_type':root,
           'types':known,
           'images_accepted':0}
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print('PARISMUSEES_SCHEMA_SURVEY_OK','types',len(known),
          'image_links_in_catalog',0,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=Path('build/parismusees/schema_survey.json'))
    args=p.parse_args()
    run(args.out)
