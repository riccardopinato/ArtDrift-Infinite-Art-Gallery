#!/usr/bin/env python3
"""Second-pass, source-bound editorial repair of the 100 Qwen3 artwork drafts.

Never auto-approves copy or modifies the app. Imported records must come from
the successful, immutable GitHub Actions run 46330547498. The 51 no-HOLD
drafts are preserved byte-for-byte, and only the 49 HOLD drafts are repaired.
A purely metadata-based fallback may be used, clearly tagged NOT_QWEN.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time

import artdrift_qwen_pilot as pilot
from artdrift_qwen_actions_batch import MODEL, SHARD_COUNT, SHARD_SIZE, healthy, selected

ORIGINAL_ACTION_RUN = 46330547498
PROMPT_VERSION = "artdrift-editorial-source-only-repair-v2"
LANGUAGE = {
    "it": ("«{title}» è un'opera di {artist}, datata {date}.",
           "Nel catalogo di {museum} è classificata come dipinto.",
           "Il materiale registrato è «{medium}».",
           "Il materiale non è specificato nei metadati disponibili."),
    "en": ("“{title}” is a work by {artist}, dated {date}.",
           "The {museum} catalogue classifies it as a painting.",
           "The recorded medium is “{medium}”.",
           "The available metadata do not specify a medium."),
    "fr": ("« {title} » est une œuvre de {artist}, datée de {date}.",
           "Le catalogue de {museum} la classe parmi les peintures.",
           "Le matériau indiqué est « {medium} ».",
           "Les métadonnées disponibles ne précisent pas le matériau."),
    "es": ("«{title}» es una obra de {artist}, fechada en {date}.",
           "El catálogo de {museum} la clasifica como pintura.",
           "El material registrado es «{medium}».",
           "Los metadatos disponibles no especifican el material."),
    "de": ("„{title}“ ist ein Werk von {artist} aus der Zeit {date}.",
           "Der Katalog von {museum} führt das Werk als Gemälde.",
           "Als Material ist „{medium}“ angegeben.",
           "Das Material ist in den verfügbaren Metadaten nicht angegeben."),
    "pt": ("“{title}” é uma obra de {artist}, datada de {date}.",
           "O catálogo de {museum} classifica a obra como pintura.",
           "O material registrado é “{medium}”.",
           "Os metadados disponíveis não especificam o material."),
}


def trusted_original(item, seed):
    path = pilot.record_path(seed, item)
    if not path.is_file():
        raise ValueError("Original GitHub artifact missing " + item["source_key"])
    record = pilot.read_json(path)
    expected = hashlib.sha256(pilot.prompt_for(item).encode("utf-8")).hexdigest()
    if (record.get("source_key") != item["source_key"] or
        record.get("schema_version") != pilot.SCHEMA or
        record.get("source_fingerprint") != pilot.source_fingerprint(item) or
        record.get("prompt_sha256") != expected or
        record.get("model") != MODEL or
        not isinstance(record.get("draft"), dict)):
        raise ValueError("Original evidence identity/hash mismatch " + item["source_key"])
    flags = pilot.validate_draft(item, record["draft"])
    if record.get("status") != ("HOLD" if flags else "REVIEW_PENDING"):
        raise ValueError("Original status disagrees with revalidated draft " + item["source_key"])
    return record, flags


def source_only_template(item):
    """Last-resort transparent fallback: uses only original museum metadata.

    Intentional simplicity: source fields are quoted verbatim, not guessed or
    silently 'translated'; localized connective sentences are reviewed code.
    NOT a Qwen inference and NOT editorial acceptance.
    """
    s = item["source_record"]
    title = s["title"]
    artist = s["artist_title"]
    date = s["date_display"]
    museum = s["museum_name"]
    medium = s.get("medium_display") or ""
    if s.get("artwork_type_title") != "Painting":
        raise ValueError("Safe template supports only explicit Painting sources")
    locales = {}
    for locale, (short_t, detail_t, medium_t, missing_t) in LANGUAGE.items():
        fields = {"title": title, "artist": artist, "date": date,
                  "museum": museum, "medium": medium}
        locales[locale] = {
            "short": short_t.format_map(fields),
            "detail": detail_t.format_map(fields) + " " + (
                medium_t.format_map(fields) if medium else missing_t),
        }
    return {
        "classification": {
            "artwork_type": s.get("artwork_type_title") or "",
            "medium": medium,
        },
        "locales": locales,
    }


def repair_prompt(item, flags, *, attempt):
    s = item["source_record"]
    ground = {
        "title_exact": s["title"], "artist_exact": s["artist_title"],
        "artwork_date_exact": s["date_display"], "museum_exact": s["museum_name"],
        "type_exact": s["artwork_type_title"],
        "medium_exact": s["medium_display"] or "",
        "dimensions_exact": s["dimensions_display"] or "",
        "technique_exact": s["technique_display"] or "",
        "origin_exact": s["place_of_origin"] or "",
        "credit_exact": s["credit_line"] or "",
        "subject_terms_exact": s["subject_terms"] or [],
    }
    return "\n".join((
        PROMPT_VERSION,
        "You are correcting a REJECTED museum-source draft. Start from the",
        "authoritative metadata below, not from the previous draft.",
        "The previous automated failure categories were " + ", ".join(flags) + ".",
        "Return ONE valid JSON object, not explanation, with keys",
        '{"classification":{"artwork_type":"","medium":""},"locales":{',
        '"it":{"short":"","detail":""},"en":{"short":"","detail":""},',
        '"fr":{"short":"","detail":""},"es":{"short":"","detail":""},',
        '"de":{"short":"","detail":""},"pt":{"short":"","detail":""}}}.',
        "Every short/detail is a full natural sentence at least 15 characters;",
        "detail contains one or two source-only sentences, preferably not a",
        "repetitive attribute list. Each locale must be in its ACTUAL language.",
        "Copy artwork_type and medium EXACTLY from authoritative source;",
        "medium may be empty string: NEVER invent a medium or a technique.",
        "Preserve exact artist and title and distinguish artist lifespan dates",
        "inside titles from artwork creation date. Dates must match metadata.",
        "Do NOT fabricate stylistic movements, color, composition, narrative,",
        "imagery, biography, symbolism, history, acquisitions, collections.",
        "There is no image available: do not infer what is depicted.",
        "Use ONLY these metadata fields. No external knowledge and no links.",
        "Do not invent or alter any numbers, years, centuries or ranges.",
        "Avoid identical Spanish/Portuguese or any identical locale sentences.",
        "If metadata is sparse, write a natural, BRIEF work/author/date",
        "sentence and a museum/type sentence, rather than inventing details.",
        "Use correct Italian, English, French, Spanish, German, Portuguese.",
        "If title is in Dutch, preserve the original, do not pretend to know",
        "what it represents. A source medium of empty string stays unknown.",
        "No markdown or additional properties. No trailing commas.",
        "IMPORTANT: every key short/detail must be present in all six locales.",
        "Try harder to follow these constraints than any previous generation."
        if attempt > 1 else "Source metadata must be treated as ground truth.",
        pilot.canonical_json(ground),
    ))


def repair_record(item, old, old_flags, *, model=MODEL, retries=2, timeout=330):
    errors = []
    accepted = None
    attempts = 0
    for attempt in range(1, retries + 1):
        attempts = attempt
        prompt = repair_prompt(item, old_flags, attempt=attempt)
        try:
            draft, metrics = pilot.ollama_generate(prompt, model, timeout)
            if not isinstance(draft, dict):
                raise ValueError("Qwen returned a nonobject")
            # Classification is a machine copy of canonical museum metadata,
            # never a guessed model claim.
            s = item["source_record"]
            draft["classification"] = {
                "artwork_type": s["artwork_type_title"] or "",
                "medium": s["medium_display"] or "",
            }
            flags = pilot.validate_draft(item, draft)
            if flags:
                errors.append({"attempt": attempt, "validation_flags": flags})
                continue
            accepted = {
                "draft": draft, "metrics": metrics,
                "repair_prompt_sha256": hashlib.sha256(
                    prompt.encode("utf-8")).hexdigest(),
                "repair_method": "QWEN_REGENERATED",
            }
            break
        except Exception as exc:
            errors.append({"attempt": attempt,
                           "generation_error": type(exc).__name__ + ": " + str(exc)[:240]})
            if attempt < retries:
                time.sleep(2)

    if accepted is None:
        # Deterministic fallback uses only actual catalogue fields; NEVER
        # mislabel it as a Qwen-generated repair.
        draft = source_only_template(item)
        flags = pilot.validate_draft(item, draft)
        if flags:
            raise ValueError("Safe template failed lint for " + item["source_key"]
                             + " " + str(flags))
        accepted = {
            "draft": draft, "metrics": {},
            "repair_method": "SOURCE_METADATA_TEMPLATE_NOT_QWEN",
            "repair_prompt_sha256": None,
        }

    updated = {**old, "draft": accepted["draft"], "status": "REVIEW_PENDING",
               "automated_flags": [], "editorial_semantic_verified": False,
               "image_rights_certified": False, "integrated_into_app": False,
               "repair": {
                   "original_actions_run_id": ORIGINAL_ACTION_RUN,
                   "original_status": old["status"],
                   "original_flags": old_flags,
                   "method": accepted["repair_method"],
                   "attempts": attempts,
                   "attempt_problems": errors,
                   "repair_prompt_sha256": accepted["repair_prompt_sha256"],
                   "original_qwen_metrics": old.get("metrics"),
                   "repair_qwen_metrics": accepted["metrics"],
                   "corrected_at_utc": datetime.now(timezone.utc).isoformat(),
                   "still_requires_semantic_and_factual_review": True,
               }}
    return updated


def verify_seed(manifest, seed):
    all_orig = [trusted_original(item, seed) for item in manifest["artworks"]]
    flag_counts = Counter(f for _, flags in all_orig for f in flags)
    museum_hold = Counter(item["source_record"]["museum_source"]
                          for item, (_, flags) in zip(manifest["artworks"], all_orig) if flags)
    if len(all_orig) != 100:
        raise ValueError("Expected 100 source-linked original records")
    hold = sum(bool(flags) for _, flags in all_orig)
    if hold != 49:
        raise ValueError("Expected 49 original HOLDs, received " + str(hold))
    return {"source_run": ORIGINAL_ACTION_RUN, "total": 100,
            "original_hold": hold, "original_review_pending": 100 - hold,
            "flag_counts": dict(flag_counts), "museum_holds": dict(museum_hold)}


def run_shard(manifest, seed, out, *, shard, model=MODEL, retries=2, timeout=330):
    if model != MODEL:
        raise ValueError("Expected pinned Qwen model " + MODEL)
    info = verify_seed(manifest, seed)
    if not healthy():
        raise RuntimeError("Qwen server not responding")
    records = selected(manifest, shard)
    methods, failures = Counter(), []
    for index, item in enumerate(records, 1):
        old, flags = trusted_original(item, seed)
        target = pilot.record_path(out, item)
        try:
            if flags:
                new = repair_record(item, old, flags, model=model,
                                    retries=retries, timeout=timeout)
                method = new["repair"]["method"]
            else:
                new, method = old, "QWEN_ORIGINAL_PRESERVED"
            if pilot.validate_draft(item, new["draft"]):
                raise ValueError("Post-repair structure not valid")
            pilot.atomic_json(target, new)
            methods[method] += 1
            print("REPAIR_PROGRESS", shard, index, "of", len(records),
                  item["source_key"], method, flush=True)
        except Exception as exc:
            failures.append({"source_key": item["source_key"], "error": str(exc)[:300]})
            # Keep original evidence rather than dropping record.
            pilot.atomic_json(target, old)
            print("REPAIR_FAILED", item["source_key"], str(exc),
                  file=sys.stderr, flush=True)
    pilot.atomic_json(out / "shard_status.json", {
        "source_run": ORIGINAL_ACTION_RUN, "shard": shard,
        "methods": dict(methods), "failures": failures,
        "expected_original_holds": info["original_hold"],
        "total": len(records),
    })
    pilot.report(manifest, out)
    return not failures


def merge(manifest, shards, out):
    folders = sorted(shards.glob("artdrift-qwen-repair-shard-*"))
    if len(folders) != SHARD_COUNT:
        raise ValueError("Expected exactly four nonempty repair shards")
    known = {row["source_key"]: row for row in manifest["artworks"]}
    seen, methods, failures = set(), Counter(), []
    for folder in folders:
        status = pilot.read_json(folder / "shard_status.json")
        methods.update(status["methods"])
        failures.extend(status["failures"])
        for path in (folder / "records").glob("*.json"):
            record = pilot.read_json(path)
            key = record["source_key"]
            if key not in known or key in seen:
                raise ValueError("Unknown or duplicate result record " + key)
            seen.add(key)
            item = known[key]
            if (record.get("schema_version") != pilot.SCHEMA or
                record.get("source_fingerprint") != pilot.source_fingerprint(item) or
                record.get("prompt_sha256") != hashlib.sha256(
                    pilot.prompt_for(item).encode("utf-8")).hexdigest()):
                raise ValueError("Source provenance drift " + key)
            dest = pilot.record_path(out, item)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, dest)
    if seen != set(known):
        raise ValueError("Source records missing: " + str(sorted(set(known) - seen)))
    report = pilot.report(manifest, out)
    if sum(methods.values()) != 100:
        raise ValueError("Expected exactly 100 method attestations")
    all_usable = not failures and report["automated_hold"] == 0 and report["not_run"] == 0
    qa = pilot.export_semantic_input(manifest, out)
    if len(qa["records"]) != report["six_locale_drafts_review_pending"]:
        raise ValueError("Inconsistent semantic QA candidate count")
    result = {
        "source_actions_run": ORIGINAL_ACTION_RUN,
        "methods": dict(methods), "failed": failures,
        "all_100_structurally_valid": all_usable,
        "structural_review_pending": report["six_locale_drafts_review_pending"],
        "automated_hold": report["automated_hold"],
        "semantic_qa_produced": len(qa["records"]),
        "museum_source_fact_check_completed": False,
        "all_languages_semantically_verified": False,
        "approved_for_app_integration": 0,
        "original_qwen_drafts_preserved": methods["QWEN_ORIGINAL_PRESERVED"],
        "source_only_fallbacks_not_qwen": methods["SOURCE_METADATA_TEMPLATE_NOT_QWEN"],
    }
    pilot.atomic_json(out / "repair_summary.json", result)
    print("QWEN_REPAIR_FINAL", pilot.canonical_json(result), flush=True)
    return all_usable


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=("audit", "run", "merge"))
    p.add_argument("--seed", type=Path, default=Path("build/qwen-seed"))
    p.add_argument("--shards", type=Path, default=Path("build/qwen-repair-shards"))
    p.add_argument("--out", type=Path, default=Path("build/qwen-repaired"))
    p.add_argument("--shard", type=int)
    p.add_argument("--timeout", type=int, default=330)
    args = p.parse_args()
    manifest, _ = pilot.inspect_manifest()
    if args.command == "audit":
        result = verify_seed(manifest, args.seed)
        pilot.atomic_json(args.out / "original_49_hold_audit.json", result)
        print("ORIGINAL_HOLD_AUDIT", pilot.canonical_json(result))
        return
    if args.command == "run":
        if args.shard is None:
            p.error("--shard required")
        ok = run_shard(manifest, args.seed, args.out,
                       shard=args.shard, timeout=args.timeout)
    else:
        ok = merge(manifest, args.shards, args.out)
    if not ok:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
