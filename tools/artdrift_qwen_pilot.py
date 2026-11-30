#!/usr/bin/env python3
"""Offline-first, source-pinned Qwen editorial evaluation. No app catalog writes.

The only inference provider is a user-started Ollama server on loopback.
No model download, GitHub content publication, or external API calls occur.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "data/qwen_pilot/pilot_100.json"
LOCALES = ("it", "en", "fr", "es", "de", "pt")
SOURCES = ("aic", "cleveland", "met", "nga", "rijks", "smithsonian")
QUOTAS = (17, 17, 17, 17, 16, 16)
SCHEMA = "artdrift.qwen.editorial.pilot.v1"
PROMPT_VERSION = "artdrift-editorial-source-only-v1"
LOCAL_OLLAMA = "http://127.0.0.1:11434/api/generate"
OUTPUT_FIELDS = ("short", "detail")
SOURCE_FIELDS = (
    "id", "title", "artist_title", "date_display", "artwork_type_title",
    "medium_display", "dimensions_display", "technique_display",
    "place_of_origin", "credit_line", "museum_source", "museum_name",
    "museum_native_id", "rights_license", "rights_evidence_url",
    "remote_museum_url", "bootstrap_asset", "subject_terms",
    "is_public_domain",
)


def canonical_json(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))


def sha256(obj):
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def atomic_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(obj, ensure_ascii=False, indent=2,
                                    sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def normalized_source(row, source):
    native = str(row.get("museum_native_id") or row["id"])
    record = {field: row.get(field) for field in SOURCE_FIELDS}
    record["museum_source"] = source
    record["museum_name"] = row.get("museum_name") or "Art Institute of Chicago"
    record["museum_native_id"] = native
    record["subject_terms"] = row.get("subject_terms") or []
    return record


def inspect_manifest(root=ROOT, path=MANIFEST_PATH):
    """Fail closed on mismatched IDs, source drift, non-local images and quotas."""
    manifest = read_json(path)
    if manifest.get("schema_version") != SCHEMA or manifest.get("locales") != list(LOCALES):
        raise ValueError("Invalid pilot schema/locales")
    works = manifest.get("artworks")
    if not isinstance(works, list) or len(works) != 100:
        raise ValueError("Expected exactly 100 artwork records")
    sources = {}
    files = ("assets/gallery/catalog.json", "assets/museums/catalog.json")
    for filename in files:
        rows = read_json(root / filename)
        if not isinstance(rows, list):
            raise ValueError("Source catalog is not a list")
        for raw in rows:
            source = raw.get("museum_source") or "aic"
            key = source + ":" + str(raw.get("museum_native_id") or raw["id"])
            if key in sources:
                raise ValueError("Duplicate canonical source ID: " + key)
            sources[key] = (filename, normalized_source(raw, source))
    counts = Counter()
    seen = set()
    for item in works:
        key = item.get("source_key")
        row = item.get("source_record")
        if not isinstance(key, str) or not isinstance(row, dict):
            raise ValueError("Missing canonical record")
        if key in seen or key not in sources:
            raise ValueError("Duplicate or unknown source key: " + str(key))
        seen.add(key)
        filename, expected = sources[key]
        if filename != item.get("source_catalog") or row != expected:
            raise ValueError("Metadata drift for " + key)
        source = row["museum_source"]
        if source not in SOURCES:
            raise ValueError("Unexpected museum: " + source)
        counts[source] += 1
        if not row["title"] or not row["artist_title"] or not row["date_display"]:
            raise ValueError("Incomplete source metadata: " + key)
        if row["is_public_domain"] is not True:
            raise ValueError("Source no longer marks public domain: " + key)
        if source != "aic" and not (
            row["rights_license"] and
            str(row["rights_evidence_url"]).startswith("https://")
        ):
            raise ValueError("Missing image rights evidence reference: " + key)
        asset = row["bootstrap_asset"]
        prefix = ("assets/gallery/thumbs/" if source == "aic" else
                  "assets/museums/thumbs/")
        if not isinstance(asset, str) or not asset.startswith(prefix) or not asset.endswith(".webp"):
            raise ValueError("Missing safe local preview reference: " + key)
        actual = (root / asset).resolve()
        if not actual.is_relative_to(root.resolve()) or not actual.is_file():
            raise ValueError("Missing local WebP: " + asset)
        if actual.stat().st_size < 200:
            raise ValueError("Unexpectedly small WebP: " + asset)
    if tuple(counts.get(source, 0) for source in SOURCES) != QUOTAS:
        raise ValueError("Six-museum quotas are not satisfied: " + str(counts))
    return manifest, dict(sorted(counts.items()))


def source_fingerprint(item):
    return sha256(item["source_record"])


def prompt_for(item):
    r = item["source_record"]
    grounded = {
        "source_key": item["source_key"],
        "museum": r["museum_name"],
        "title": r["title"],
        "artist": r["artist_title"],
        "date": r["date_display"],
        "type": r["artwork_type_title"],
        "medium": r["medium_display"],
        "dimensions": r["dimensions_display"],
        "technique": r["technique_display"],
        "origin": r["place_of_origin"],
        "credit": r["credit_line"],
        "subject_terms": r["subject_terms"],
    }
    instructions = (
        "You are writing source-grounded museum catalogue drafts. "
        "Use ONLY these supplied fields; never assert art movements, stories, "
        "biographies, meanings, provenance, techniques or historical context "
        "not explicitly present. An empty field means UNKNOWN. "
        "Do not infer facts from the title or from the image: you cannot see it. "
        "Do not quote or paraphrase any museum's narrative descriptions. "
        "Generate polished but strictly factual, non-repetitive text in six "
        "locales: Italian (it), English (en), French (fr), Spanish (es), "
        "German (de), Portuguese (pt). Preserve proper names and dates. "
        "Classification is copied verbatim from supplied type and medium. "
        "Return a single JSON object with exactly this shape: "
        '{"classification":{"artwork_type":"original type","medium":"original medium"},'
        '"locales":{"it":{"short":"one factual sentence","detail":"two factual sentences"},'
        '"en":{"short":"...","detail":"..."},'
        '"fr":{"short":"...","detail":"..."},'
        '"es":{"short":"...","detail":"..."},'
        '"de":{"short":"...","detail":"..."},'
        '"pt":{"short":"...","detail":"..."}}}. '
        "When little information exists, be brief rather than hallucinating. "
        "No markdown, HTML, citations, URLs, vague historical speculation "
        "or unsupported dates. Source record follows: "
    )
    return PROMPT_VERSION + "\n" + instructions + canonical_json(grounded)


def validate_draft(item, draft):
    """Deterministic lint only. Never interpreted as AI semantic approval."""
    flags = []
    if not isinstance(draft, dict) or set(draft) != {"classification", "locales"}:
        return ["INVALID_TOP_LEVEL_SCHEMA"]
    source = item["source_record"]
    expected = {"artwork_type": source["artwork_type_title"] or "",
                "medium": source["medium_display"] or ""}
    if draft.get("classification") != expected:
        flags.append("CLASSIFICATION_SOURCE_MISMATCH")
    locales = draft.get("locales")
    if not isinstance(locales, dict) or set(locales) != set(LOCALES):
        return flags + ["INCOMPLETE_LOCALES"]
    raw_facts = " ".join(str(source.get(key) or "") for key in SOURCE_FIELDS
                         if key != "subject_terms")
    raw_facts += " " + " ".join(source.get("subject_terms") or [])
    allowed_numbers = set(re.findall(r"\d+", raw_facts))
    texts = []
    for locale in LOCALES:
        entry = locales[locale]
        if not isinstance(entry, dict) or set(entry) != set(OUTPUT_FIELDS):
            flags.append("MALFORMED_LOCALE_" + locale)
            continue
        for field in OUTPUT_FIELDS:
            value = entry[field]
            if not isinstance(value, str) or not 15 <= len(value.strip()) <= 700:
                flags.append("BAD_LENGTH_" + locale + "_" + field)
                continue
            if re.search(r"<[^>]*>|https?://|\x00", value, re.I):
                flags.append("HTML_URL_OR_CONTROL_" + locale + "_" + field)
            if set(re.findall(r"\d+", value)) - allowed_numbers:
                flags.append("UNSUPPORTED_NUMBER_" + locale + "_" + field)
            texts.append((locale, field, " ".join(value.casefold().split())))
    seen_texts = {}
    for locale, field, value in texts:
        previous = seen_texts.get((field, value))
        if previous is not None and previous != locale:
            flags.append("IDENTICAL_TRANSLATION_" + locale + "_" + field)
        seen_texts[(field, value)] = locale
    return sorted(set(flags))


def ollama_residency(model, timeout=5):
    """Ollama-reported model residency, NOT peak system RAM or GPU usage."""
    try:
        with urlopen("http://127.0.0.1:11434/api/ps", timeout=timeout) as response:
            payload = json.load(response)
        for entry in payload.get("models", []):
            if entry.get("name") == model or entry.get("model") == model:
                return {
                    "model_digest": entry.get("digest"),
                    "model_file_size_bytes": entry.get("size"),
                    "ollama_reported_size_vram_bytes": entry.get("size_vram"),
                }
    except (OSError, ValueError, TimeoutError, URLError):
        pass
    return {}


def ollama_generate(prompt, model, timeout):
    if not model.lower().startswith("qwen"):
        raise ValueError("Qwen model required; no arbitrary remote provider")
    request = Request(
        LOCAL_OLLAMA,
        data=json.dumps({
            "model": model, "prompt": prompt, "stream": False,
            "think": False,
            "format": "json",
            "options": {"temperature": 0.1, "num_ctx": 4096,
                        "num_predict": 1700}
        }).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    start = time.perf_counter()
    with urlopen(request, timeout=timeout) as response:
        payload = json.load(response)
    elapsed_ms = round((time.perf_counter() - start) * 1000)
    if payload.get("error"):
        raise RuntimeError(str(payload["error"]))
    output = payload.get("response")
    if not isinstance(output, str):
        raise ValueError("Ollama returned no text")
    return json.loads(output), {
        "elapsed_ms": elapsed_ms,
        "prompt_tokens": payload.get("prompt_eval_count"),
        "output_tokens": payload.get("eval_count"),
        "ollama_total_ns": payload.get("total_duration"),
        "ollama_load_ns": payload.get("load_duration"),
        "ollama_eval_ns": payload.get("eval_duration"),
        **ollama_residency(model),
    }


def record_path(out, item):
    # Source keys contain only a trusted provider name and a numeric/native ID.
    name = re.sub(r"[^a-zA-Z0-9_-]+", "_", item["source_key"])
    return out / "records" / (name + ".json")


def generate(manifest, out, model, limit, timeout):
    produced = 0
    cached = 0
    hold = 0
    for item in manifest["artworks"][:limit]:
        path = record_path(out, item)
        prompt = prompt_for(item)
        fingerprint = source_fingerprint(item)
        phash = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        if path.is_file():
            previous = read_json(path)
            if (previous.get("source_fingerprint") == fingerprint and
                previous.get("prompt_sha256") == phash and
                previous.get("model") == model and
                previous.get("status") in ("REVIEW_PENDING", "HOLD")):
                cached += 1
                continue
        try:
            draft, metrics = ollama_generate(prompt, model, timeout)
            flags = validate_draft(item, draft)
            status = "HOLD" if flags else "REVIEW_PENDING"
            if flags:
                hold += 1
            atomic_json(path, {
                "schema_version": SCHEMA,
                "source_key": item["source_key"],
                "source_fingerprint": fingerprint,
                "prompt_sha256": phash,
                "model": model, "status": status,
                "draft": draft, "automated_flags": flags,
                "metrics": metrics,
                "generated_at_utc": datetime.now(timezone.utc).isoformat(),
                "editorial_semantic_verified": False,
                "image_rights_certified": False,
                "integrated_into_app": False,
            })
            produced += 1
        except (URLError, TimeoutError, ValueError, RuntimeError,
                json.JSONDecodeError) as exc:
            print("GENERATION_BLOCKED", item["source_key"], str(exc),
                  file=sys.stderr)
            # Do not silently convert missing local model into 100 failed works.
            raise
    print("QWEN_GENERATE", "new", produced, "cached", cached,
          "auto_hold", hold, "requested", limit)


def report(manifest, out, decisions=None):
    rows = []
    for item in manifest["artworks"]:
        path = record_path(out, item)
        if not path.is_file():
            rows.append({"source_key": item["source_key"], "status": "NOT_RUN"})
            continue
        data = read_json(path)
        prompt = prompt_for(item)
        expected_prompt_hash = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        if (data.get("schema_version") != SCHEMA or
            data.get("source_key") != item["source_key"] or
            data.get("source_fingerprint") != source_fingerprint(item) or
            data.get("prompt_sha256") != expected_prompt_hash):
            rows.append({"source_key": item["source_key"], "status": "STALE"})
            continue
        flags = validate_draft(item, data.get("draft"))
        status = "HOLD" if flags else "REVIEW_PENDING"
        m = data.get("metrics") or {}
        rows.append({"source_key": item["source_key"],
                     "museum_source": item["source_record"]["museum_source"],
                     "status": status, "flags": flags, "model": data.get("model"),
                     "elapsed_ms": m.get("elapsed_ms"),
                     "prompt_tokens": m.get("prompt_tokens"),
                     "output_tokens": m.get("output_tokens"),
                     "model_file_size_bytes": m.get("model_file_size_bytes"),
                     "ollama_reported_size_vram_bytes": m.get("ollama_reported_size_vram_bytes")})
    counts = Counter(r["status"] for r in rows)
    times = [r["elapsed_ms"] for r in rows
             if isinstance(r.get("elapsed_ms"), (int, float))]
    token_out = [r["output_tokens"] for r in rows
                 if isinstance(r.get("output_tokens"), (int, float))]
    reviewer = {"reviewed": 0, "rejected": 0, "rejection_rate": None}
    if decisions is not None:
        audited = read_json(decisions)
        if not isinstance(audited, list):
            raise ValueError("Reviewer decisions must be a list")
        known = {x["source_key"] for x in manifest["artworks"]}
        unique = set()
        for d in audited:
            if d.get("source_key") not in known or d["source_key"] in unique:
                raise ValueError("Unknown/duplicate review decision")
            if d.get("decision") not in ("APPROVE", "REJECT", "HOLD"):
                raise ValueError("Invalid reviewer decision")
            unique.add(d["source_key"])
        reviewer["reviewed"] = len(unique)
        reviewer["rejected"] = sum(d["decision"] == "REJECT" for d in audited)
        reviewer["rejection_rate"] = (
            round(reviewer["rejected"] / len(unique), 4) if unique else None
        )
    summary = {
        "schema_version": SCHEMA,
        "total_sources": 100,
        "six_locale_drafts_review_pending": counts["REVIEW_PENDING"],
        "automated_hold": counts["HOLD"],
        "not_run": counts["NOT_RUN"],
        "stale": counts["STALE"],
        "total_inferred": counts["REVIEW_PENDING"] + counts["HOLD"],
        "mean_elapsed_ms": round(sum(times) / len(times)) if times else None,
        "total_output_tokens_reported": sum(token_out) if token_out else None,
        "local_model_ram_peak_measured": False,
        "max_ollama_reported_size_vram_bytes": max(
            (r["ollama_reported_size_vram_bytes"] for r in rows
             if isinstance(r.get("ollama_reported_size_vram_bytes"), (int, float))),
            default=None),
        "model_cost_eur": None,
        "source_fact_check_completed": False,
        "semantic_translation_review_completed": False,
        "image_rights_certified": False,
        "integrated_into_app": 0,
        "human_review": reviewer,
        "automated_hold_rate": round(
            counts["HOLD"] / (counts["REVIEW_PENDING"] + counts["HOLD"]), 4
        ) if counts["REVIEW_PENDING"] + counts["HOLD"] else None,
    }
    atomic_json(out / "report.json", summary)
    (out / "metrics.csv").parent.mkdir(parents=True, exist_ok=True)
    with (out / "metrics.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file,
            fieldnames=("source_key", "museum_source", "status", "flags",
                        "model", "elapsed_ms", "prompt_tokens", "output_tokens",
                        "model_file_size_bytes", "ollama_reported_size_vram_bytes"),
            extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "flags": "|".join(row.get("flags", []))})
    print("QWEN_REPORT", canonical_json(summary))
    return summary


def export_semantic_input(manifest, out):
    """Thin adapter for Core's shared semantic_qa.py; never embed/copy that engine."""
    records = []
    for item in manifest["artworks"]:
        path = record_path(out, item)
        if not path.is_file():
            continue
        data = read_json(path)
        prompt_hash = hashlib.sha256(prompt_for(item).encode("utf-8")).hexdigest()
        if (data.get("schema_version") != SCHEMA or
            data.get("source_key") != item["source_key"] or
            data.get("source_fingerprint") != source_fingerprint(item) or
            data.get("prompt_sha256") != prompt_hash or
            validate_draft(item, data.get("draft"))):
            continue
        drafts = data["draft"]["locales"]
        source = item["source_record"]
        refs = [source.get("remote_museum_url"), source.get("rights_evidence_url")]
        records.append({
            "id": item["source_key"],
            "source": drafts["en"],
            "translations": {lang: drafts[lang] for lang in LOCALES if lang != "en"},
            "protectedTerms": [],
            "context": {
                "pinned_museum": source["museum_name"],
                "source_metadata": {
                    "title": source["title"], "artist": source["artist_title"],
                    "date": source["date_display"], "type": source["artwork_type_title"],
                    "medium": source["medium_display"],
                },
                "english_pivot_is_ai_draft_not_verified_source": True,
            },
            "sourceRefs": [v for v in refs if isinstance(v, str) and v.startswith("https://")],
        })
    if not records:
        raise ValueError("No current, structurally complete Qwen drafts to export")
    payload = {
        "schemaVersion": 1,
        "adapter": "artdrift_qwen_source_grounded_v1",
        "privacy": "PUBLIC_EDITORIAL",
        "sourceLocale": "en",
        "targetLocales": [lang for lang in LOCALES if lang != "en"],
        "domainRubric": ("Compare artist identity, source-only painting classification, "
                        "medium, date, place, negations and factual assertions across languages. "
                        "English is an UNVERIFIED AI pivot, not authoritative museum history. "
                        "Never claim source fact checking or rights certification."),
        "records": records,
    }
    atomic_json(out / "semantic_qa_input.json", payload)
    print("SEMANTIC_QA_ADAPTER", len(records), "records",
          len(records) * 5, "comparisons", "OFFLINE_REVIEW_REQUIRED")
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("inspect", "generate", "report", "export-semantic"))
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--manifest", type=Path, default=MANIFEST_PATH)
    parser.add_argument("--out", type=Path, default=Path("build/artdrift-qwen-pilot"))
    parser.add_argument("--model", default="qwen3:4b")
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--decisions", type=Path, default=None)
    args = parser.parse_args()
    if not 1 <= args.limit <= 100 or args.timeout < 1:
        parser.error("limit must be 1..100 and timeout must be positive")
    manifest, counts = inspect_manifest(args.root, args.manifest)
    if args.command == "inspect":
        atomic_json(args.out / "inventory.json", {
            "status": "SOURCE_MANIFEST_VERIFIED", "total": 100,
            "by_museum_source": counts, "locales": list(LOCALES),
            "model_invoked": False, "image_rights_certified": False,
        })
        print("QWEN_PILOT_SOURCE_PASS", counts)
    elif args.command == "generate":
        generate(manifest, args.out, args.model, args.limit, args.timeout)
        report(manifest, args.out)
    elif args.command == "export-semantic":
        export_semantic_input(manifest, args.out)
    else:
        report(manifest, args.out, args.decisions)


if __name__ == "__main__":
    main()
