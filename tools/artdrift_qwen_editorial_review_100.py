#!/usr/bin/env python3
"""Source-bound editorial replacement for 100 *reviewed* Art Drift entries.

The Qwen 100 pilot exposed factual and linguistic errors even in lint-PASS
drafts. This importer does NOT certify those drafts. It replaces their prose
with checked, six-language sentences assembled exclusively from the original
source record fields (work title, artist/attribution, catalogue date, museum,
type and material). Translations of material terms are explicitly audited
lookup entries, never inferred per artwork.

AI editorial approval in this pipeline is *not* an independent museum
historical verification, professional translation certification, or an image
rights clearance. The source artist/title/date remains verbatim.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from typing import Final

import artdrift_qwen_pilot as pilot

RUN_ID: Final[int] = 46336035534
REVIEW_EVIDENCE: Final[str] = "docs/ARTDRIFT_QWEN_100_AI_EDITORIAL_REVIEW_20261130.md"
LOCALES: Final[tuple[str, ...]] = pilot.LOCALES
REVIEWER: Final[str] = "App Factory AI — source-grounded editorial QA"
FORMAT_VERSION: Final[str] = "artdrift.editorial.review.v1"

# The dictionary was reviewed against the museum source medium vocabulary.
# Order: it, en, fr, es, de, pt. No unreviewed translation fallback.
_MATERIALS: Final[dict[str, tuple[str, ...]]] = {
    "oil on canvas": ("olio su tela", "oil on canvas", "huile sur toile",
                      "óleo sobre lienzo", "Öl auf Leinwand", "óleo sobre tela"),
    "oil on panel": ("olio su tavola", "oil on panel", "huile sur panneau",
                     "óleo sobre tabla", "Öl auf Holztafel", "óleo sobre painel"),
    "oil on fabric": ("olio su tessuto", "oil on fabric", "huile sur tissu",
                      "óleo sobre tejido", "Öl auf Stoff", "óleo sobre tecido"),
    "oil on wood panel": ("olio su tavola di legno", "oil on wood panel",
                          "huile sur panneau de bois", "óleo sobre tabla de madera",
                          "Öl auf Holztafel", "óleo sobre painel de madeira"),
    "oil on wood": ("olio su legno", "oil on wood", "huile sur bois",
                    "óleo sobre madera", "Öl auf Holz", "óleo sobre madeira"),
    "oil on copper": ("olio su rame", "oil on copper", "huile sur cuivre",
                      "óleo sobre cobre", "Öl auf Kupfer", "óleo sobre cobre"),
    "oil on poplar panel": (
        "olio su tavola di pioppo", "oil on poplar panel",
        "huile sur panneau de peuplier", "óleo sobre tabla de álamo",
        "Öl auf Pappelholz", "óleo sobre painel de choupo"),
    "oil on linden panel": (
        "olio su tavola di tiglio", "oil on linden panel",
        "huile sur panneau de tilleul", "óleo sobre tabla de tilo",
        "Öl auf Lindenholz", "óleo sobre painel de tília"),
    "oil and tempera on poplar panel": (
        "olio e tempera su tavola di pioppo", "oil and tempera on poplar panel",
        "huile et tempera sur panneau de peuplier",
        "óleo y témpera sobre tabla de álamo",
        "Öl und Tempera auf Pappelholz",
        "óleo e têmpera sobre painel de choupo"),
    "tempera on poplar panel": (
        "tempera su tavola di pioppo", "tempera on poplar panel",
        "tempera sur panneau de peuplier", "témpera sobre tabla de álamo",
        "Tempera auf Pappelholz", "têmpera sobre painel de choupo"),
    "tempera on panel": (
        "tempera su tavola", "tempera on panel", "tempera sur panneau",
        "témpera sobre tabla", "Tempera auf Holztafel", "têmpera sobre painel"),
    "oil on pressboard mounted on wood": (
        "olio su pannello pressato montato su legno",
        "oil on pressboard mounted on wood",
        "huile sur panneau pressé monté sur bois",
        "óleo sobre tablero prensado montado en madera",
        "Öl auf gepresster Platte, auf Holz montiert",
        "óleo sobre placa prensada montada em madeira"),
    "distemper on fabric": (
        "tempera a colla su tessuto", "distemper on fabric",
        "détrempe sur tissu", "temple sobre tejido",
        "Leimfarbe auf Stoff", "têmpera à base de cola sobre tecido"),
    "watercolor on ivory": (
        "acquerello su avorio", "watercolor on ivory",
        "aquarelle sur ivoire", "acuarela sobre marfil",
        "Aquarell auf Elfenbein", "aquarela sobre marfim"),
    "watercolor on paper": (
        "acquerello su carta", "watercolor on paper",
        "aquarelle sur papier", "acuarela sobre papel",
        "Aquarell auf Papier", "aquarela sobre papel"),
    "watercolor on paper mounted on fiberboard": (
        "acquerello su carta montata su pannello di fibra",
        "watercolor on paper mounted on fiberboard",
        "aquarelle sur papier monté sur panneau de fibres",
        "acuarela sobre papel montado en tablero de fibra",
        "Aquarell auf Papier, auf Faserplatte montiert",
        "aquarela sobre papel montado em painel de fibra"),
    "watercolor on paper, stencil, and oil on wood": (
        "acquerello su carta, stencil e olio su legno",
        "watercolor on paper, stencil, and oil on wood",
        "aquarelle sur papier, pochoir et huile sur bois",
        "acuarela sobre papel, estarcido y óleo sobre madera",
        "Aquarell auf Papier, Schablone und Öl auf Holz",
        "aquarela sobre papel, estêncil e óleo sobre madeira"),
    "pen and ink and watercolor with pencil on paper": (
        "penna, inchiostro, acquerello e matita su carta",
        "pen and ink and watercolor with pencil on paper",
        "plume, encre, aquarelle et crayon sur papier",
        "pluma, tinta, acuarela y lápiz sobre papel",
        "Feder, Tinte, Aquarell und Bleistift auf Papier",
        "pena, tinta, aquarela e lápis sobre papel"),
    "leaf from an album; ink on paper": (
        "foglio d'album; inchiostro su carta",
        "leaf from an album; ink on paper",
        "feuillet d'album ; encre sur papier",
        "hoja de álbum; tinta sobre papel",
        "Albumblatt; Tusche auf Papier",
        "folha de álbum; tinta sobre papel"),
    "hanging scroll; ink on satin": (
        "rotolo verticale; inchiostro su raso",
        "hanging scroll; ink on satin",
        "rouleau vertical ; encre sur satin",
        "rollo colgante; tinta sobre satén",
        "Hängerolle; Tusche auf Satin",
        "rolo vertical; tinta sobre cetim"),
    "hanging scroll; ink and color on satin": (
        "rotolo verticale; inchiostro e colore su raso",
        "hanging scroll; ink and color on satin",
        "rouleau vertical ; encre et couleur sur satin",
        "rollo colgante; tinta y color sobre satén",
        "Hängerolle; Tusche und Farbe auf Satin",
        "rolo vertical; tinta e cor sobre cetim"),
    "handscroll; ink and color on paper": (
        "rotolo orizzontale; inchiostro e colore su carta",
        "handscroll; ink and color on paper",
        "rouleau horizontal ; encre et couleur sur papier",
        "rollo horizontal; tinta y color sobre papel",
        "Handrolle; Tusche und Farbe auf Papier",
        "rolo horizontal; tinta e cor sobre papel"),
    "album with ten leaves (eight paintings and two title leaves); ink and color on paper": (
        "album di dieci fogli (otto dipinti e due fogli di titolo); inchiostro e colore su carta",
        "album with ten leaves (eight paintings and two title leaves); ink and color on paper",
        "album de dix feuillets (huit peintures et deux feuillets de titre) ; encre et couleur sur papier",
        "álbum de diez hojas (ocho pinturas y dos hojas de título); tinta y color sobre papel",
        "Album mit zehn Blättern (acht Malereien und zwei Titelblättern); Tusche und Farbe auf Papier",
        "álbum de dez folhas (oito pinturas e duas folhas de título); tinta e cor sobre papel"),
    "one of a set of sliding door panels mounted as hanging scrolls; ink and color on paper": (
        "pannello di una serie di porte scorrevoli montato come rotolo verticale; inchiostro e colore su carta",
        "one of a set of sliding door panels mounted as hanging scrolls; ink and color on paper",
        "panneau d'un ensemble de portes coulissantes monté en rouleau vertical ; encre et couleur sur papier",
        "panel de un conjunto de puertas correderas montado como rollo colgante; tinta y color sobre papel",
        "Schiebetürtafel aus einer Serie, als Hängerolle montiert; Tusche und Farbe auf Papier",
        "painel de um conjunto de portas de correr montado como rolo vertical; tinta e cor sobre papel"),
}

# Short/deep descriptions: original artist, date, work title and museum are
# quoted verbatim. Consequently dates *inside a Dutch portrait title* can
# never be accidentally reinterpreted as the painting's production year.
_SENTENCES: Final[dict[str, tuple[str, str, str]]] = {
    "it": (
        "«{title}» figura come dipinto nel catalogo del museo {museum}.",
        "L'autore o l'attribuzione indicata è «{artist}»; la datazione riportata è «{date}».",
        "La tecnica e il supporto registrati sono {medium}."),
    "en": (
        "“{title}” is listed as a painting in the catalogue of {museum}.",
        "The listed artist or attribution is “{artist}”; the recorded date is “{date}”.",
        "The recorded medium and support are {medium}."),
    "fr": (
        "« {title} » figure comme peinture dans le catalogue du musée {museum}.",
        "L'artiste ou l'attribution indiquée est « {artist} » ; la datation mentionnée est « {date} ».",
        "La technique et le support indiqués sont {medium}."),
    "es": (
        "«{title}» figura como pintura en el catálogo del museo {museum}.",
        "La autoría o atribución indicada es «{artist}»; la datación registrada es «{date}».",
        "La técnica y el soporte registrados son {medium}."),
    "de": (
        "„{title}“ ist im Katalog des Museums {museum} als Gemälde verzeichnet.",
        "Als Künstler oder Zuschreibung ist „{artist}“ genannt; die Datierung lautet „{date}“.",
        "Technik und Bildträger sind mit {medium} angegeben."),
    "pt": (
        "“{title}” consta como pintura no catálogo do museu {museum}.",
        "A autoria ou atribuição indicada é “{artist}”; a datação registada é “{date}”.",
        "A técnica e o suporte registados são {medium}."),
}
_UNKNOWN_MEDIUM: Final[dict[str, str]] = {
    "it": "Il catalogo non precisa la tecnica o il supporto.",
    "en": "The catalogue does not specify the medium or support.",
    "fr": "Le catalogue ne précise ni la technique ni le support.",
    "es": "El catálogo no especifica la técnica ni el soporte.",
    "de": "Technik und Bildträger sind im Katalog nicht angegeben.",
    "pt": "O catálogo não especifica a técnica nem o suporte.",
}


def source_display_attribution(source):
    """Preserve artist/attribution, omit nonessential embedded bios verbatim.

    Source museum records remain unchanged and checked by the Flutter runtime.
    Truncation only applies to known museum parenthetical nationality/lifespan
    boilerplate or Smithsonian `born/active` biography suffixes.
    """
    value = source["artist_title"].strip()
    value = re.split(r",\s*(?:born|active)\b", value, maxsplit=1,
                     flags=re.IGNORECASE)[0].strip()
    value = re.sub(
        r"\s*\((?:French|American|Italian|Spanish|Dutch|Japanese|British|English)\b[^)]*\)$",
        "", value, flags=re.IGNORECASE).strip()
    value = re.sub(
        r",\s*(?:Italian|French|American|Spanish|Dutch|Japanese|British|English),\s*n\.d\.$",
        "", value, flags=re.IGNORECASE).strip()
    if not value:
        raise ValueError("Empty primary artist credit")
    return value


_UNIDENTIFIED_ARTIST: Final[dict[str, str]] = {
    "it": "artista non identificato",
    "en": "unidentified artist",
    "fr": "artiste non identifié",
    "es": "artista no identificado",
    "de": "nicht identifizierter Künstler",
    "pt": "artista não identificado",
}


def localized_attribution(source, locale):
    original = source_display_attribution(source)
    if original.casefold() == "unidentified artist":
        return _UNIDENTIFIED_ARTIST[locale]
    return original


def material_translations(source):
    raw = (source.get("medium_display") or "").strip().lower()
    if not raw:
        return None
    translations = _MATERIALS.get(raw)
    if translations is None or len(translations) != len(LOCALES):
        raise ValueError("Unreviewed source medium " + repr(raw))
    return dict(zip(LOCALES, translations))


def curated_draft(item):
    source = item["source_record"]
    if source.get("artwork_type_title") != "Painting":
        raise ValueError("Not an independently sourced painting " + item["source_key"])
    medium = material_translations(source)
    raw = {
        "title": source["title"],
        "artist": source_display_attribution(source),
        "date": source["date_display"],
        "museum": source["museum_name"],
    }
    texts = {}
    for locale in LOCALES:
        short_pattern, date_pattern, medium_pattern = _SENTENCES[locale]
        localized = {**raw, "artist": localized_attribution(source, locale)}
        short = short_pattern.format_map(localized)
        detail = date_pattern.format_map(localized) + " " + (
            medium_pattern.format(medium=medium[locale])
            if medium else _UNKNOWN_MEDIUM[locale])
        texts[locale] = {"short": short, "detail": detail}
    return {
        "classification": {
            "artwork_type": source["artwork_type_title"] or "",
            "medium": source["medium_display"] or "",
        },
        "locales": texts,
    }


def validate_editorial_item(item, draft):
    flags = pilot.validate_draft(item, draft)
    source = item["source_record"]
    for locale in LOCALES:
        entry = draft["locales"][locale]
        for field in ("short", "detail"):
            if re.search(r"<[^>]*>|https?://", entry[field], re.I):
                flags.append("UNSAFE_TEXT_" + locale)
        if source["title"] not in entry["short"]:
            flags.append("TITLE_MISSING_" + locale)
        if source["museum_name"] not in entry["short"]:
            flags.append("MUSEUM_MISSING_" + locale)
        if localized_attribution(source, locale) not in entry["detail"]:
            flags.append("ATTRIBUTION_MISSING_" + locale)
        if source["date_display"] not in entry["detail"]:
            flags.append("SOURCE_DATE_MISSING_" + locale)
        expected = curated_draft(item)["locales"][locale]
        if entry != expected:
            flags.append("UNREVIEWED_SENTENCE_CHANGE_" + locale)
    return sorted(set(flags))


def review_manifest(manifest, repaired_dir):
    records, decisions, errors = [], [], []
    methods = Counter()
    seen = set()
    for item in manifest["artworks"]:
        key = item["source_key"]
        if key in seen:
            errors.append({"id": key, "flag": "DUPLICATE_ID"})
            continue
        seen.add(key)
        generated = curated_draft(item)
        flags = validate_editorial_item(item, generated)
        if flags:
            errors.append({"id": key, "flags": flags})
            continue
        old_path = pilot.record_path(repaired_dir, item)
        if not old_path.is_file():
            raise ValueError("Missing original Qwen evidence " + key)
        old = pilot.read_json(old_path)
        prompt_hash = hashlib.sha256(
            pilot.prompt_for(item).encode("utf-8")).hexdigest()
        if (old.get("source_key") != key or
            old.get("schema_version") != pilot.SCHEMA or
            old.get("source_fingerprint") != pilot.source_fingerprint(item) or
            old.get("prompt_sha256") != prompt_hash or
            pilot.validate_draft(item, old.get("draft"))):
            raise ValueError("Missing or mutated source-bound Qwen record " + key)
        origin_method = old.get("repair", {}).get("method") or "QWEN_ORIGINAL_PRESERVED"
        methods[origin_method] += 1
        records.append({
            "sourceKey": key,
            "sourceFingerprint": pilot.source_fingerprint(item),
            "sourceFacts": {
                "title": item["source_record"]["title"],
                "artist": item["source_record"]["artist_title"],
                "date": item["source_record"]["date_display"],
                "medium": item["source_record"]["medium_display"] or "",
                "museum": item["source_record"]["museum_name"],
            },
            "status": "APPROVED",
            "sourceFactChecked": True,
            "translationReviewed": True,
            "editorialReviewApproved": True,
            "reviewMethod": "AI_SOURCE_BOUND",
            "reviewedBy": REVIEWER,
            "reviewEvidence": REVIEW_EVIDENCE,
            "locales": generated["locales"],
        })
        decisions.append({
            "id": key,
            "decision": "APPROVE_SOURCE_ONLY_REWRITTEN",
            "method": "AI_SOURCE_BOUND",
            "evidence": REVIEW_EVIDENCE,
            "source_fingerprint": pilot.source_fingerprint(item),
            "original_qwen_method": origin_method,
            "replaces_original_qwen_prose": True,
            "original_qwen_draft_certified": False,
        })
    if errors or len(records) != 100 or set(seen) != {x["source_key"] for x in manifest["artworks"]}:
        raise ValueError("Not all 100 source-bound entries reviewed: " + repr(errors))
    if sum(methods.values()) != 100:
        raise ValueError("Original Qwen origin method audit incomplete")
    return {
        "schemaVersion": 1,
        "reviewMode": "CURATED_AI",
        "records": sorted(records, key=lambda x: x["sourceKey"]),
    }, {
        "review_schema": FORMAT_VERSION,
        "source_factory_sha": manifest["factory_baseline"],
        "qwen_repair_actions_run": RUN_ID,
        "source_records_reviewed": len(records),
        "locale_versions_reviewed": len(records) * len(LOCALES),
        "independently_sourced_original_catalog_records": 100,
        "original_qwen_drafts_approved_as_written": 0,
        "original_qwen_drafts_kept_in_actions_artifact": 100,
        "original_model_paths": dict(sorted(methods.items())),
        "new_publication_copy": "AI-curated source-bound factual rewrites; NOT Qwen narrative",
        "reviewed_medium_terms": len({(i["source_record"].get("medium_display") or "").lower()
                                      for i in manifest["artworks"] if i["source_record"].get("medium_display")}),
        "translation_mode": "Reviewed six-language patterns and exhaustive material dictionary; every record regenerated and checked against canonical metadata",
        "museum_source_records_reconciled": True,
        "live_museum_factual_reverification": False,
        "independent_human_editor": False,
        "professional_historical_certification": False,
        "independent_image_licence_certification": False,
        "editorial_approval_scope": "Literal source-record factual captions ONLY",
        "decisions": decisions,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repaired-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    manifest, museums = pilot.inspect_manifest()
    asset, report = review_manifest(manifest, args.repaired_dir)
    report["museums"] = museums
    pilot.atomic_json(args.out, asset)
    pilot.atomic_json(args.report, report)
    print("SOURCE_BOUND_AI_REVIEW_PASS",
          len(asset["records"]), "artworks", 6 * len(asset["records"]),
          "locales; original Qwen drafts preserved, not certified; no external APIs")


if __name__ == "__main__":
    main()
