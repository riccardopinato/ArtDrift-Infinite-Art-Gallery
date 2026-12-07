#!/usr/bin/env python3
"""AIC official 29-artwork metadata and open-access source evidence ledger.

Checks authoritative per-artwork id, image_id and public-domain flag.
Does not interpret CC0 metadata as an automatic approval of model weights,
embedding derivatives, terms of service or redistribution requirements.
"""
import argparse
import json
import time
from pathlib import Path

from scripts.tai036_aic_highres_verify import API, fetch, validate_manifest


def verify_aic_rights_metadata(root, shortlist, delay=1.05):
    catalog = json.loads((root / "assets/gallery/catalog.json").read_text(
        encoding="utf-8"))
    pairs, items = validate_manifest(shortlist, catalog)
    result = {}
    for i, (ident, art) in enumerate(items.items()):
        if i:
            time.sleep(delay)
        url = API + str(ident) + (
            "?fields=id,title,image_id,is_public_domain,artwork_type_title")
        response = json.loads(fetch(url, maximum=100000))
        remote = response.get("data") or {}
        if (remote.get("id") != ident or remote.get("image_id") != art["image_id"]
                or remote.get("title") != art["title"]
                or remote.get("is_public_domain") is not True
                or str(remote.get("artwork_type_title", "")).lower() != "painting"):
            raise ValueError(f"Official AIC metadata mismatch/HOLD: {ident}")
        key = f"aic:{ident}"
        result[key] = {
            "official_record_url": url,
            "official_iiif_url": ("https://www.artic.edu/iiif/2/" +
                art["image_id"] + "/full/843,/0/default.jpg"),
            "image_id": art["image_id"],
            "title": art["title"],
            "official_is_public_domain": True,
            "official_api_record_confirmed": True,
            "official_images_downloaded": False,
            "model_distribution_cleared": False,
            "derived_image_rights_cleared": False,
        }
        print("AIC_OFFICIAL_METADATA_PASS", ident, flush=True)
    return {
        "schema_version": 1,
        "type": "TAI036_AIC_SOURCE_RIGHTS_PRELIMINARY",
        "official_records_verified": len(result),
        "directed_pairs_in_shortlist": len(pairs),
        "artwork_public_domain_flag_verified": len(result) == 29,
        "source_image_rights_evidence": "AIC record level public-domain flag",
        "aic_image_terms_link": "https://www.artic.edu/image-licensing",
        "aic_terms_link": "https://www.artic.edu/terms",
        "aic_api_documentation": "https://api.artic.edu/docs/",
        "commercial_derived_index_legal_clearance": False,
        "model_rights_clearance": False,
        "highres_images_verified": False,
        "production_authorized": False,
        "records": result,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--shortlist", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    shortlist = json.loads(args.shortlist.read_text(encoding="utf-8"))
    report = verify_aic_rights_metadata(args.root.resolve(strict=True),
                                        shortlist)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    print("TAI036_AIC_29_RECORDS_VERIFIED",
          report["official_records_verified"])


if __name__ == "__main__":
    main()
