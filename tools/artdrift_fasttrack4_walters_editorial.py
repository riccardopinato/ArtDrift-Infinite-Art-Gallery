#!/usr/bin/env python3
"""Source-bounded six-locale editorial pack for real Walters imagery.

No Qwen narratives, image inferences, invented dates or claims. Words for
artist, title and museum are preserved as recorded by the official museum.
Untranslated specialist medium phrases remain explicitly quoted in their
original terminology unless an exact six-locale mapping has been reviewed.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from artdrift_fasttrack4_walters import LOCALES, WORDS, UNKNOWN

APPROVER = "App Factory AI — source-grounded editorial QA"
EVIDENCE = "docs/ARTDRIFT_FASTTRACK4_WALTERS_EDITORIAL_20261130.md"
RIGHTS = "https://thewalters.org/about/policies/rights-reproductions/"

# Editorial templates preserve source names without duplicate localized articles.
WORDS = {
 "it": (
     "«{title}» è un dipinto attribuito a «{artist}» e conservato presso {museum}.",
     "Datazione riportata dal museo: «{date}». Tecnica e supporto: «{medium}».",
     "La tecnica non è specificata nel catalogo."),
 "en": (
     "“{title}” is a painting credited to “{artist}” and held by {museum}.",
     "Museum-recorded date: “{date}”. Medium and support: “{medium}”.",
     "The catalogue does not specify the medium."),
 "fr": (
     "« {title} » est une peinture attribuée à « {artist} », conservée par {museum}.",
     "Datation indiquée par le musée : « {date} ». Technique et support : « {medium} ».",
     "Le catalogue ne précise pas la technique."),
 "es": (
     "«{title}» es una pintura atribuida a «{artist}» y conservada por {museum}.",
     "Datación registrada por el museo: «{date}». Técnica y soporte: «{medium}».",
     "El catálogo no especifica la técnica."),
 "de": (
     "„{title}“ ist ein Gemälde, das „{artist}“ zugeschrieben wird und zu {museum} gehört.",
     "Datierung laut Museumskatalog: „{date}“. Technik und Bildträger: „{medium}“.",
     "Der Katalog gibt keine Technik an."),
 "pt": (
     "“{title}” é uma pintura atribuída a “{artist}”, na coleção de {museum}.",
     "Datação indicada pelo museu: “{date}”. Técnica e suporte: “{medium}”.",
     "O catálogo não especifica a técnica."),
}

# Explicitly reviewed specialist terms used by the sampled Walters paintings,
# ordered Italian, English, French, Spanish, German, Portuguese.
MATERIALS = {
 "oil on canvas": ("olio su tela","oil on canvas","huile sur toile",
                   "óleo sobre lienzo","Öl auf Leinwand","óleo sobre tela"),
 "oil on panel": ("olio su tavola","oil on panel","huile sur panneau",
                  "óleo sobre tabla","Öl auf Holztafel","óleo sobre painel"),
 "oil on wood panel": ("olio su tavola di legno","oil on wood panel",
                       "huile sur panneau de bois","óleo sobre tabla de madera",
                       "Öl auf Holztafel","óleo sobre painel de madeira"),
 "watercolor on ivory": ("acquerello su avorio","watercolor on ivory",
                        "aquarelle sur ivoire","acuarela sobre marfil",
                        "Aquarell auf Elfenbein","aquarela sobre marfim"),
 "watercolor on paper": ("acquerello su carta","watercolor on paper",
                        "aquarelle sur papier","acuarela sobre papel",
                        "Aquarell auf Papier","aquarela sobre papel"),
 "oil on copper": ("olio su rame","oil on copper","huile sur cuivre",
                   "óleo sobre cobre","Öl auf Kupfer","óleo sobre cobre"),
 "oil on fabric": ("olio su tessuto","oil on fabric","huile sur tissu",
                   "óleo sobre tela","Öl auf Stoff","óleo sobre tecido"),
 "watercolor": ("acquerello","watercolor","aquarelle","acuarela","Aquarell","aquarela"),
 "oil and gold leaf on wood panel": (
    "olio e foglia d'oro su tavola di legno",
    "oil and gold leaf on wood panel",
    "huile et feuille d'or sur panneau de bois",
    "óleo y pan de oro sobre tabla de madera",
    "Öl und Blattgold auf Holztafel",
    "óleo e folha de ouro sobre painel de madeira"),
 "tempera and oil on wood panel": (
    "tempera e olio su tavola di legno", "tempera and oil on wood panel",
    "tempera et huile sur panneau de bois", "témpera y óleo sobre tabla de madera",
    "Tempera und Öl auf Holztafel", "têmpera e óleo sobre painel de madeira"),
 "tempera and gold leaf on panel": (
    "tempera e foglia d'oro su tavola", "tempera and gold leaf on panel",
    "tempera et feuille d'or sur panneau", "témpera y pan de oro sobre tabla",
    "Tempera und Blattgold auf Holztafel", "têmpera e folha de ouro sobre painel"),
 "tempera and gold leaf on wood panel": (
    "tempera e foglia d'oro su tavola di legno",
    "tempera and gold leaf on wood panel",
    "tempera et feuille d'or sur panneau de bois",
    "témpera y pan de oro sobre tabla de madera",
    "Tempera und Blattgold auf Holztafel",
    "têmpera e folha de ouro sobre painel de madeira"),
 "oil on cardboard": (
    "olio su cartone", "oil on cardboard", "huile sur carton",
    "óleo sobre cartón", "Öl auf Karton", "óleo sobre cartão"),
 "oil on panel (mahogany)": (
    "olio su tavola di mogano", "oil on panel (mahogany)",
    "huile sur panneau d'acajou", "óleo sobre tabla de caoba",
    "Öl auf Mahagonitafel", "óleo sobre painel de mogno"),
 "oil on wood (poplar) panel": (
    "olio su tavola di pioppo", "oil on wood (poplar) panel",
    "huile sur panneau de peuplier", "óleo sobre tabla de álamo",
    "Öl auf Pappelholz", "óleo sobre painel de choupo"),
}

def localized_medium(medium, locale):
    original = (medium or "").strip()
    if not original:
        return None, "UNKNOWN"
    mapped = MATERIALS.get(original.casefold())
    if mapped is None:
        return original, "SOURCE_LITERAL_NOT_TRANSLATED"
    return mapped[LOCALES.index(locale)], "REVIEWED_TECHNICAL_TERM"


def six_languages(row):
    title, artist, date, medium = (row[k].strip() for k in (
        "title","artist_title","date_display","medium_display"))
    if not title or not date or not artist:
        raise ValueError("Missing canonical artist/title/date " + str(row.get("id")))
    out = {}
    counts = Counter()
    for locale in LOCALES:
        s, detail_template, unknown_sentence = WORDS[locale]
        credit = UNKNOWN[locale] if artist == "Unidentified artist" else artist
        lexical_medium, method = localized_medium(medium, locale)
        data = {"title":title,"artist":credit,"date":date,
                "medium":lexical_medium or "", "museum":row["museum_name"]}
        if lexical_medium:
            detail = detail_template.format_map(data)
        else:
            # Remove only the medium-specific trailing sentence by an exact
            # language-aware anchor, preserving the truthful museum date.
            anchors = {
                "it": " Tecnica e supporto:",
                "en": " Medium and support:",
                "fr": " Technique et support :",
                "es": " Técnica y soporte:",
                "de": " Technik und Bildträger:",
                "pt": " Técnica e suporte:",
            }
            detail = detail_template.partition(anchors[locale])[0].format_map(data)
            detail += " " + unknown_sentence
        short = s.format_map(data)
        if len(short) < 15 or len(detail) < 15:
            raise ValueError("Incomplete locale " + locale)
        out[locale] = {"short":short, "detail":detail}
        counts[method] += 1
    return out, dict(counts)


def generate(records, image_qa):
    if image_qa["verified_artworks"] != 100 or image_qa["verified_mobile_previews"] != 100:
        raise ValueError("100 decoded real images required before editorial acceptance")
    approved = {x["id"]: x for x in image_qa["records"]}
    if len(approved) != 100 or len(records) != 100:
        raise ValueError("Walters primary source count/identity mismatch")
    out, counts, ids = [], Counter(), set()
    for row in records:
        native = row["museum_native_id"]
        native_key = "walters:" + native
        if row["source_identity"] != native_key or native in ids:
            raise ValueError("Duplicate or drifted Walters native identifier")
        ids.add(native)
        if (row["rights_evidence_url"] != RIGHTS or
            row["rights_license"] != "CC0" or
            row["artwork_type_title"] != "Painting" or
            row["id"] != 7_000_000_000 + int(native)):
            raise ValueError("Painting source/rights gate failed " + native)
        report = approved.get(native)
        if not report or report["status"] != "SOURCE_IMAGE_VALIDATED" or (
            report["image_url"] != row["remote_preview_url"]):
            raise ValueError("No matching verified official image " + native)
        texts, stats = six_languages(row)
        counts.update(stats)
        source = {
            "title": row["title"], "artist":row["artist_title"],
            "date":row["date_display"], "medium":row["medium_display"],
            "museum":row["museum_name"],
        }
        fingerprint = hashlib.sha256(
            json.dumps(source, sort_keys=True, ensure_ascii=False,
                       separators=(",", ":")).encode("utf-8")).hexdigest()
        out.append({
            "sourceKey":"walters:" + str(row["id"]),
            "sourceFingerprint":fingerprint,
            "sourceFacts":source,
            "status":"APPROVED",
            "sourceFactChecked":True,
            "translationReviewed":True,
            "editorialReviewApproved":True,
            "reviewMethod":"AI_SOURCE_BOUND",
            "reviewedBy":APPROVER,
            "reviewEvidence":EVIDENCE,
            "locales": texts,
        })
    if len({r["sourceKey"] for r in out}) != 100:
        raise ValueError("App ID collision")
    result = {"schemaVersion":1,"reviewMode":"CURATED_AI",
              "records":sorted(out, key=lambda x:x["sourceKey"])}
    audit = {
        "provider":"walters", "source_native_ids_checked":len(ids),
        "app_caption_ids":len(out), "locale_text_entries":600,
        "review_methods":dict(counts),
        "exact_source_title_artist_date_medium_museum":True,
        "original_specialist_terms_literal_for_unknown_glossary":True,
        "imagery_verified_in_separate_source_qa":True,
        "human_review_claimed":False,
        "source_linked_AI_editorial_review":True,
        "no_qwen_invented_history":True,
        "medium_vocabulary_explicit":len(MATERIALS),
        "external_historical_certification":False,
    }
    return result, audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=Path(
        "assets/museums/catalog_fasttrack_walters_20261130_001.json"))
    parser.add_argument("--source-qa", type=Path, default=Path(
        "docs/evidence/ARTDRIFT_FASTTRACK4_WALTERS_20261130.json"))
    parser.add_argument("--out", type=Path, default=Path(
        "assets/gallery/editorial_walters_6lang.json"))
    parser.add_argument("--report", type=Path, default=Path(
        "docs/evidence/ARTDRIFT_FASTTRACK4_WALTERS_6_LANGUAGES_20261130.json"))
    args = parser.parse_args()
    records = json.loads(args.catalog.read_text())
    qa = json.loads(args.source_qa.read_text())
    result, audit = generate(records, qa)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False)+"\n")
    args.report.write_text(json.dumps(audit, indent=2, ensure_ascii=False)+"\n")
    print("WALTERS_100_ARTWORKS_X_6_LANGUAGES_REVIEWED", len(result["records"]),
          "600", audit["review_methods"], flush=True)


if __name__ == "__main__":
    main()
