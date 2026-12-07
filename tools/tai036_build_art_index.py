#!/usr/bin/env python3
"""Offline, opt-in TAI-036 Art Drift embedding index generator.

Requires MediaPipe Tasks on the development machine. Model/bitmap rights MUST
be reviewed separately; this tool does not confer redistribution permissions.
No uploaded photos, network calls, or implicit Flutter asset registration.
"""
import argparse
import hashlib
import json
import math
import re
from pathlib import Path

MODEL_SHA256 = "bbbb4c51a55a53905af1daec995ca1aae355046f8839bb8c9f5ce9271394bc40"
MODEL_ID = "TAI-036"
DIMENSIONS = 1024
KEY = re.compile(r"^[a-z][a-z0-9_]*:[0-9]+$")


def hash_file(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            sha.update(block)
    return sha.hexdigest()


def validate_inputs(model: Path, manifest: dict, root: Path) -> list:
    if not model.is_file() or hash_file(model) != MODEL_SHA256:
        raise ValueError("TAI-036 original model SHA-256 mismatch")
    if manifest.get("schema_version") != 1 or not isinstance(manifest.get("items"), list):
        raise ValueError("Invalid input manifest")
    items = manifest["items"]
    if not 1 <= len(items) <= 10000:
        raise ValueError("Input artwork count out of range")
    seen = set()
    validated = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Invalid item")
        key = item.get("catalog_key")
        if not isinstance(key, str) or not KEY.fullmatch(key) or key in seen:
            raise ValueError("Invalid or repeated source identity")
        seen.add(key)
        if not (item.get("commercially_approved") is True
                and item.get("provenance_verified") is True
                and item.get("worldwide_distribution_reviewed") is True
                and isinstance(item.get("rights_review_reference"), str)
                and item["rights_review_reference"].strip()):
            raise ValueError(f"Image rights HOLD for {key}")
        relative = item.get("local_image")
        if not isinstance(relative, str) or not relative.strip():
            raise ValueError(f"Missing local image for {key}")
        candidate = (root / relative).resolve()
        try:
            candidate.relative_to(root)
        except ValueError as exc:
            raise ValueError("Image path outside approved input directory") from exc
        if not candidate.is_file():
            raise ValueError(f"Missing local bytes for {key}")
        validated.append((key, candidate))
    return validated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path,
                        help="Official, SHA-256-verified TAI-036 .tflite")
    parser.add_argument("--manifest", required=True, type=Path,
                        help="Local list of independently rights-reviewed artworks")
    parser.add_argument("--image-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    root = args.image_root.resolve(strict=True)
    items = validate_inputs(
        args.model, json.loads(args.manifest.read_text(encoding="utf-8")), root)
    from mediapipe.tasks.python import vision
    from mediapipe.tasks.python.core.base_options import BaseOptions
    import mediapipe as mp

    options = vision.ImageEmbedderOptions(
        base_options=BaseOptions(model_asset_path=str(args.model)),
        l2_normalize=True,
    )
    vectors = {}
    with vision.ImageEmbedder.create_from_options(options) as embedder:
        for key, path in items:
            result = embedder.embed(mp.Image.create_from_file(str(path)))
            if len(result.embeddings) != 1:
                raise RuntimeError(f"Unexpected embedding count for {key}")
            values = [float(x) for x in result.embeddings[0].embedding]
            if len(values) != DIMENSIONS or not all(math.isfinite(x) for x in values):
                raise RuntimeError(f"Unexpected embedding shape for {key}")
            norm = math.sqrt(sum(x * x for x in values))
            if norm <= 0 or not math.isfinite(norm):
                raise RuntimeError(f"Degenerate embedding for {key}")
            vectors[key] = [x / norm for x in values]

    result = {
        "schema_version": 1,
        "model_id": MODEL_ID,
        "model_sha256": MODEL_SHA256,
        "dimensions": DIMENSIONS,
        "vectors": dict(sorted(vectors.items())),
    }
    # Keep index outside assets until validated, explicitly approved and tested.
    if args.output.resolve() == args.manifest.resolve():
        raise ValueError("Output must not overwrite rights manifest")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(args.output.suffix + ".tmp")
    temporary.write_text(json.dumps(result, separators=(",", ":")) + "\n",
                         encoding="utf-8")
    temporary.replace(args.output)
    print(f"TAI-036 indexed {len(vectors)} rights-reviewed local images -> {args.output}")


if __name__ == "__main__":
    main()
