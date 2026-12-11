#!/usr/bin/env python3
"""Many-museum painting source discovery: source-only, no publication.

Categories and Commons licenses are discovery clues, NOT verified museum
ownership, object copyright or image authenticity. Every candidate stays HOLD.
50 independent museum configurations, up to 100 file candidates per lane. No scraping,
access-control bypass, paid API, copied prose, downloads or app catalog writes.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

COMMONS = "https://commons.wikimedia.org/w/api.php"
UA = "ArtDrift-Museum-Diversity/1.0 (+https://github.com/riccardopinato/ArtDrift-Infinite-Art-Gallery)"
MAX_BYTES = 6_000_000

# Titles are *query candidates*, not certified claims that a category exists.
# Institutions are geographically diverse, not aliases of one collection.
MUSEUM_CATEGORIES = {
    "belvedere_vienna": ("Österreichische Galerie Belvedere, Vienna",
                         ("Category:Paintings in the Belvedere (Vienna)",
                          "Category:Paintings in the Österreichische Galerie Belvedere")),
    "prado_madrid": ("Museo del Prado, Madrid",
                     ("Category:Paintings in the Museo del Prado",)),
    "louvre_paris": ("Musée du Louvre, Paris",
                     ("Category:Paintings in the Louvre",)),
    "orsay_paris": ("Musée d'Orsay, Paris",
                    ("Category:Paintings in the Musée d'Orsay",)),
    "uffizi_florence": ("Uffizi Gallery, Florence",
                        ("Category:Paintings in the Uffizi Gallery",)),
    "national_gallery_london": ("National Gallery, London",
                                ("Category:Paintings in the National Gallery, London",)),
    "mfa_boston": ("Museum of Fine Arts, Boston",
                   ("Category:Paintings in the Museum of Fine Arts, Boston",)),
    "philadelphia_art": ("Philadelphia Museum of Art",
                         ("Category:Paintings in the Philadelphia Museum of Art",)),
    "detroit_art": ("Detroit Institute of Arts",
                    ("Category:Paintings in the Detroit Institute of Arts",)),
    "national_gallery_ireland": ("National Gallery of Ireland, Dublin",
                                 ("Category:Paintings in the National Gallery of Ireland",)),
    "ateneum_helsinki": ("Ateneum, Helsinki",
                         ("Category:Paintings in the Ateneum",)),
    "nordic_national_oslo": ("National Museum of Norway, Oslo",
                             ("Category:Paintings in the National Gallery of Norway",)),
    "kunsthistorisches_vienna": ("Kunsthistorisches Museum, Vienna",
                                 ("Category:Paintings in the Kunsthistorisches Museum",)),
    "birmingham_museum": ("Birmingham Museum and Art Gallery",
                          ("Category:Paintings in Birmingham Museum and Art Gallery",)),
    "kunst_museum_basel": ("Kunstmuseum Basel",
                           ("Category:Paintings in the Kunstmuseum Basel",)),
    "thyssen_madrid": ("Museo Thyssen-Bornemisza, Madrid",
                       ("Category:Paintings in the Thyssen-Bornemisza Museum",)),
    "musee_orangerie": ("Musée de l'Orangerie, Paris",
                        ("Category:Paintings in the Musée de l'Orangerie",)),
    "dulwich_london": ("Dulwich Picture Gallery, London",
                       ("Category:Paintings in Dulwich Picture Gallery",)),
    "yalemuseum_newhaven": ("Yale University Art Gallery, New Haven",
                            ("Category:Paintings in the Yale University Art Gallery",)),
    "artgallery_ontario": ("Art Gallery of Ontario, Toronto",
                           ("Category:Paintings in the Art Gallery of Ontario",)),
}


# The second wave reaches 50 independent institutions on five continents.
# These are discovery category hypotheses; an empty/incorrect category is HOLD,
# never a fabricated museum artwork or a bypass of object/media copyright.
MUSEUM_CATEGORIES.update({
    "brooklyn_newyork": ("Brooklyn Museum, New York",
                        ("Category:Paintings in the Brooklyn Museum",)),
    "frick_newyork": ("The Frick Collection, New York",
                     ("Category:Paintings in the Frick Collection",)),
    "norton_simon": ("Norton Simon Museum, Pasadena",
                     ("Category:Paintings in the Norton Simon Museum",)),
    "lacma_losangeles": ("Los Angeles County Museum of Art",
                         ("Category:Paintings in the Los Angeles County Museum of Art",)),
    "national_gallery_canada": ("National Gallery of Canada, Ottawa",
                                ("Category:Paintings in the National Gallery of Canada",)),
    "national_gallery_australia": ("National Gallery of Australia, Canberra",
                                   ("Category:Paintings in the National Gallery of Australia",)),
    "national_gallery_victoria": ("National Gallery of Victoria, Melbourne",
                                  ("Category:Paintings in the National Gallery of Victoria",)),
    "gallery_south_australia": ("Art Gallery of South Australia, Adelaide",
                                ("Category:Paintings in the Art Gallery of South Australia",)),
    "auckland_gallery": ("Auckland Art Gallery, Auckland",
                         ("Category:Paintings in the Auckland Art Gallery",)),
    "tokyo_national_museum": ("Tokyo National Museum",
                              ("Category:Paintings in the Tokyo National Museum",)),
    "national_western_art_tokyo": ("National Museum of Western Art, Tokyo",
                                   ("Category:Paintings in the National Museum of Western Art",)),
    "national_gallery_singapore": ("National Gallery Singapore",
                                   ("Category:Paintings in the National Gallery Singapore",)),
    "masp_saopaulo": ("São Paulo Museum of Art, São Paulo",
                      ("Category:Paintings in the São Paulo Museum of Art",)),
    "bellas_artes_buenosaires": ("Museo Nacional de Bellas Artes, Buenos Aires",
                                 ("Category:Paintings in the Museo Nacional de Bellas Artes (Buenos Aires)",)),
    "modern_art_newdelhi": ("National Gallery of Modern Art, New Delhi",
                            ("Category:Paintings in the National Gallery of Modern Art, New Delhi",)),
    "iziko_cape_town": ("Iziko South African National Gallery, Cape Town",
                        ("Category:Paintings in the South African National Gallery",)),
    "pinacoteca_brera": ("Pinacoteca di Brera, Milan",
                         ("Category:Paintings in the Pinacoteca di Brera",)),
    "galleria_borghese": ("Galleria Borghese, Rome",
                          ("Category:Paintings in the Galleria Borghese",)),
    "capodimonte_naples": ("Museo di Capodimonte, Naples",
                          ("Category:Paintings in the Museo di Capodimonte",)),
    "vatican_museums": ("Vatican Museums, Vatican City",
                        ("Category:Paintings in the Vatican Museums",)),
    "van_gogh_amsterdam": ("Van Gogh Museum, Amsterdam",
                           ("Category:Paintings in the Van Gogh Museum",)),
    "mauritshuis_hague": ("Mauritshuis, The Hague",
                          ("Category:Paintings in the Mauritshuis",)),
    "boijmans_rotterdam": ("Museum Boijmans Van Beuningen, Rotterdam",
                           ("Category:Paintings in the Museum Boijmans Van Beuningen",)),
    "gemaldegalerie_berlin": ("Gemäldegalerie, Berlin",
                              ("Category:Paintings in the Gemäldegalerie Berlin",)),
    "dresden_old_masters": ("Gemäldegalerie Alte Meister, Dresden",
                            ("Category:Paintings in the Gemäldegalerie Alte Meister",)),
    "kunsthalle_hamburg": ("Hamburger Kunsthalle, Hamburg",
                           ("Category:Paintings in the Hamburger Kunsthalle",)),
    "staedel_frankfurt": ("Städel Museum, Frankfurt",
                          ("Category:Paintings in the Städel Museum",)),
    "kunsthaus_zurich": ("Kunsthaus Zürich",
                         ("Category:Paintings in the Kunsthaus Zürich",)),
    "fine_arts_brussels": ("Royal Museums of Fine Arts of Belgium, Brussels",
                           ("Category:Paintings in the Royal Museums of Fine Arts of Belgium",)),
    "courtauld_london": ("The Courtauld Gallery, London",
                         ("Category:Paintings in the Courtauld Gallery",)),
})

def safe_https(url: str, hosts: set[str]) -> bool:
    try:
        p = urlsplit(url)
        return (p.scheme == "https" and p.hostname in hosts and
                p.username is None and p.password is None and
                p.port in (None, 443) and not p.fragment)
    except (ValueError, TypeError):
        return False

def plain(value: object, max_len: int = 450) -> str:
    return re.sub(r"<[^>]*>", "", str(value or "")).strip()[:max_len]

def info_value(ext: dict, key: str) -> str:
    x = ext.get(key)
    return plain(x.get("value", "") if isinstance(x, dict) else "", 500)

def public_file(page: dict):
    """Treat Commons CC0/PD as a *file* claim only; artist rights still HOLD."""
    if not isinstance(page, dict) or not isinstance(page.get("pageid"), int):
        return None
    if not str(page.get("title", "")).startswith("File:"):
        return None
    info = (page.get("imageinfo") or [{}])[0]
    if not isinstance(info, dict):
        return None
    metadata = info.get("extmetadata")
    if not isinstance(metadata, dict):
        return None
    license_name = info_value(metadata, "LicenseShortName").lower()
    copyrighted = info_value(metadata, "Copyrighted").lower()
    if license_name not in {"cc0", "cc0 1.0", "public domain"}:
        return None
    if copyrighted not in {"false", "0", ""}:
        return None
    raw_url = info.get("url", "")
    if not isinstance(raw_url, str) or not safe_https(
            raw_url, {"upload.wikimedia.org"}):
        return None
    if not urlsplit(raw_url).path.startswith("/wikipedia/commons/"):
        return None
    # Prefer page-provided canonical description URL over constructed paths.
    page_url = info.get("descriptionurl", "")
    if not isinstance(page_url, str) or not safe_https(
            page_url, {"commons.wikimedia.org"}):
        return None
    if "/wiki/File:" not in page_url:
        return None
    return {
        "source_id": "commons:" + str(page["pageid"]),
        "file_title": page["title"],
        "commons_page": page_url,
        "image_url_candidate": raw_url,
        "commons_file_license": info_value(metadata, "LicenseShortName"),
        "image_author_claim": info_value(metadata, "Artist"),
        "status": "HOLD_MUSEUM_OBJECT_ID_ARTIST_RIGHTS_AND_IMAGE_VALIDATION",
        "image_pixels_verified": False,
        "museum_object_crosschecked": False,
        "artwork_copyright_checked": False,
        "commercial_release_approved": False,
    }

def request_json(url: str) -> tuple[dict, str]:
    if not safe_https(url, {"commons.wikimedia.org"}):
        raise ValueError("Unapproved source host")
    req = Request(url, headers={"User-Agent": UA,
                                "Accept": "application/json"})
    with urlopen(req, timeout=24) as res:
        if res.status != 200:
            raise OSError("HTTP " + str(res.status))
        if not safe_https(res.geturl(), {"commons.wikimedia.org"}):
            raise ValueError("Unapproved source redirect")
        raw = res.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Oversized API response")
    doc = json.loads(raw)
    if not isinstance(doc, dict):
        raise ValueError("Unexpected Commons response shape")
    return doc, hashlib.sha256(raw).hexdigest()

def collect(museum: str, *, target: int = 100, max_pages: int = 3,
            request=request_json) -> dict:
    if museum not in MUSEUM_CATEGORIES:
        raise ValueError("Unknown museum configuration")
    if target < 1 or target > 100 or not 1 <= max_pages <= 4:
        raise ValueError("Unbounded batch")
    label, categories = MUSEUM_CATEGORIES[museum]
    candidates, evidence, seen = [], [], set()
    for category in categories:
        token = None
        for page_index in range(max_pages):
            args = {
                "action": "query", "format": "json", "generator": "categorymembers",
                "gcmtitle": category, "gcmtype": "file",
                "gcmlimit": min(100, target), "prop": "imageinfo",
                "iiprop": "url|extmetadata", "iiextmetadatafilter":
                "LicenseShortName|Copyrighted|Artist",
            }
            if token:
                args["gcmcontinue"] = token
            try:
                doc, digest = request(COMMONS + "?" + urlencode(args))
                pages = (doc.get("query") or {}).get("pages") or {}
                if not isinstance(pages, dict):
                    raise ValueError("Malformed Commons pages")
                n = 0
                for item in pages.values():
                    obj = public_file(item)
                    if obj is None or obj["source_id"] in seen:
                        continue
                    seen.add(obj["source_id"])
                    obj["museum_claim"] = label
                    obj["museum_category_evidence"] = category
                    candidates.append(obj)
                    n += 1
                evidence.append({"category": category, "page": page_index,
                    "source_response_sha256": digest, "api_items": len(pages),
                    "file_open_license_candidates": n, "result": "SOURCE_RESPONSE"})
                nxt = (doc.get("continue") or {}).get("gcmcontinue")
                if not isinstance(nxt, str) or len(nxt) > 400:
                    break
                token = nxt
                if len(candidates) >= target:
                    break
            except Exception as exc:
                evidence.append({"category": category, "page": page_index,
                    "result": "HOLD_SOURCE_ACCESS",
                    "error_type": type(exc).__name__})
                break
        if len(candidates) >= target:
            break
    candidates = candidates[:target]
    assert len({x["source_id"] for x in candidates}) == len(candidates)
    assert all(x["status"].startswith("HOLD_") for x in candidates)
    return {
        "schema": "artdrift.multi_museum.discovery.v1",
        "provider": "wikimedia_commons",
        "museum_key": museum, "museum_name_claim": label,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "candidate_count": len(candidates),
        "app_visible_artworks_added": 0, "licensed_images_downloaded": 0,
        "source_evidence": evidence, "candidates": candidates,
        "notice": "Category membership is not proof of museum inventory. "
                  "Individual museum source ID, art rights, image rights, "
                  "real bitmap and cross-provider metadata remain on HOLD.",
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--museum", required=True, choices=sorted(MUSEUM_CATEGORIES))
    parser.add_argument("--target", type=int, default=100)
    parser.add_argument("--out", type=Path, required=True)
    opt = parser.parse_args()
    result = collect(opt.museum, target=opt.target)
    opt.out.mkdir(parents=True, exist_ok=True)
    output = opt.out / (opt.museum + "_hold_candidates.json")
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print("MULTIMUSEUM_DISCOVERY", opt.museum,
          "source_candidates", result["candidate_count"],
          "app_integrated", 0, flush=True)

if __name__ == "__main__":
    main()
