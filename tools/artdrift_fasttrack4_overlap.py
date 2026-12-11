#!/usr/bin/env python3
"""Fast Track IA 4.0: exact Commons file overlap against bundled app catalog.

A matching Commons file proves prior use of that *file*; a missing match does
NOT prove a new artwork, rights, official museum ownership or safe publication.
Read-only for app content: only produces a source-HOLD audit JSON.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import unicodedata
from urllib.parse import unquote, urlsplit

LEDGER_SCHEMA = "artdrift.fasttrack4.immutable_source_ledger.v1"
MAX_BATCH = 100


def commons_identity(raw: object) -> str | None:
    if not isinstance(raw, str):
        return None
    try:
        parts = urlsplit(raw)
        if (parts.scheme != "https"
                or parts.hostname != "commons.wikimedia.org"
                or parts.username is not None
                or parts.password is not None
                or parts.port not in (None, 443)
                or not parts.path.startswith("/wiki/File:")):
            return None
        name = unicodedata.normalize("NFC", unquote(parts.path[len("/wiki/File:"):]))
        name = name.replace(" ", "_")
        return name if name and "/" not in name else None
    except (ValueError, TypeError):
        return None


def read_catalog(path: Path) -> list[dict]:
    doc = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(doc, list):
        rows = doc
    elif isinstance(doc, dict):
        collections = [doc[k] for k in ("artworks", "objects", "items", "catalog", "works")
                       if isinstance(doc.get(k), list)]
        if len(collections) != 1:
            raise ValueError(f"Unknown catalog container: {path}")
        rows = collections[0]
    else:
        raise ValueError(f"Unknown catalog structure: {path}")
    if not all(isinstance(row, dict) for row in rows):
        raise ValueError(f"Non-object catalog entries: {path}")
    return rows


def reconcile(ledger: dict, catalogs: dict[str, list[dict]]) -> dict:
    if (ledger.get("schema") != LEDGER_SCHEMA
            or ledger.get("source_only") is not True
            or ledger.get("app_artworks_integrated") != 0
            or ledger.get("new_museums_integrated") != 0):
        raise ValueError("Untrusted or publishable source ledger")
    candidates = ledger.get("candidates")
    if not isinstance(candidates, list):
        raise ValueError("Missing canonical candidates")
    source_urls: dict[str, str] = {}
    for c in candidates:
        if not isinstance(c, dict) or c.get("commercial_release_approved") is not False:
            raise ValueError("Candidate incorrectly marked licensed")
        identity = commons_identity(c.get("commons_page"))
        ident = c.get("source_id")
        if not isinstance(ident, str) or not identity or ident in source_urls:
            raise ValueError("Nonunique or invalid Commons candidate")
        source_urls[ident] = identity
    if len(source_urls) != ledger.get("distinct_source_ids"):
        raise ValueError("Source count does not equal immutable ledger")

    # Exact canonical Commons page filename is the only overlap key.
    image_paths: dict[str, set[str]] = defaultdict(set)
    scanned_entries = 0
    for filename, rows in sorted(catalogs.items()):
        for row in rows:
            scanned_entries += 1
            if not isinstance(row, dict):
                raise ValueError("Non-object artwork in existing catalog")
            for field in ("rights_evidence_url", "remote_museum_url"):
                exact = commons_identity(row.get(field))
                if exact:
                    image_paths[exact].add(f"{filename}#{row.get('source_identity') or row.get('id')}")
    hits, remaining = [], []
    for c in candidates:
        ident = c["source_id"]
        matches = sorted(image_paths.get(source_urls[ident], ()))
        if matches:
            hits.append({
                "source_id": ident, "commons_page": c["commons_page"],
                "bundled_exact_file_matches": matches,
                "status": "EXACT_COMMONS_FILE_ALREADY_IN_APP",
            })
        else:
            remaining.append(ident)
    # Keep upstream per-museum fair review order, not source-ID sorted order.
    previous_order = [x for b in ledger.get("review_batches", [])
                      for x in b.get("source_ids", [])]
    if len(previous_order) != len(source_urls) or set(previous_order) != set(source_urls):
        raise ValueError("Missing or repeated source IDs in immutable review plan")
    remaining_set = set(remaining)
    ordered = [ident for ident in previous_order if ident in remaining_set]
    groups = [
        {"batch": i // MAX_BATCH + 1, "source_ids": ordered[i:i+MAX_BATCH],
         "status": "HOLD_OBJECT_ARTIST_RIGHTS_IMAGE_PIXELS"}
        for i in range(0, len(ordered), MAX_BATCH)
    ]
    return {
        "schema": "artdrift.fasttrack4.exact_commons_overlap.v1",
        "source_run_id": ledger["source_run_id"],
        "source_only": True, "app_artworks_integrated": 0,
        "new_museums_integrated": 0,
        "candidate_ids_reconciled": len(source_urls),
        "catalog_file_count": len(catalogs),
        "catalog_entries_scanned": scanned_entries,
        "exact_commons_file_overlap_count": len(hits),
        "candidate_files_without_exact_match": len(remaining),
        "note": "No exact file match does NOT certify novel artwork, rights or museum ownership.",
        "already_bundled_file_matches": hits,
        "remaining_source_review_batches": groups,
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ledger", required=True, type=Path)
    p.add_argument("--catalog-dir", required=True, type=Path)
    p.add_argument("--gallery", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    paths = sorted(args.catalog_dir.glob("catalog*.json")) + [args.gallery]
    if not paths or not all(path.is_file() for path in paths):
        raise FileNotFoundError("Missing pinned source catalogs")
    catalogs = {str(path): read_catalog(path) for path in paths}
    ledger = json.loads(args.ledger.read_text(encoding="utf-8"))
    result = reconcile(ledger, catalogs)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False,
                                   sort_keys=True) + "\n", encoding="utf-8")
    print("FASTTRACK4_EXACT_FILE_OVERLAP", result["exact_commons_file_overlap_count"],
          "REMAINING_SOURCE_HOLD", result["candidate_files_without_exact_match"],
          "CATALOG_ENTRIES_SCANNED", result["catalog_entries_scanned"])


if __name__ == "__main__":
    main()
