"""Fast Track 4.3 — incremental offline NGA provenance/editorial QA.

Validate exact official source identities, all 150 acquired bitmap hashes,
seven media-availability HOLDs and 143 source-factual six-locale records.
No network call, external AI API or automatic production promotion.
"""
import argparse
import hashlib
import json
from pathlib import Path

CATALOG = "assets/museums/catalog_fasttrack_modern_nga_20261202.json"
EVIDENCE = "docs/evidence/ARTDRIFT_FT43_NGA_MODERN_20261202.json"
EDITORIAL = "assets/gallery/editorial_nga_modern_6lang.json"
LANGUAGES = {"it", "en", "fr", "es", "de", "pt"}
PIN = "c9bedb4c3d639ac12bd0aeeb8a510e9295ee69fd"
HOLD_NATIVE_IDS = frozenset({'46631', '46615', '46616', '76206', '52350', '195681', '57652'})

def verify(root):
    read = lambda rel: json.loads((root / rel).read_text(encoding="utf-8"))
    catalog, evidence, pack = read(CATALOG), read(EVIDENCE), read(EDITORIAL)
    assert evidence["official_dataset_commit"] == PIN
    assert len(catalog) == len(evidence["image_evidence"]) == 150
    proof = {r["source_identity"]: r for r in evidence["image_evidence"]}
    assert len(proof) == 150
    titles, native_ids, hashes = set(), set(), set()
    authorized = {}
    holds = set()
    for art in catalog:
        native = art["museum_native_id"]
        key = art["source_identity"]
        assert key == "ngamodern:" + native and key not in native_ids
        native_ids.add(key)
        p = proof[key]
        assert p["nga_native_id"] == native and p["image_uuid"] == art["image_id"]
        assert p["openaccess_flag"] == "1" and p["viewtype"].lower() == "primary"
        assert p["thumbnail_sha256"] not in hashes
        hashes.add(p["thumbnail_sha256"])
        assert all(person["death"] <= 1955 for person in p["artist_lifespans"])
        assert art["rights_license"] == "CC0"
        assert art["rights_evidence_url"] == evidence["rights_policy_url"]
        if native in HOLD_NATIVE_IDS:
            assert art["bootstrap_asset"] == ""
            assert not (root / ("assets/museums/thumbs/ngamodern_" + str(18_000_000_000 + int(native)) + ".webp")).exists()
            assert not art["commercially_approved"]
            assert not art["worldwide_distribution_reviewed"]
            assert art["rights_hold_reason"].startswith("NGA_OFFICIAL")
            holds.add(key)
            continue
        assert art["bootstrap_asset"].startswith("assets/museums/thumbs/ngamodern_")
        blob = (root / art["bootstrap_asset"]).read_bytes()
        assert 200 < len(blob) <= 32000
        assert blob[:4] == b"RIFF" and blob[8:12] == b"WEBP"
        assert hashlib.sha256(blob).hexdigest() == p["thumbnail_sha256"]
        assert art["commercially_approved"] and art["worldwide_distribution_reviewed"]
        facts = {"title": art["title"], "artist": art["artist_title"],
                 "date": art["date_display"], "medium": art["medium_display"],
                 "museum": art["museum_name"]}
        assert all(isinstance(v, str) and v.strip() and
                   "<" not in v and ">" not in v for v in facts.values())
        authorized[key] = (facts, p["object_metadata_sha256"])
    assert holds == {"ngamodern:" + native for native in HOLD_NATIVE_IDS}
    assert len(authorized) == 143
    assert pack["schemaVersion"] == 1 and pack["reviewMode"] == "CURATED_AI"
    assert len(pack["records"]) == 143
    seen = set()
    for record in pack["records"]:
        key = record["sourceKey"]
        assert key not in seen and key in authorized
        seen.add(key)
        facts, fingerprint = authorized[key]
        assert record["sourceFacts"] == facts
        assert record["sourceFingerprint"] == fingerprint
        assert record["status"] == "APPROVED"
        assert record["reviewMethod"] == "AI_SOURCE_BOUND"
        assert record["sourceFactChecked"] is True
        assert record["translationReviewed"] is True
        assert record["editorialReviewApproved"] is True
        assert record["reviewEvidence"] == "docs/ARTDRIFT_FASTTRACK43_NGA_EDITORIAL_20261202.md"
        localized = record["locales"]
        assert set(localized) == LANGUAGES
        for language, pair in localized.items():
            assert set(pair) == {"short", "detail"}
            short, detail = pair["short"], pair["detail"]
            assert all(15 < len(v) <= 700 for v in (short, detail))
            assert all(s not in short + detail for s in ("<", ">", "http://", "https://"))
            assert facts["title"] in short and facts["artist"] in short
            assert facts["date"] in detail and facts["medium"] in detail
    assert seen == set(authorized)
    return len(catalog), len(seen), len(LANGUAGES)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    acquired, approved, langs = verify(args.root)
    print("NGA_FASTTRACK43_QA_PASS", acquired, "acquired;", approved,
          "visible;", approved * langs, "localized;", acquired - approved, "HOLD")

if __name__ == "__main__":
    main()
