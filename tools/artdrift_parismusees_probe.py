#!/usr/bin/env python3
"""Read-only authenticated Paris Musées GraphQL schema and catalogue probe.

Authentication comes exclusively from GitHub Actions secret env. This never
prints or persists the token, request headers, or full server error bodies.
Does not auto-publish any artwork: current photo-specific CC0 plus institution
and inventory evidence must be verified before an image joins the app.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
import os
import re
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

URL="https://apicollections.parismusees.paris.fr/graphql"
QUERY_AUTH='''query ArtDriftParisMuseesAuthentication { __typename }'''
QUERY_OBJECT='''query ArtDriftParisMuseesSample {
 nodeById(id:"226737") {
  entityBundle
  ... on NodeOeuvre { title absolutePath fieldUrlAlias }
 }
}'''
QUERY_SCHEMA='''query ArtDriftParisMuseesSchema {
 __type(name:"NodeOeuvre") {
  name
  fields {
   name
   type { kind name ofType { kind name ofType { kind name } } }
  }
 }
}'''

def graphql(query,token,opener=urlopen):
    if not re.fullmatch(r"[a-zA-Z0-9-]{20,128}",token):
        raise ValueError("Missing or unusable Paris Musées secret format")
    body=json.dumps({"query":query}).encode("utf-8")
    req=Request(URL,data=body,headers={
        "Content-Type":"application/json","auth-token":token,
        "User-Agent":"ArtDrift-CC0-source-probe/1.0"})
    try:
        with opener(req,timeout=25) as response:
            if response.status!=200 or response.geturl()!=URL:
                raise ValueError("API returned unexpected status or redirect")
            raw=response.read(700001)
            if len(raw)>700000:
                raise ValueError("Excessive API response")
    except HTTPError as exc:
        # Never leak proxy/request URL or response body into public CI log.
        raise RuntimeError("GraphQL HTTP status "+str(exc.code)) from None
    except URLError:
        raise RuntimeError("GraphQL connectivity failed") from None
    result=json.loads(raw)
    if not isinstance(result,dict):
        raise ValueError("Invalid GraphQL object")
    if result.get("errors"):
        # A schema or filter error can contain source details: emit types only.
        kinds=sorted({str(error.get("extensions",{}).get("code","GRAPHQL_ERROR"))
                      for error in result["errors"] if isinstance(error,dict)})
        raise ValueError("GraphQL query rejected: "+",".join(kinds))
    if not isinstance(result.get("data"),dict):
        raise ValueError("Missing GraphQL data")
    return result["data"]

def run(out):
    # Secrets pasted in the UI may include CR/LF/tabs around the value.
    # Strip surrounding whitespace *only*, never echo it or persist it.
    token=os.environ.get("PARIS_MUSEES_API_KEY","").strip()
    report={"schema":"artdrift.parismusees.readonly_auth_schema_probe.v1",
            "checked_utc":datetime.now(timezone.utc).isoformat(),
            "auth_header":"auth-token",
            "app_artworks_added":0,
            "image_downloads":0,
            "cc0_images_certified":0,
            "status":"HOLD_NOT_YET_VERIFIED"}
    if not token:
        report["status"]="HOLD_MISSING_GITHUB_ACTIONS_SECRET"
    else:
        try:
            # First validate the authentication itself, without requiring
            # optional/undocumented museum-object fields in the response.
            auth=graphql(QUERY_AUTH,token)
            if not isinstance(auth.get("__typename"),str):
                raise ValueError("Authenticated GraphQL did not return __typename")
            report["status"]="AUTH_READONLY_CONFIRMED"
            report["graphql_authentication"]="PASS"
            try:
                work=graphql(QUERY_OBJECT,token)
                obj=work.get("nodeById")
                if not isinstance(obj,dict) or not isinstance(obj.get("title"),str):
                    raise ValueError("Sample object absent or missing title")
                report.update({"sample_work_found":True,"sample_work_id":"226737",
                    "sample_official_object_url":obj.get("absolutePath")})
            except (ValueError,RuntimeError):
                report["sample_work_found"]=False
                report["sample_work_status"]="HOLD_SCHEMA_OR_OBJECT_REVIEW"
            try:
                introspect=graphql(QUERY_SCHEMA,token)
                typ=introspect.get("__type") or {}
                fields=sorted({v.get("name") for v in typ.get("fields",[])
                               if isinstance(v,dict) and isinstance(v.get("name"),str)})
                report["official_nodeoeuvre_fields"]=fields
                report["schema_introspection"]="PASS"
            except (ValueError,RuntimeError):
                report["schema_introspection"]="HOLD_SCHEMA_REVIEW"
        except (ValueError,RuntimeError,TimeoutError) as exc:
            report["status"]="HOLD_"+type(exc).__name__
            # Exception messages from HTTP libraries may contain raw header
            # values (including credentials). NEVER serialize their message.
            report["diagnostic_type"]=type(exc).__name__
            # Only numeric HTTP status codes are safe to publish to CI.
            # Do not publish exception messages, request URLs or headers.
            if isinstance(exc,RuntimeError) and str(exc).startswith("GraphQL HTTP status "):
                code=str(exc).removeprefix("GraphQL HTTP status ")
                if code in {"400","401","403","404","405","429","500","502","503","504"}:
                    report["http_status"]=int(code)
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    print("PARIS_MUSEES_PROBE",report["status"],
          "image_count",report["image_downloads"],"catalog_added",0,flush=True)
    return report["status"]=="AUTH_READONLY_CONFIRMED"

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,
        default=Path("build/parismusees/auth_schema_probe.json"))
    args=p.parse_args()
    run(args.out)
