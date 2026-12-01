#!/usr/bin/env python3
"""Stage genuinely decoded Yale IIIF image bytes for QA only; NEVER publish.

The museum's IIIF requiredStatement warns that underlying/image rights may
exist despite manifest-level CC0 data. This task must never promote rights or
write Art Drift's bundled gallery assets. Source remains in a temporary
artifact with individual HOLD.
"""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from PIL import Image, ImageFile

Image.MAX_IMAGE_PIXELS = 20_000_000
ImageFile.LOAD_TRUNCATED_IMAGES = False
MANIFEST = "https://manifests.collections.yale.edu/yuag/obj/5484"
ROOT = Path("build/fasttrack4/yale_yuag_stage")


def fetch(url, host, cap):
    p = urlsplit(url)
    if p.scheme != "https" or p.hostname != host or p.username or p.password:
        raise ValueError("Nonofficial URL")
    request = Request(url, headers={"User-Agent": "ArtDrift-Wave1B-SourceMedia/1.0",
                                    "Accept": "application/json,image/jpeg"})
    with urlopen(request, timeout=24) as response:
        final = urlsplit(response.geturl())
        if response.status != 200 or final.scheme != "https" or final.hostname != host:
            raise ValueError("Bad source response or redirect")
        raw = response.read(cap + 1)
        if len(raw) > cap:
            raise ValueError("Oversized source response")
        return raw


def official_field(manifest, key):
    for entry in manifest.get("metadata", []):
        if key in entry.get("label", {}).get("en", []):
            return " ".join(entry.get("value", {}).get("en", []))
    return ""


def stage():
    raw = fetch(MANIFEST, "manifests.collections.yale.edu", 1_000_000)
    m = json.loads(raw)
    if (m.get("id") != MANIFEST
            or m.get("rights") != "https://creativecommons.org/publicdomain/zero/1.0/"
            or official_field(m, "Object Number") != "1932.281"
            or official_field(m, "Title") != "Winter Landscape"
            or "Public domain" not in official_field(m, "Copyright Statement")):
        raise ValueError("Yale object mismatch")
    statement = " ".join(m.get("requiredStatement", {}).get("value", {}).get("en", []))
    if "Rights restrictions may apply" not in statement:
        raise ValueError("Rights policy drift")
    bodies = [
        item.get("body", {}) for canvas in m.get("items", [])
        for page in canvas.get("items", [])
        for item in page.get("items", [])
        if item.get("motivation") == "painting"
    ]
    if len(bodies) != 1 or bodies[0].get("format") != "image/jpeg":
        raise ValueError("Ambiguous image annotation")
    original_url = bodies[0].get("id", "")
    if "/full/" not in original_url:
        raise ValueError("Missing canonical IIIF image")
    base = original_url.split("/full/", 1)[0]
    u = urlsplit(base)
    if (u.scheme != "https" or u.hostname != "images.collections.yale.edu"
            or not u.path.startswith("/iiif/2/yuag:")
            or len(u.path.rsplit("yuag:", 1)[-1]) != 36):
        raise ValueError("Nonofficial photo path")
    url = base + "/full/!480,480/0/default.jpg"
    jpeg = fetch(url, "images.collections.yale.edu", 5_000_000)
    with Image.open(BytesIO(jpeg)) as image:
        image.load()
        width, height = image.size
        if width < 160 or height < 160 or width * height > 20_000_000:
            raise ValueError("Unacceptable decoded dimensions")
        image = image.convert("RGB")
        image.thumbnail((480, 480), Image.Resampling.LANCZOS)
        buf = BytesIO()
        image.save(buf, format="WEBP", quality=65, method=5)
        webp = buf.getvalue()
    if not (64 <= len(webp) <= 100_000 and webp[:4] == b"RIFF"
            and webp[8:12] == b"WEBP"):
        raise ValueError("Incorrect WebP bytes")
    (ROOT / "yale_yuag_1932_281_RESEARCH_HOLD.webp").write_bytes(webp)
    return {
        "status": "STAGED_PIXELS_RIGHTS_HOLD",
        "wikidata_item": "Q49182319",
        "official_museum": "Yale University Art Gallery",
        "accession": "1932.281",
        "manifest_url": MANIFEST,
        "manifest_sha256": sha256(raw).hexdigest(),
        "source_image_url": url,
        "jpeg_sha256": sha256(jpeg).hexdigest(),
        "decoded_width": width,
        "decoded_height": height,
        "webp_sha256": sha256(webp).hexdigest(),
        "webp_bytes": len(webp),
        "individual_photo_license_verified": False,
        "publication_approved": False,
        "app_artworks_added": 0,
        "reason": "IIIF requiredStatement warns image rights may apply; CC0 metadata alone does not clear a photograph."
    }


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    try:
        report = stage()
    except Exception as exc:
        report = {"status": "HOLD_SOURCE_IMAGE_UNAVAILABLE",
                  "individual_photo_license_verified": False,
                  "publication_approved": False, "app_artworks_added": 0,
                  "error": type(exc).__name__ + ": " + str(exc)[:240]}
    (ROOT / "yale_yuag_1932_281_evidence.json").write_text(
        json.dumps(report, indent=2) + "\n")
    print("FASTTRACK4_WAVE1B_YALE_MEDIA", report["status"],
          report.get("webp_sha256", report.get("error", "")), flush=True)


if __name__ == "__main__":
    main()
