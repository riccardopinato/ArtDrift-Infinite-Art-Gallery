#!/usr/bin/env python3
"""Real four-provider public-source Fast Track reconnaissance.

This phase does not import unlicensed imagery. Every response is recorded
with exact HTTP status, effective URL, timestamp, sample and source hash.
GitHub Actions four-museum matrix runs independent bounded collection probes.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
from html.parser import HTMLParser
import hashlib
import io
import json
from pathlib import Path
import re
import urllib.error
import urllib.parse
import urllib.request

UA = "ArtDrift-FastTrack/2026-11-30 (source audit; no personal data)"
PROVIDERS = ("getty", "yale", "belvedere", "walters")
BASE_WALTERS = "https://raw.githubusercontent.com/WaltersArtMuseum/api-thewalters-org/main"
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
DOCUMENTATION = {
  "getty": ["https://data.getty.edu/museum/collection/docs/",
            "https://data.getty.edu/museum/collection/sparql"],
  "yale": ["https://britishart.yale.edu/collections-data-sharing",
           "https://britishart.yale.edu/using-images"],
  "belvedere": ["https://sammlung.belvedere.at/opencontent/images"],
  "walters": ["https://github.com/WaltersArtMuseum/api-thewalters-org",
              "https://thewalters.org/about/collections/access/"],
}


def download(url: str, *, max_bytes=40_000_000, accept="*/*", timeout=32):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": accept,
    })
    with urllib.request.urlopen(req, timeout=timeout) as response:
        payload = response.read(max_bytes + 1)
        if len(payload) > max_bytes:
            raise ValueError(f"source payload > {max_bytes} for {url}")
        return {
            "request": url, "effective_url": response.geturl(),
            "http_status": response.status,
            "content_type": response.headers.get("content-type", ""),
            "sha256": hashlib.sha256(payload).hexdigest(),
            "bytes": len(payload),
        }, payload


def sample_csv(metadata, data, *, rows=3):
    text = data.decode("utf-8-sig", "replace")
    parsed = csv.DictReader(io.StringIO(text))
    header = parsed.fieldnames or []
    metadata["csv_headers"] = header
    metadata["examples"] = [
        {k: (v or "")[:250] for k, v in d.items()}
        for _, d in zip(range(rows), parsed)
    ]
    metadata["line_count"] = text.count("\n")
    return metadata


class ObjectLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []
    def handle_starttag(self, tag, attrs):
        if tag.lower() != "a":
            return
        attrs = dict(attrs)
        href = attrs.get("href", "")
        if "/objects/" in href and href not in self.urls:
            self.urls.append(href)


def one_probe(provider, name, url, *, max_bytes=40_000_000, accept="*/*"):
    try:
        meta, raw = download(url, max_bytes=max_bytes, accept=accept)
        if "csv" in name:
            return sample_csv(meta, raw)
        text = raw.decode("utf-8-sig", "replace")
        meta["sample"] = text[:6500]
        if text.lstrip().startswith("{"):
            try:
                j = json.loads(text)
                meta["json_keys"] = sorted(j) if isinstance(j, dict) else []
                meta["json_sample"] = json.dumps(j, ensure_ascii=False)[:5000]
            except json.JSONDecodeError:
                pass
        if "<html" in text[:600].lower() or "<!doctype html" in text[:600].lower():
            h = ObjectLinks(); h.feed(text)
            meta["artwork_links"] = h.urls[:30]
            meta["potential_cc0_mentions"] = text.count("creativecommons.org/publicdomain/zero")
        if "xml" in meta["content_type"]:
            meta["xml_identify"] = (
                "<Identify>" in text or "<oai:Identify>" in text)
        return meta
    except Exception as exc:
        return {"request": url, "error_type": type(exc).__name__,
                "error_message": str(exc)[:700], "status": "HOLD_ACCESS"}


def probes(provider):
    if provider == "getty":
        from urllib.parse import urlencode
        query = ('SELECT ?thing WHERE { ?thing a '
                 '<http://www.cidoc-crm.org/cidoc-crm/E22_Human-Made_Object> } LIMIT 3')
        return {
            "linked_art_irises": ("https://data.getty.edu/museum/collection/object/"
              "c88b3df0-de91-4f5b-a9ef-7b2b9a6d8abb"),
            "sparql_query_sample": "https://data.getty.edu/museum/collection/sparql?"
              + urlencode({"query": query, "format": "json"}),
        }
    if provider == "yale":
        root = "https://harvester-bl.britishart.yale.edu/oaicatmuseum/OAIHandler"
        return {
            "oai_identify": root + "?verb=Identify",
            "oai_formats": root + "?verb=ListMetadataFormats",
            "oai_lido_sample": root + "?verb=ListRecords&metadataPrefix=lido",
        }
    if provider == "belvedere":
        return {
            "open_content": "https://sammlung.belvedere.at/opencontent/images",
            "first_open_content_object":
              "https://sammlung.belvedere.at/objects/4417/charakterkopf-nr-2",
        }
    return {
        "official_art_csv": BASE_WALTERS + "/art.csv",
        "official_media_csv": BASE_WALTERS + "/media.csv",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=PROVIDERS, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    sources = {}
    for key, url in probes(args.provider).items():
        sources[key] = one_probe(args.provider, key, url)
        print("SOURCE_PROBE", args.provider, key,
              sources[key].get("http_status", sources[key].get("status")),
              sources[key].get("bytes", 0), flush=True)
    document = {
        "schema": "artdrift.fasttrack4.probe.v1",
        "provider": args.provider,
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
        "documentation": DOCUMENTATION[args.provider],
        "probes": sources,
        "images_accepted": 0,
        "artworks_integrated": 0,
        "expected_target_only_not_claimed": 100,
        "note": "All candidates HOLD until actual row and media rights, HTTPS host, pixels and dedup verified.",
    }
    out = args.out / (args.provider + "_probe.json")
    out.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    print("FASTTRACK4_PROBE", args.provider,
          sum("http_status" in x for x in sources.values()), "of",
          len(sources), "responses", flush=True)


if __name__ == "__main__":
    main()
