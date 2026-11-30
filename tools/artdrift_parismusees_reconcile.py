#!/usr/bin/env python3
"""Merge a locally verified Paris Musées batch onto a newer PR head, offline.

Source rights are checked independently for every staged record. A conflicting
source ID or source/native inventory is never overwritten. The caller must
re-run catalog tests on the reconciled tree before pushing without force.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

from PIL import Image
from artdrift_parismusees_verified_import import (
    AUDIT, COUNTS, LICENCE, PACK, ROOT_ID, cc0_rights, previous, source_url,
)


def indexed(rows, key):
    if not isinstance(rows, list):
        raise ValueError("Invalid Paris Musées row list")
    result = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid Paris Musées object")
        ident = str(row.get(key, ""))
        if not ident or ident in result:
            raise ValueError("Duplicate or missing Paris Musées identity")
        result[ident] = row
    return result


def verify_stage(stage: Path):
    works = json.loads((stage / "catalog.json").read_text(encoding="utf-8"))
    audit = json.loads((stage / "audit.json").read_text(encoding="utf-8"))
    by_id = indexed(works, "image_id")
    proofs = indexed(audit.get("records", []), "drupal_node_id")
    if not by_id or set(by_id) != set(proofs):
        raise ValueError("Staged artworks and source proofs disagree")
    pictures = {}
    for nid, art in by_id.items():
        proof = proofs[nid]
        if not (nid.isascii() and nid.isdigit() and 0 < int(nid) < 1_000_000_000):
            raise ValueError("Invalid source object ID")
        expected_id = ROOT_ID + int(nid)
        asset = f"assets/museums/thumbs/parismusees_{expected_id}.webp"
        if (art.get("id") != expected_id or art.get("image_id") != nid or
            art.get("bootstrap_asset") != asset or
            art.get("source_identity") != f"parismusees:{nid}:{art.get('museum_native_id')}" or
            art.get("rights_license") != "CC0" or
            art.get("image_license_url") != LICENCE or
            art.get("source_provenance_verified") is not True or
            art.get("commercially_approved") is not True or
            art.get("worldwide_distribution_reviewed") is not True or
            proof.get("status") != "SOURCE_IMAGE_CC0_VERIFIED" or
            proof.get("verified_media_field_image_libre") is not True or
            not cc0_rights(proof.get("verified_media_field_image_droits")) or
            proof.get("image_specific_copyright") != LICENCE or
            not source_url(proof.get("original_image_url")) or
            proof.get("inventory") != art.get("museum_native_id") or
            proof.get("museum") != art.get("museum_name") or
            proof.get("title") != art.get("title")):
            raise ValueError("Source identity or image-level CC0 rights mismatch")
        blob = stage / "thumbs" / f"parismusees_{expected_id}.webp"
        if not blob.is_file():
            raise ValueError("Staged bitmap missing")
        data = blob.read_bytes()
        if not (250 <= len(data) <= 32000 and data[:4] == b"RIFF" and
                data[8:12] == b"WEBP" and
                len(data) == proof.get("webp_bytes") and
                hashlib.sha256(data).hexdigest() == proof.get("webp_sha256")):
            raise ValueError("Staged source WebP SHA256 mismatch")
        with Image.open(blob) as img:
            img.load()
            if img.format != "WEBP" or img.size != (
                art.get("thumbnail", {}).get("width"),
                art.get("thumbnail", {}).get("height")):
                raise ValueError("Source WebP pixels/metadata mismatch")
        pictures[nid] = blob
    return by_id, proofs, pictures



def source_batch(staged_audit: dict, merged_count: int):
    """Use metadata from the actual checked runner, never earlier saved waves."""
    wave = staged_audit.get("wave2_search_wave")
    if wave is None:
        return None  # The old source importer and offline fixtures have no wave ID.
    terms = staged_audit.get("wave2_search_terms")
    candidates = staged_audit.get("wave2_candidate_ids")
    eligible = staged_audit.get("wave2_rights_painting_candidates")
    produced = staged_audit.get("wave2_net_new")
    holds = staged_audit.get("wave2_hold_categories")
    generated = staged_audit.get("generated_utc")
    if (type(wave) is not int or not 1 <= wave <= 10 or
        not isinstance(terms, list) or not 1 <= len(terms) <= 150 or
        any(not isinstance(t, str) or not 3 <= len(t) <= 32 for t in terms) or
        len({t.casefold() for t in terms}) != len(terms) or
        type(candidates) is not int or not 0 <= candidates <= 5000 or
        type(eligible) is not int or not 0 <= eligible <= candidates or
        type(produced) is not int or not merged_count <= produced <= eligible or
        not isinstance(holds, dict) or
        any(not isinstance(k, str) or type(v) is not int or v < 0
            for k, v in holds.items()) or
        not isinstance(generated, str) or "T" not in generated):
        raise ValueError("Malformed Paris Musées search wave evidence")
    return {
        "search_wave": wave, "generated_utc": generated,
        "search_terms": terms, "candidate_ids": candidates,
        "rights_painting_candidates": eligible,
        "pipeline_verified_new": produced,
        "net_new_merged": merged_count,
        "hold_categories": holds,
    }


def reconcile(root: Path, stage: Path) -> int:
    root, stage = Path(root), Path(stage)
    if not previous(root):
        raise ValueError("Current branch has no verified Paris Musées catalog")
    incoming, in_proofs, pictures = verify_stage(stage)
    current = json.loads((root / PACK).read_text(encoding="utf-8"))
    audit = json.loads((root / AUDIT).read_text(encoding="utf-8"))
    existing = indexed(current, "image_id")
    old_proofs = indexed(audit.get("records", []), "drupal_node_id")
    if set(existing) != set(old_proofs):
        raise ValueError("Current branch image proof mismatch")
    inventories = {(x["museum_name"].casefold(), x["museum_native_id"].casefold())
                   for x in existing.values()}
    titles = {(x["museum_name"].casefold(), x["title"].casefold(),
               x["artist_title"].casefold()) for x in existing.values()}
    additions = {}
    for nid, art in sorted(incoming.items(), key=lambda item: int(item[0])):
        if nid in existing:
            before = existing[nid]
            if (before.get("source_identity") != art.get("source_identity") or
                old_proofs[nid].get("webp_sha256") != in_proofs[nid].get("webp_sha256")):
                raise ValueError("Conflicting already published Paris Musées record")
            continue
        inventory = (art["museum_name"].casefold(), art["museum_native_id"].casefold())
        title = (art["museum_name"].casefold(), art["title"].casefold(),
                 art["artist_title"].casefold())
        if inventory in inventories or title in titles:
            raise ValueError("Conflicting new museum inventory or painting identity")
        inventories.add(inventory)
        titles.add(title)
        additions[nid] = art
    if not additions:
        print("PARISMUSEES_RECONCILE_NOOP", len(existing), flush=True)
        return 0
    merged = sorted([*existing.values(), *additions.values()], key=lambda x: x["id"])
    if len(merged) > 250:
        raise ValueError("Cumulative Paris Musées cap exceeded")
    counters = (root / COUNTS).read_text(encoding="utf-8")
    for key in ("fastTrackParisMuseesNetNewCount", "fastTrackParisMuseesPinnedCount"):
        counters, hits = re.subn(rf"const int {key} = \d+;",
                                 f"const int {key} = {len(merged)};", counters)
        if hits != 1:
            raise ValueError("Missing or ambiguous Flutter source count")
    staged_audit = json.loads((stage / "audit.json").read_text(encoding="utf-8"))
    batch = source_batch(staged_audit, len(additions))
    for nid, row in additions.items():
        dest = root / row["bootstrap_asset"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists() and dest.read_bytes() != pictures[nid].read_bytes():
            raise ValueError("Existing image asset would be overwritten")
        shutil.copyfile(pictures[nid], dest)
    audit["records"] = [old_proofs.get(x["image_id"], in_proofs.get(x["image_id"]))
                        for x in merged]
    audit["verified_official_cc0_images"] = len(merged)
    audit["verified_distinct_museums"] = len({x["museum_name"] for x in merged})
    audit["reconciled_source_qualified_net_new"] = len(additions)
    # Retain versioned discovery stats, separately from immutable image proofs.
    if batch is not None:
        history = audit.get("source_batch_events", [])
        if not isinstance(history, list):
            raise ValueError("Invalid source-batch audit history")
        audit["source_batch_events"] = [*history, batch]
        audit["generated_utc"] = batch["generated_utc"]
        audit["wave2_search_wave"] = batch["search_wave"]
        audit["wave2_search_terms"] = batch["search_terms"]
        audit["wave2_candidate_ids"] = batch["candidate_ids"]
        audit["wave2_rights_painting_candidates"] = batch["rights_painting_candidates"]
        audit["wave2_net_new"] = batch["net_new_merged"]
        audit["wave2_hold_categories"] = batch["hold_categories"]
    (root / PACK).write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / AUDIT).write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / COUNTS).write_text(counters, encoding="utf-8")
    print("PARISMUSEES_RECONCILED_VERIFIED", len(additions), "total", len(merged), flush=True)
    return len(additions)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--stage", type=Path, required=True)
    arguments = parser.parse_args()
    reconcile(arguments.root, arguments.stage)
