#!/usr/bin/env python3
"""Independent pixel-level screen of all 216 TAI-036 candidate painting pairs.

This checks actual bytes of previously bundled artwork thumbnails and produces
metadata-only evidence. It does NOT certify visual similarity, art history,
copyright, human review, or TAI-036 model redistribution rights.
"""
import argparse
import csv
import json
import math
from pathlib import Path

from PIL import Image, ImageOps

from tools.tai036_build_approved_neighbors import load_csv


def rgb_histogram(image):
    """64-bin coarse RGB color distribution on actual image pixels."""
    small = ImageOps.exif_transpose(image).convert("RGB").resize((64, 64))
    values = [0.0] * 64
    for red, green, blue in small.getdata():
        idx = ((red // 64) * 16 + (green // 64) * 4 + blue // 64)
        values[idx] += 1.0
    norm = math.sqrt(sum(x * x for x in values))
    return [x / norm for x in values]


def difference_hash(image):
    """64-bit grayscale gradient difference hash, not semantic similarity."""
    pixels = ImageOps.exif_transpose(image).convert("L").resize((9, 8))
    bits = 0
    for y in range(8):
        for x in range(8):
            bits <<= 1
            if pixels.getpixel((x, y)) > pixels.getpixel((x + 1, y)):
                bits |= 1
    return bits


def audit_rows(root, rows):
    keys = sorted({key for row in rows
                   for key in (row["source_key"], row["target_key"])})
    features = {}
    for key in keys:
        museum, ident = key.split(":")
        if museum != "aic" or not ident.isdigit():
            raise ValueError(f"Unknown AIC research identity: {key}")
        path = (root / f"assets/gallery/thumbs/{ident}.webp").resolve()
        if not path.is_relative_to(root.resolve()) or not path.is_file():
            raise ValueError(f"Missing bundled image bytes for {key}")
        with Image.open(path) as image:
            features[key] = (rgb_histogram(image), difference_hash(image))
    result = []
    for row in rows:
        a, ha = features[row["source_key"]]
        b, hb = features[row["target_key"]]
        color = sum(x * y for x, y in zip(a, b))
        structure = 1.0 - ((ha ^ hb).bit_count() / 64)
        result.append({
            "source_key": row["source_key"],
            "target_key": row["target_key"],
            "rank": int(row["rank"]),
            "tai036_cosine": float(row["cosine"]),
            "color_hist_cosine": round(color, 6),
            "dhash_structure_agreement": round(structure, 6),
            "visual_judgment": "NOT_VISUALLY_REVIEWED",
            "image_rights_gate": "HOLD",
            "pair_release": "HOLD",
        })
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--screen", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    records = load_csv(args.screen)
    result = audit_rows(root, records)
    if len(result) != 216:
        raise ValueError("Incomplete pixel audit")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1,
        "type": "independent_pixel_screen_not_human_review",
        "source_row_count": len(records),
        "pair_count": len(result),
        "source_artwork_count": 72,
        "all_pairs_release": "HOLD",
        "images_redistributed": False,
        "review_status": "NOT_VISUALLY_REVIEWED",
        "pairs": result,
    }
    args.output.write_text(json.dumps(payload, sort_keys=True,
                                      separators=(",", ":")) + "\n",
                           encoding="utf-8")
    print("TAI036_PIXEL_AUDIT_216_PASS", "pairs", len(result))
    for label in ("color_hist_cosine", "dhash_structure_agreement"):
        values = sorted(x[label] for x in result)
        print(f"{label}: min={values[0]:.4f} median={values[len(values)//2]:.4f} "
              f"max={values[-1]:.4f}")
    print("Pair-level pixel scores are descriptive only; no approvals.")


if __name__ == "__main__":
    main()
