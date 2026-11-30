#!/usr/bin/env python3
"""Explicit GitHub Actions runner: locally executed Qwen, 4 disjoint 25-artwork shards.

The workflow runs Ollama *inside GitHub's CPU-only Ubuntu runner*.
No cloud LLM API, secrets, remote museum mutation, or automatic app publication.
Output lives in Actions artifacts; only structurally valid drafts can be exported.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path
from urllib.request import urlopen

import artdrift_qwen_pilot as pilot

SHARD_COUNT = 4
SHARD_SIZE = 25
MODEL = "qwen3:4b"


def selected(manifest, shard):
    if shard not in range(SHARD_COUNT):
        raise ValueError("Invalid batch number")
    subset = manifest["artworks"][shard * SHARD_SIZE : (shard + 1) * SHARD_SIZE]
    if len(subset) != SHARD_SIZE:
        raise ValueError("Incomplete batch")
    return subset


def healthy():
    try:
        with urlopen("http://127.0.0.1:11434/api/tags", timeout=12) as res:
            payload = json.load(res)
        return bool(payload.get("models"))
    except Exception as exc:
        raise RuntimeError("Local Ollama not healthy or model not pulled") from exc


def execute(manifest, out, *, shard, model=MODEL, retries=2, timeout=330):
    if model != MODEL:
        raise ValueError("Actions uses only the explicitly pinned Qwen tag " + MODEL)
    if not healthy():
        raise RuntimeError("No locally pulled Ollama model")
    works = selected(manifest, shard)
    errors = []
    summaries = []
    for index, work in enumerate(works, 1):
        key = work["source_key"]
        target = pilot.record_path(out, work)
        prompt = pilot.prompt_for(work)
        fingerprint = pilot.source_fingerprint(work)
        prompt_hash = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        if target.is_file():
            previous = pilot.read_json(target)
            if (previous.get("source_key") == key and
                previous.get("source_fingerprint") == fingerprint and
                previous.get("prompt_sha256") == prompt_hash and
                previous.get("model") == model and
                isinstance(previous.get("draft"), dict)):
                summaries.append({"source_key": key, "status": "CACHED"})
                continue
        problem = None
        for attempt in range(1, retries + 1):
            try:
                draft, metrics = pilot.ollama_generate(prompt, model, timeout)
                flags = pilot.validate_draft(work, draft)
                status = "REVIEW_PENDING" if not flags else "HOLD"
                record = {
                    "schema_version": pilot.SCHEMA,
                    "source_key": key,
                    "source_fingerprint": fingerprint,
                    "prompt_sha256": prompt_hash,
                    "model": model,
                    "status": status,
                    "draft": draft,
                    "automated_flags": flags,
                    "metrics": metrics,
                    "generated_at_utc": __import__("datetime").datetime.now(
                        __import__("datetime").timezone.utc).isoformat(),
                    "editorial_semantic_verified": False,
                    "image_rights_certified": False,
                    "integrated_into_app": False,
                }
                pilot.atomic_json(target, record)
                summaries.append({
                    "source_key": key, "status": status,
                    "elapsed_ms": metrics.get("elapsed_ms"),
                    "auto_flags": flags,
                    "attempts": attempt,
                })
                print("QWEN_ARTWORK", shard, index, "of", len(works),
                      key, status, "attempt", attempt, flush=True)
                problem = None
                break
            except Exception as exc:
                # The next source ID is independent. A malformed record is
                # reported rather than silently replaced by fabricated text.
                problem = "%s: %s" % (type(exc).__name__, str(exc)[:280])
                print("QWEN_RETRY", shard, key, attempt, problem,
                      file=sys.stderr, flush=True)
                if attempt < retries:
                    time.sleep(2)
        if problem:
            errors.append({"source_key": key, "error": problem})
            summaries.append({"source_key": key, "status": "ERROR"})
    pilot.atomic_json(out / "shard_status.json", {
        "shard": shard, "size": len(works), "model": model,
        "successfully_generated": len(works) - len(errors),
        "errors": errors, "records": summaries,
    })
    pilot.report(manifest, out)
    print("SHARD_DONE", shard, "generated", len(works) - len(errors),
          "errors", len(errors), flush=True)
    return len(errors) == 0


def merge(manifest, from_dir, out):
    # Upload-artifact keeps each separate matrix artifact in its own folder.
    # Require exactly four shard directories and no duplicate canonical IDs.
    dirs = sorted(from_dir.glob("artdrift-qwen-100-shard-*"))
    if len(dirs) != SHARD_COUNT:
        print("SHARD_MISSING", len(dirs), "expected", SHARD_COUNT,
              file=sys.stderr)
    seen = set()
    errors = []
    for directory in dirs:
        status = directory / "shard_status.json"
        if status.is_file():
            obj = pilot.read_json(status)
            errors.extend(obj.get("errors", []))
        for path in sorted((directory / "records").glob("*.json")):
            obj = pilot.read_json(path)
            key = obj.get("source_key")
            if key not in {x["source_key"] for x in manifest["artworks"]}:
                raise ValueError("Unknown ID in artifact " + str(key))
            if key in seen:
                raise ValueError("Overlapping shard ID " + str(key))
            seen.add(key)
            target = out / "records" / path.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    summary = pilot.report(manifest, out)
    summary["shards_found"] = len(dirs)
    summary["shard_inference_errors"] = errors
    summary["all_100_inferred"] = (
        len(dirs) == SHARD_COUNT and summary["total_inferred"] == 100
        and not errors and summary["stale"] == 0)
    pilot.atomic_json(out / "merged_summary.json", summary)
    try:
        payload = pilot.export_semantic_input(manifest, out)
        print("SHARED_SEMANTIC_QA_READY", len(payload["records"]))
    except ValueError as exc:
        print("SHARED_SEMANTIC_QA_NOT_READY", exc)
    print("QWEN_100_MERGE", "inferred", summary["total_inferred"],
          "hold", summary["automated_hold"], "missing", summary["not_run"],
          "all_100", summary["all_100_inferred"])
    return summary["all_100_inferred"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("run", "merge"))
    parser.add_argument("--shard", type=int)
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--out", type=Path, default=Path("build/artdrift-qwen-pilot"))
    parser.add_argument("--from-dir", type=Path, default=Path("build/qwen-shards"))
    parser.add_argument("--timeout", type=int, default=330)
    args = parser.parse_args()
    manifest, counts = pilot.inspect_manifest()
    if args.command == "run":
        if args.shard is None:
            parser.error("--shard is required for run")
        ok = execute(manifest, args.out, shard=args.shard,
                     model=args.model, timeout=args.timeout)
    else:
        ok = merge(manifest, args.from_dir, args.out)
    if not ok:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
