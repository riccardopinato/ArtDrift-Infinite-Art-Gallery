#!/usr/bin/env python3
"""Read-only museum-native image and licence metadata probe for Wave 1-B.

The report extracts short evidence *fields*, not artwork pixels or arbitrary HTML.
It does not infer a licence from unrelated labels or external Commons metadata.
"""
from __future__ import annotations

import hashlib
from html import unescape
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

SOURCES = {
    "ngi_4223": "https://onlinecollection.nationalgallery.ie/objects/8366",
    "ngi_4325": "https://onlinecollection.nationalgallery.ie/objects/8477",
    "yale_5484": "https://manifests.collections.yale.edu/yuag/obj/5484",
}
HOSTS = {"onlinecollection.nationalgallery.ie", "manifests.collections.yale.edu"}


def get(url: str) -> bytes:
    p = urlsplit(url)
    assert p.scheme == "https" and p.hostname in HOSTS
    with urlopen(Request(url, headers={"User-Agent": "ArtDrift-MuseumEvidence/2026-12-01",
                                      "Accept": "application/json,text/html"}),
                 timeout=22) as r:
        final = urlsplit(r.geturl())
        assert r.status == 200 and final.hostname == p.hostname
        raw = r.read(600_001)
        assert len(raw) <= 600_000
        return raw


def yale(raw: bytes) -> dict:
    manifest = json.loads(raw)
    fields = []
    for item in manifest.get("metadata", [])[:35]:
        label = item.get("label")
        value = item.get("value")
        fields.append({"label": str(label)[:130], "value": str(value)[:200]})
    objects = []
    for canvas in manifest.get("items", [])[:5]:
        for page in canvas.get("items", [])[:5]:
            for item in page.get("items", [])[:5]:
                body = item.get("body", {})
                objects.append({"id": str(body.get("id"))[:650],
                                "format": body.get("format"),
                                "rights": body.get("rights"),
                                "services": [
                                    {"id": s.get("id"), "type": s.get("type")}
                                    for s in body.get("service", [])[:3]
                                    if isinstance(s, dict)]})
    return {"rights": manifest.get("rights"),
            "requiredStatement": str(manifest.get("requiredStatement"))[:350],
            "label": str(manifest.get("label"))[:200],
            "metadata": fields, "image_bodies": objects,
            "canvas_count": len(manifest.get("items", []))}


def ngi(raw: bytes) -> dict:
    html = unescape(raw.decode("utf-8", "replace"))
    patterns = [
        r"creativecommons\.org/[a-zA-Z0-9/_\-.]+",
        r"CC BY[^<\n]{0,80}",
        r"Creative Commons[^<\n]{0,95}",
        r"Download[^<\n]{0,65}",
        r"copyright[^<\n]{0,70}",
        r"NGI\.[0-9]+",
        r"application/ld\+json",
    ]
    snippets = {}
    for pattern in patterns:
        snippets[pattern[:25]] = list(dict.fromkeys(
            m.group(0)[:120] for m in re.finditer(pattern, html, re.IGNORECASE)))[:8]
    image_urls = re.findall(
        r'(?:https?:)?//[^"<> ]+\.(?:jpg|jpeg|png|webp)(?:\?[^"<> ]*)?',
        html, re.I)
    return {"has_CC_BY_4_0": bool(re.search(r"CC[\s_-]*BY[\s_-]*4[.]0", html, re.I)),
            "has_creativecommons_license_url": "creativecommons.org/licenses/by/4.0" in html,
            "has_ngi_accession": bool(re.search(r"NGI\.[0-9]+", html)),
            "snippets": snippets,
            "image_urls_preview": list(dict.fromkeys(image_urls))[:12],
            "title_present": "A Horse with Child Holding Reins" in html or "A Mare and Foal" in html}


def main():
    report = {"schema": "artdrift.fasttrack4.wave1b.media_evidence_probe.v1",
              "source_only": True, "app_imports": 0, "records": []}
    for key, url in SOURCES.items():
        try:
            raw = get(url)
            data = yale(raw) if key.startswith("yale") else ngi(raw)
            row = {"id": key, "url": url, "status": "RESPONSE",
                   "sha256": hashlib.sha256(raw).hexdigest(),
                   "byte_count": len(raw), "evidence": data}
        except Exception as exc:
            row = {"id": key, "url": url, "status": "HOLD_UNREACHABLE",
                   "error": type(exc).__name__ + ": " + str(exc)[:180]}
        report["records"].append(row)
        print("WAVE1B_MEDIA_PROBE", key, row["status"],
              json.dumps(row.get("evidence", {}), ensure_ascii=False)[:2200], flush=True)
    target = Path("build/fasttrack4/wave1b_media_evidence.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
