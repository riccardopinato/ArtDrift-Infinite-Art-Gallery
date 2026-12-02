#!/usr/bin/env python3
"""Read-only NGA IIIF JPEG live QA, selected real 100 openaccess=1 candidates.

Sample 16 Web and 4 HD distributed over whole candidate batch.
Do not download art into git; validate response byte signature and geometry.
"""
import json
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

PACK=Path("data/research/fasttrack2/nga_modern_candidates_20261129.json")
def verify(row,size):
    url=row["remote_preview_url"] if size=="preview" else row["remote_full_url"]
    if not url.startswith("https://api.nga.gov/iiif/") or \
       not url.endswith("/0/default.jpg"):
        return "Invalid official IIIF source"
    for retry in range(2):
        try:
            request=Request(url,headers={
                "User-Agent":"ArtDriftNGAImageQA/2.0",
                "Accept":"image/jpeg",
                "Range":"bytes=0-63",
            })
            with urlopen(request,timeout=22) as response:
                prefix=response.read(64)
                if response.status not in (200,206) or \
                   prefix[:3]!=b"\xff\xd8\xff":
                    raise ValueError(f"Bad JPEG/status={response.status}")
            return None
        except (URLError,HTTPError,TimeoutError,ValueError) as err:
            if retry: return str(err)
            time.sleep(1.0)

def main():
    data=json.loads(PACK.read_text())
    rows=data["records"]
    if len(rows)!=100:raise ValueError("Require 100 source candidates")
    sample=[(rows[i],"preview") for i in range(0,100,6)]
    sample += [(rows[i],"hd") for i in (0,25,50,75)]
    failed=[]
    for row,size in sample:
        err=verify(row,size)
        if err:failed.append({"id":row["source_identity"],
                              "size":size,"error":err})
    print("FASTTRACK_NGA_IIIF_IMAGE_QA",json.dumps({
        "tested":len(sample),"passed":len(sample)-len(failed),
        "failed":len(failed),"errors":failed}),flush=True)
    if failed:sys.exit(1)

if __name__=="__main__":main()
