#!/usr/bin/env python3
"""Verify 29 shortlisted TAI-036 links with authoritative AIC API & 843px IIIF.

Runs as RESEARCH ONLY. No images, vectors or model weights are committed or
uploaded. Remote AIC access is serial, throttled and bounded. Rights fields
are evidence, not a per-user commercial redistribution license or legal
certification. Model and derived-feature distribution remains HOLD.
"""
import argparse
import hashlib
import io
import json
import math
import re
import statistics
import time
import urllib.request
from pathlib import Path

API = "https://api.artic.edu/api/v1/artworks/"
IIIF = "https://www.artic.edu/iiif/2/"
UUID = re.compile(r"^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$")
MODEL_SHA256 = "bbbb4c51a55a53905af1daec995ca1aae355046f8839bb8c9f5ce9271394bc40"
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/"
             "image_embedder/mobilenet_v3_small/float32/1/"
             "mobilenet_v3_small.tflite")
MODEL_BYTES = 4_117_670


def fetch(url, maximum=8_000_000):
    request = urllib.request.Request(
        url, headers={"User-Agent": "ArtDrift-AppFactory-TAI036-source-QA/1.0"})
    with urllib.request.urlopen(request, timeout=35) as response:
        payload = response.read(maximum + 1)
        if len(payload) > maximum:
            raise ValueError("Exceeded bounded official response")
    return payload


def validate_manifest(shortlist, catalog):
    if (shortlist.get("schema_version") != 1
            or shortlist.get("type") != "research_shortlist_only_NOT_AUTHORIZED"
            or shortlist.get("release_enabled") is not False
            or shortlist.get("selected_directional_count") != 29
            or shortlist.get("unique_undirected_count") != 20
            or shortlist.get("model_redistribution") != "HOLD"
            or shortlist.get("image_derived_rights") != "HOLD"
            or shortlist.get("independent_visual_review") != "NOT_DONE"):
        raise ValueError("Unexpected or promoted research shortlist")
    neighbors = shortlist.get("neighbors")
    if not isinstance(neighbors, dict):
        raise ValueError("Missing selected neighbors")
    pairs = []
    for src, targets in sorted(neighbors.items()):
        if not isinstance(targets, list) or not targets:
            raise ValueError("Invalid source candidate set")
        for dst in targets:
            if src == dst or not src.startswith("aic:") or not dst.startswith("aic:"):
                raise ValueError("Non-AIC or self-linked source")
            pairs.append((src, dst))
    if len(pairs) != 29 or len(set(pairs)) != 29:
        raise ValueError("Incomplete 29-pair shortlist")
    ids = {int(key.split(":")[1]) for pair in pairs for key in pair}
    by_id = {int(a["id"]): a for a in catalog}
    if len(ids) != 29 or not ids.issubset(by_id):
        raise ValueError("Shortlist source images unexpectedly changed")
    for ident in ids:
        art = by_id[ident]
        if (art.get("is_public_domain") is not True
                or art.get("artwork_type_title", "").lower() != "painting"
                or not UUID.fullmatch(art.get("image_id") or "")):
            raise ValueError("Missing approved catalog bitmap identity")
    return pairs, {i: by_id[i] for i in sorted(ids)}


def model_embedding(embedder, image, np, mp):
    rgb = np.ascontiguousarray(np.array(image.convert("RGB"), dtype=np.uint8))
    result = embedder.embed(mp.Image(
        image_format=mp.ImageFormat.SRGB, data=rgb))
    if len(result.embeddings) != 1:
        raise ValueError("Unexpected TAI-036 output head")
    values = [float(x) for x in result.embeddings[0].embedding]
    norm = math.sqrt(sum(x * x for x in values))
    if len(values) != 1024 or not all(math.isfinite(x) for x in values) or norm < 1e-8:
        raise ValueError("Invalid model embedding")
    return [x / norm for x in values]


def verify_all(root, shortlist, output, size=843, throttle_s=1.05):
    # AIC's documented size recommendation is 843 pixels on the long side.
    if size != 843:
        raise ValueError("Pinned review resolution must be 843px")
    import mediapipe as mp
    import numpy as np
    from PIL import Image, ImageOps
    import tempfile
    catalog = json.loads((root / "assets/gallery/catalog.json").read_text(
        encoding="utf-8"))
    pairs, items = validate_manifest(shortlist, catalog)
    model = fetch(MODEL_URL, maximum=MODEL_BYTES)
    if len(model) != MODEL_BYTES or hashlib.sha256(model).hexdigest() != MODEL_SHA256:
        raise ValueError("Source model mismatch; no inference")
    source_proofs = {}
    highres_images = {}
    for count, (ident, art) in enumerate(items.items()):
        if count:
            time.sleep(throttle_s)
        endpoint = API + str(ident) + (
            "?fields=id,title,image_id,is_public_domain,artwork_type_title")
        record = json.loads(fetch(endpoint, maximum=100000))
        remote = record.get("data") or {}
        if (remote.get("id") != ident or remote.get("image_id") != art["image_id"]
                or remote.get("is_public_domain") is not True
                or remote.get("artwork_type_title", "").lower() != "painting"):
            raise ValueError(f"AIC official identity/rights mismatch for {ident}")
        if remote.get("title") != art["title"]:
            raise ValueError(f"AIC title drift for {ident}")
        url = IIIF + art["image_id"] + "/full/843,/0/default.jpg"
        data = fetch(url, maximum=8_000_000)
        with Image.open(io.BytesIO(data)) as original:
            original.verify()
        with Image.open(io.BytesIO(data)) as original:
            image = ImageOps.exif_transpose(original).convert("RGB")
        if max(image.size) < 800:
            raise ValueError(f"Image did not deliver useful resolution: {ident}")
        highres_images[ident] = image
        source_proofs[f"aic:{ident}"] = {
            "api_endpoint": endpoint,
            "official_iiif_url": url,
            "is_public_domain": True,
            "image_id": art["image_id"],
            "title": art["title"],
            "source_dimensions": list(image.size),
            "image_sha256": hashlib.sha256(data).hexdigest(),
            "official_metadata_match": True,
            "derived_image_rights_review": "HOLD",
        }
        print("SOURCE_IMAGE_VERIFIED", ident, *image.size, flush=True)

    embeddings = {}
    with tempfile.TemporaryDirectory(prefix="tai036-higher-res-") as tmp:
        model_path = Path(tmp) / "original.tflite"
        model_path.write_bytes(model)
        options = mp.tasks.vision.ImageEmbedderOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
            running_mode=mp.tasks.vision.RunningMode.IMAGE,
            l2_normalize=True, quantize=False)
        with mp.tasks.vision.ImageEmbedder.create_from_options(options) as embedder:
            for ident, image in highres_images.items():
                embeddings[ident] = model_embedding(embedder, image, np, mp)

    comparisons = []
    for source, target in pairs:
        s, t = int(source.split(":")[1]), int(target.split(":")[1])
        score = sum(a * b for a, b in zip(embeddings[s], embeddings[t]))
        comparisons.append({
            "source_key": source, "target_key": target,
            "highres_cosine": round(score, 6),
            "source_iiif": source_proofs[source]["official_iiif_url"],
            "target_iiif": source_proofs[target]["official_iiif_url"],
            "independent_human_visual_review": "NOT_DONE",
            "model_distribution": "HOLD",
            "image_derived_rights": "HOLD",
            "release": "HOLD",
        })
    report = {
        "schema_version": 1,
        "type": "TAI036_29_highres_official_source_research",
        "model_id": "TAI-036",
        "model_sha256": MODEL_SHA256,
        "images_verified": len(source_proofs),
        "relationships_verified": len(comparisons),
        "higher_resolution_long_edge": size,
        "model_and_derived_rights_approved": False,
        "release_ready": False,
        "source_proofs": source_proofs,
        "comparisons": comparisons,
        "median_highres_cosine": round(
            statistics.median(x["highres_cosine"] for x in comparisons), 6),
        "disclaimer": "High-resolution digital source and similarity verification are not human curatorial or commercial license approval.",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                      encoding="utf-8")
    print("TAI036_29_HIGHRES_SOURCE_CHECK_PASS", len(source_proofs),
          len(comparisons), report["median_highres_cosine"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--shortlist", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    shortlist = json.loads(args.shortlist.read_text(encoding="utf-8"))
    verify_all(args.root.resolve(strict=True), shortlist, args.output)


if __name__ == "__main__":
    main()
