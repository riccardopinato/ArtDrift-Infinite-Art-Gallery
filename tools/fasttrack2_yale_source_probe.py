#!/usr/bin/env python3
"""Yale Center for British Art independent Open Access/IIIF discovery.

Yale's OAI-LIDO bulk endpoint was historically published on a separate host
and may no longer be reachable. We first prove the *current* endpoint before
harvesting anything. Neither RDF/OAI metadata nor a random IIIF URI is proof
of a publicly reusable picture: each painting needs explicit image rights.
"""
import json
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

OUT = Path("data/research/fasttrack2/yale_modern_endpoint_probe_20261129.json")
POLICY = "https://britishart.yale.edu/using-images"
TERMS = "https://britishart.yale.edu/open-data-and-data-services-terms-use"
DOCUMENTATION = "https://britishart.yale.edu/collections-data-sharing"
# Public historic endpoints are probes, NOT assumed active APIs:
ENDPOINTS = (
    "https://harvester-bl.britishart.yale.edu/oaicatmuseum/OAIHandler",
    "https://collections.britishart.yale.edu/oaicatmuseum/OAIHandler",
)

def probe(url):
    address = url + "?verb=Identify"
    request = urllib.request.Request(address, headers={
        "User-Agent": "ArtDriftOpenAccessResearch/2.0",
        "Accept": "application/xml, text/xml",
    })
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            final = urllib.parse.urlsplit(response.geturl())
            if final.scheme != "https" or not final.hostname.endswith(
                    ".britishart.yale.edu"):
                return {"endpoint": url, "status": "UNTRUSTED_REDIRECT"}
            content = response.read(150_001)
            if len(content) > 150_000:
                return {"endpoint": url, "status": "OVERSIZED_RESPONSE"}
            root = ET.fromstring(content)
            names = [e.tag.split("}")[-1] for e in root.iter()]
            ok = "OAI-PMH" in names and "Identify" in names
            return {"endpoint": url,
                    "status": "OAI_LIDO_DISCOVERY_AVAILABLE" if ok
                    else "INCOMPATIBLE_RESPONSE",
                    "xml_root": root.tag, "http_status": response.status}
    except (urllib.error.URLError, TimeoutError, ValueError, ET.ParseError,
            OSError) as exc:
        return {"endpoint": url, "status": "UNAVAILABLE",
                "error": str(exc)[:240]}

def main():
    checks = [probe(url) for url in ENDPOINTS]
    payload = {
        "schema_version": 1,
        "institution": "Yale Center for British Art",
        "status": "RESEARCH_ONLY",
        "policy_source": POLICY,
        "terms_source": TERMS,
        "data_documentation": DOCUMENTATION,
        "modern_threshold_year": 1850,
        "required_image_rights":
            "individual artwork public domain plus full-resolution image open access",
        "metadata_license_grants_image_rights": False,
        "candidate_count": 0,
        "published_image_count": 0,
        "lido_oai_source_discovery": checks,
        "next_step": "Find current supported catalog/IIIF source URI, "
                     "then harvest Painting records whose specific image "
                     "is explicitly open access, checking duplicates and HD.",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2)+"\n", encoding="utf-8")
    print("YALE_MODERN_OPENACCESS_SOURCE_DISCOVERY",
          json.dumps(checks), flush=True)

if __name__ == "__main__":
    main()
