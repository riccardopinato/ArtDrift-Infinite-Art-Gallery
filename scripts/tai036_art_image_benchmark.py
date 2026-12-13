#!/usr/bin/env python3
"""TAI-036 painting retrieval smoke benchmark: E3-only, never an app asset.

Uses already-bundled, public-domain-flagged AIC painting thumbnails.
Fetches the original pinned MediaPipe model temporarily from the publisher,
checks its SHA256 and never uploads/commits model or image derivatives.
The benchmark is NOT a redistribution/license decision or a semantic-art
retrieval certification.
"""
import argparse
import csv
import hashlib
import json
import math
import statistics
import time
import urllib.request
from pathlib import Path

MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/"
             "image_embedder/mobilenet_v3_small/float32/1/"
             "mobilenet_v3_small.tflite")
MODEL_SHA256 = "bbbb4c51a55a53905af1daec995ca1aae355046f8839bb8c9f5ce9271394bc40"
MODEL_BYTES = 4_117_670
SAMPLE_IDS = (874, 2169, 4749, 4758, 4887, 7634, 14647, 14655,
              15708, 16544, 19333, 20199, 20534, 20701, 27992, 31816,
              44065, 59908, 62042, 65845, 81545, 87045, 93554, 100191)


def load_paintings(root: Path):
    records = json.loads((root / "assets/gallery/catalog.json").read_text(
        encoding="utf-8"))
    by_id = {int(row["id"]): row for row in records}
    items = []
    if not set(SAMPLE_IDS).issubset(by_id):
        raise ValueError('Historical 24 AIC source identities no longer available')
    for ident in sorted(by_id):
        record = by_id.get(ident)
        if not record or record.get("is_public_domain") is not True:
            raise ValueError(f"AIC item {ident} is absent or not public domain")
        if record.get("artwork_type_title", "").lower() != "painting":
            raise ValueError(f"AIC item {ident} is not a painting")
        expected = f"assets/gallery/thumbs/{ident}.webp"
        if record.get("bootstrap_asset") != expected:
            raise ValueError(f"AIC bootstrap file identity mismatch: {ident}")
        path = (root / expected).resolve()
        if not path.is_relative_to(root.resolve()) or not path.is_file():
            raise ValueError(f"AIC artwork thumbnail unavailable: {ident}")
        items.append((f"aic:{ident}", path))
    if len(items) != len(records) or len(items) != len(set(key for key, _ in items)):
        raise ValueError('Cohort must include every unique bundled AIC painting')
    return items


def fetch_model():
    req = urllib.request.Request(
        MODEL_URL, headers={"User-Agent": "AppFactory-ArtDrift-TAI036-QA/1.0"})
    with urllib.request.urlopen(req, timeout=60) as response:
        if response.geturl() != MODEL_URL:
            raise ValueError("Unexpected model redirect")
        payload = response.read(MODEL_BYTES + 1)
    if (len(payload) != MODEL_BYTES or
            hashlib.sha256(payload).hexdigest() != MODEL_SHA256):
        raise ValueError("TAI-036 pinned model size/hash mismatch")
    return payload


def cosine(left, right):
    return float(sum(a * b for a, b in zip(left, right)))


def evaluate(originals, variants):
    """Fixed-identity transformations, NOT a ground truth for art similarity."""
    if len(originals) < 3 or set(originals) != set(variants):
        raise ValueError("Need at least three disjoint source identities")
    scores = []
    pairs = []
    for key in sorted(variants):
        query = variants[key]
        ranking = sorted(
            ((candidate, cosine(query, vector))
             for candidate, vector in originals.items()),
            key=lambda row: (-row[1], row[0]),
        )
        rank = next(index + 1 for index, row in enumerate(ranking)
                    if row[0] == key)
        positive = next(score for candidate, score in ranking if candidate == key)
        hardest_negative = max(score for candidate, score in ranking if candidate != key)
        scores.append((rank, positive, hardest_negative))
        pairs.append({"catalog_key": key, "rank": rank,
                      "positive_cosine": round(positive, 6),
                      "hardest_negative_cosine": round(hardest_negative, 6)})
    n = len(scores)
    return {
        "sample_count": n,
        "recall_at_1": round(sum(rank == 1 for rank, _, _ in scores) / n, 4),
        "recall_at_5": round(sum(rank <= 5 for rank, _, _ in scores) / n, 4),
        "median_positive_cosine": round(statistics.median(x[1] for x in scores), 6),
        "median_hard_negative_cosine": round(statistics.median(x[2] for x in scores), 6),
        "positive_beats_hardest_negative": sum(x[1] > x[2] for x in scores),
        "per_image": pairs,
    }


def visual_neighbor_candidates(originals, limit=3):
    """Unverified nearest-neighbor suggestions for human visual review only."""
    if limit < 1:
        raise ValueError("Nearest-neighbor limit must be positive")
    return {key: visual_neighbor_candidates_for_key(originals, key, limit)
            for key in sorted(originals)}


def same_artist_proxy(originals, catalog_records, topk=5):
    """Metadata agreement, NOT human-rated visual similarity or authorship."""
    by_key = {
        f"aic:{int(row['id'])}": row.get("artist_title", "").strip()
        for row in catalog_records
    }
    eligible = [
        key for key in originals
        if by_key.get(key) and sum(
            other != key and by_key.get(other) == by_key[key]
            for other in originals
        ) > 0
    ]
    n = len(originals)
    if not eligible or n < 3:
        raise ValueError("No verifiable repeated-artist cohort")
    top1_hits = 0
    topk_hits = 0
    random_top1_baseline = 0.0
    for key in eligible:
        matches = visual_neighbor_candidates_for_key(originals, key, topk)
        top1_hits += int(by_key[matches[0]["catalog_key"]] == by_key[key])
        topk_hits += int(any(by_key[x["catalog_key"]] == by_key[key]
                             for x in matches))
        same_artist_alternatives = sum(
            other != key and by_key.get(other) == by_key[key]
            for other in originals
        )
        random_top1_baseline += same_artist_alternatives / (n - 1)
    return {
        "eligible_repeated_artist_queries": len(eligible),
        "distinct_eligible_artists": len({by_key[key] for key in eligible}),
        "top1_same_artist_rate": round(top1_hits / len(eligible), 4),
        f"top{topk}_contains_same_artist_rate": round(topk_hits / len(eligible), 4),
        "uniform_random_top1_same_artist_baseline": round(
            random_top1_baseline / len(eligible), 4),
        "interpretation": "Weak artist-metadata proxy; not visual-quality ground truth",
    }


def visual_neighbor_candidates_for_key(originals, key, limit=3):
    query = originals[key]
    ranked = sorted(
        ((candidate, cosine(query, vector))
         for candidate, vector in originals.items() if candidate != key),
        key=lambda row: (-row[1], row[0]),
    )
    return [
        {"catalog_key": candidate, "cosine": round(score, 6)}
        for candidate, score in ranked[:limit]
    ]


def write_review_sheet(destination, candidates, catalog_records):
    """Metadata-only CSV for independent human judgments: never pre-approve."""
    by_key = {
        f"aic:{int(row['id'])}": row for row in catalog_records
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow([
            "source_key", "source_title", "source_artist",
            "candidate_key", "candidate_title", "candidate_artist",
            "candidate_rank", "cosine", "visual_similarity_review",
            "reviewer", "review_evidence", "status",
        ])
        for source_key, neighbors in sorted(candidates.items()):
            source = by_key[source_key]
            for rank, neighbor in enumerate(neighbors, 1):
                candidate = by_key[neighbor["catalog_key"]]
                writer.writerow([
                    source_key, source["title"], source["artist_title"],
                    neighbor["catalog_key"], candidate["title"],
                    candidate["artist_title"], rank, neighbor["cosine"],
                    "", "", "", "UNREVIEWED",
                ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--review-output", type=Path,
                        help="Metadata-only UNREVIEWED candidate-pair CSV")
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    items = load_paintings(root)
    from PIL import Image, ImageEnhance
    import numpy as np
    import mediapipe as mp
    import tempfile

    model = fetch_model()
    options = None
    with tempfile.TemporaryDirectory(prefix="tai036-art-e3-") as directory:
        model_path = Path(directory) / "model.tflite"
        model_path.write_bytes(model)
        options = mp.tasks.vision.ImageEmbedderOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
            running_mode=mp.tasks.vision.RunningMode.IMAGE,
            l2_normalize=True,
            quantize=False,
        )
        with mp.tasks.vision.ImageEmbedder.create_from_options(options) as embedder:
            latencies_ms = []

            def embed(pil_image):
                rgb = np.ascontiguousarray(np.array(pil_image.convert("RGB"),
                                                    dtype=np.uint8))
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                start = time.perf_counter()
                result = embedder.embed(image)
                latencies_ms.append((time.perf_counter() - start) * 1000)
                if len(result.embeddings) != 1:
                    raise ValueError("TAI-036 unexpected embedding head count")
                vector = [float(v) for v in result.embeddings[0].embedding]
                norm = math.sqrt(sum(x * x for x in vector))
                if (len(vector) != 1024 or
                        not all(math.isfinite(x) for x in vector) or norm < 1e-8):
                    raise ValueError("TAI-036 invalid 1024-d output")
                return [v / norm for v in vector]

            originals = {}
            transformed = {"brightness_107": {}, "center_crop_84": {}}
            for key, path in items:
                with Image.open(path) as raw:
                    base = raw.convert("RGB")
                if min(base.size) < 24:
                    raise ValueError(f"Thumbnail too small for pilot: {key}")
                originals[key] = embed(base)
                transformed["brightness_107"][key] = embed(
                    ImageEnhance.Brightness(base).enhance(1.07))
                w, h = base.size
                box = (int(w * 0.08), int(h * 0.08),
                       max(int(w * 0.92), int(w * 0.08) + 1),
                       max(int(h * 0.92), int(h * 0.08) + 1))
                transformed["center_crop_84"][key] = embed(
                    base.crop(box).resize(base.size, Image.Resampling.BILINEAR))

    report = {
        "schema_version": 1,
        "model_id": "TAI-036",
        "model_sha256": MODEL_SHA256,
        "model_bytes": MODEL_BYTES,
        "runtime": f"Linux CPU MediaPipe {mp.__version__}",
        "source": "All 72 existing Art Drift bundled AIC public-domain metadata thumbnails",
        "research_only": True,
        "commercial_redistribution_cleared": False,
        "android_e4_certified": False,
        "semantic_art_similarity_certified": False,
        "sample_ids": [key for key, _ in items],
        "queries_per_transformation": len(items),
        "results": {name: evaluate(originals, transformed[name])
                    for name in sorted(transformed)},
        "visual_neighbors_unverified": visual_neighbor_candidates(originals),
        "artist_proxy_not_ground_truth": same_artist_proxy(
            originals, json.loads((root / "assets/gallery/catalog.json").read_text(
                encoding="utf-8"))),
        "latency_linux_ms_median": round(statistics.median(latencies_ms), 3),
        "latency_linux_ms_max": round(max(latencies_ms), 3),
        "limitations": [
            "Existing small bundled thumbnails, not full-res paintings",
            "Source identity transformed-image recall, not subjective art similarity",
            "Same-artist metadata agreement is only a weak proxy for artistic likeness",
            "No Android physical inference, no app index shipped, no user-photo access",
            "No model or derived-index distribution rights approval",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    if args.review_output is not None:
        if args.review_output.resolve() == args.output.resolve():
            raise ValueError("Review sheet must not overwrite JSON report")
        write_review_sheet(
            args.review_output,
            report["visual_neighbors_unverified"],
            json.loads((root / "assets/gallery/catalog.json").read_text(
                encoding="utf-8")),
        )
    print(json.dumps({key: value for key, value in report.items()
                      if key not in ("results", "sample_ids")}, sort_keys=True))
    print("Unverified visual neighbor candidates (sample only):")
    for key in list(report["visual_neighbors_unverified"])[:8]:
        print(f"{key}: {report['visual_neighbors_unverified'][key]}")
    for label, metrics in report["results"].items():
        print(f"{label}: Recall@1={metrics['recall_at_1']} "
              f"Recall@5={metrics['recall_at_5']} "
              f"positive beats hard negative="
              f"{metrics['positive_beats_hardest_negative']}/{metrics['sample_count']}")


if __name__ == "__main__":
    main()
