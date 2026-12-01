#!/usr/bin/env python3
"""Read-only live source recheck for five Wave 1-B object/rights leads.

Outputs URL, HTTP outcome, response hash and *clues*, never grants photo rights.
Official domain redirects are restricted. No Commons file is downloaded.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ALLOWED = {
    "artgallery.yale.edu",
    "manifests.collections.yale.edu",
    "onlinecollection.nationalgallery.ie",
}
IIIF_YALE_5484 = "https://manifests.collections.yale.edu/yuag/obj/5484"


def check_url(url: str) -> None:
    p = urlsplit(url)
    if (p.scheme != "https" or p.hostname not in ALLOWED
            or p.username or p.password or p.port not in (None, 443)):
        raise ValueError("Nonofficial URL")


def inspect_url(url: str) -> dict:
    check_url(url)
    record = {"url": url, "official_domain": urlsplit(url).hostname,
              "individual_image_license_confirmed": False}
    try:
        req = Request(url, headers={"User-Agent": "ArtDrift-OfficialRightsReadOnly/1.0",
                                    "Accept": "application/json,text/html"})
        with urlopen(req, timeout=16) as response:
            final = response.geturl()
            check_url(final)
            if urlsplit(final).hostname != urlsplit(url).hostname:
                raise ValueError("Unexpected cross-provider redirect")
            raw = response.read(1_000_001)
            if response.status != 200 or len(raw) > 1_000_000:
                raise ValueError("Non-200 or oversize response")
            record["status"] = "OFFICIAL_RESPONSE"
            record["http_status"] = response.status
            record["response_sha256"] = hashlib.sha256(raw).hexdigest()
            record["response_bytes"] = len(raw)
            text = raw.decode("utf-8", "replace")
            record["observed_1932_281"] = "1932.281" in text
            record["observed_ngi_4223"] = "NGI.4223" in text
            record["observed_ngi_4325"] = "NGI.4325" in text
            record["observed_public_domain_wording"] = (
                "No Copyright - United States" in text or "Public Domain" in text)
            if url == IIIF_YALE_5484:
                try:
                    manifest = json.loads(raw)
                    record["iiif_keys"] = sorted(manifest)[:30]
                    record["iiif_top_level_rights"] = str(
                        manifest.get("rights") or manifest.get("license") or "")[:220]
                    record["iiif_license_is_cc0"] = (
                        "creativecommons.org/publicdomain/zero/1.0/" in
                        record["iiif_top_level_rights"])
                    # Top-level IIIF metadata / licence never proves that
                    # the particular displayed photograph is open.
                    record["individual_image_license_confirmed"] = False
                except (ValueError, TypeError):
                    record["iiif_parse"] = "NOT_JSON"
    except Exception as exc:
        record["status"] = "HOLD_OFFICIAL_SOURCE_UNREACHABLE"
        record["error"] = type(exc).__name__ + ": " + str(exc)[:180]
    return record


def live(evidence: dict) -> dict:
    if evidence.get("schema") != "artdrift.fasttrack4.wave1b.first_party_research.v1":
        raise ValueError("Untrusted Wave1B input")
    records = evidence["records"]
    if len(records) != 5:
        raise ValueError("Expected five priority candidates")
    urls = sorted(set(r["official_object_record_url"] for r in records
                      if r["official_object_record_url"]))
    urls.append(IIIF_YALE_5484)
    observations = [inspect_url(u) for u in urls]
    return {"schema": "artdrift.fasttrack4.wave1b.live_official_probe.v1",
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "official_object_or_manifest_urls_checked": len(observations),
            "source_only": True, "app_artworks_added": 0,
            "image_downloads": 0, "image_rights_automatically_certified": 0,
            "observations": observations}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    report = live(json.loads(args.evidence.read_text(encoding="utf-8")))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    for item in report["observations"]:
        print("WAVE1B_OFFICIAL_SOURCE", item["status"], item["url"],
              "photo-verified=false", flush=True)


if __name__ == "__main__":
    main()
