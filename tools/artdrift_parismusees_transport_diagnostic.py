#!/usr/bin/env python3
"""Safe API transport matrix for Paris Musées; never print/cache bearer secret.

Distinguishes blocked GitHub Actions egress/POST from per-token authorization.
All queries are minimal fixed GraphQL introspection: no artworks downloaded.
Only HTTP status integers and minimal classifications are written to artifacts.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API="https://apicollections.parismusees.paris.fr/graphql"
SITE="https://apicollections.parismusees.paris.fr/"
UA="ArtDrift-OfficialCollections-API-Diagnostic/1.1"
QUERY="{__typename}"
SAFE_CODES={200,201,204,301,302,303,307,308,400,401,403,404,405,406,415,422,429,500,502,503,504}

def http_status(url, method="GET", token=None, *, opener=urlopen):
    if url not in {API,SITE} and not url.startswith(API+"?query="):
        raise ValueError("Unexpected destination")
    if token is not None and not re.fullmatch(r"[a-zA-Z0-9-]{20,128}", token):
        raise ValueError("Malformed token")
    headers={"User-Agent":UA,"Accept":"application/json"}
    if token is not None:
        headers["auth-token"]=token
    body=None
    if method=="POST":
        if url!=API: raise ValueError("Unexpected POST target")
        headers["Content-Type"]="application/json"
        body=json.dumps({"query":QUERY}).encode()
    elif method!="GET":
        raise ValueError("Unsupported method")
    req=Request(url,data=body,headers=headers,method=method)
    try:
        with opener(req,timeout=18) as res:
            status=res.status
            final=res.geturl()
            if final!=url: return "REDIRECT"  # no untrusted URL logged
    except HTTPError as exc:
        status=exc.code
    except (URLError,TimeoutError):
        return "CONNECTIVITY"
    return status if status in SAFE_CODES else "OTHER_STATUS"

def diagnose(out):
    token=os.environ.get("PARIS_MUSEES_API_KEY","").strip()
    report={
        "schema":"artdrift.parismusees.transport_status_without_secret.v1",
        "date":datetime.now(timezone.utc).isoformat(),
        "credential_present":bool(token),
        "status":"HOLD",
        "request_status":{},
        "app_artworks_added":0,
    }
    queryurl=API+"?"+urlencode({"query":QUERY})
    for key,url,method,needs_auth in (
        ("site_public_get",SITE,"GET",False),
        ("graphql_noquery_get",API,"GET",False),
        ("graphql_public_get",queryurl,"GET",False),
        ("graphql_public_post",API,"POST",False),
        ("graphql_token_get",queryurl,"GET",True),
        ("graphql_token_post",API,"POST",True),
    ):
        if needs_auth and not token:
            report["request_status"][key]="MISSING_SECRET"
            continue
        try:
            report["request_status"][key]=http_status(
                url,method,token if needs_auth else None)
        except (ValueError,TypeError):
            report["request_status"][key]="INPUT_ERROR"
    status=report["request_status"]
    public=[status.get("graphql_public_get"),status.get("graphql_public_post")]
    authenticated=[status.get("graphql_token_get"),status.get("graphql_token_post")]
    if 200 in authenticated:
        report["status"]="TRANSPORT_200_AUTH_QUERY_REQUIRES_SCHEMA_VALIDATION"
    elif status.get("graphql_noquery_get")==403 and status.get("site_public_get")==200:
        report["status"]="HOLD_GRAPHQL_ENDPOINT_REJECTS_EVEN_EMPTY_REQUEST_FROM_RUNNER"
    elif all(x==403 for x in authenticated) and all(x==403 for x in public):
        report["status"]="HOLD_PUBLIC_AND_AUTH_REQUESTS_BLOCKED_403"
    elif all(x==403 for x in authenticated) and any(x==200 for x in public):
        report["status"]="HOLD_AUTH_TOKEN_OR_PERMISSION_403"
    else:
        report["status"]="HOLD_TRANSPORT_REVIEW"
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
    print("PARISMUSEES_TRANSPORT",report["status"],flush=True)
    return report["status"]

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=Path("build/parismusees/transport_check.json"))
    args=p.parse_args()
    diagnose(args.out)
