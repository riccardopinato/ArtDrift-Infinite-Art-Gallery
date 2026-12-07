#!/usr/bin/env python3
"""Create research-only 29-pair high-resolution IIIF visual comparison board.

Remote image links are source-grounded from the existing AIC metadata. The
board provides a manual review form, but NEVER grants image/model rights or
labels its output as curator-independent or app distribution approved.
"""
import argparse
import html
import json
from pathlib import Path

from scripts.tai036_aic_highres_verify import validate_manifest


def build_board(shortlist, catalog):
    pairs, items = validate_manifest(shortlist, catalog)
    evidence = []
    cards = []
    for index, (source, target) in enumerate(pairs):
        a, b = (items[int(k.split(":")[1])] for k in (source, target))
        url_a = ("https://www.artic.edu/iiif/2/" + a["image_id"] +
                 "/full/843,/0/default.jpg")
        url_b = ("https://www.artic.edu/iiif/2/" + b["image_id"] +
                 "/full/843,/0/default.jpg")
        evidence.append({
            "source": source, "target": target,
            "source_image": url_a, "target_image": url_b,
            "status": "NOT_INDEPENDENTLY_REVIEWED",
        })
        cards.append(f"""<article>
  <div class="label">{index + 1}/29 · {html.escape(source)} ↔ {html.escape(target)}</div>
  <div class="compare">
    <figure><a href="{html.escape(url_a, quote=True)}" target="_blank">
      <img loading="lazy" src="{html.escape(url_a, quote=True)}"
        alt="{html.escape(a['title'], quote=True)}"></a>
      <figcaption>{html.escape(a['title'])}<small>{html.escape(a.get('artist_title') or '')}</small></figcaption></figure>
    <figure><a href="{html.escape(url_b, quote=True)}" target="_blank">
      <img loading="lazy" src="{html.escape(url_b, quote=True)}"
        alt="{html.escape(b['title'], quote=True)}"></a>
      <figcaption>{html.escape(b['title'])}<small>{html.escape(b.get('artist_title') or '')}</small></figcaption></figure>
  </div>
  <p>Fonte: Art Institute of Chicago · IIIF 843px · classificazione automatica preliminare</p>
  <label>Valutazione indipendente <select class="rating" data-index="{index}">
    <option value="">Non valutato</option><option value="STRONG">Forte</option>
    <option value="ACCEPTABLE">Accettabile</option><option value="REJECT">Escludere</option></select></label>
</article>""")
    payload = json.dumps(evidence).replace("<", "\\u003c").replace(">", "\\u003e")
    return """<!doctype html><html lang="it"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TAI-036 · 29 confronti AIC IIIF da verificare</title>
<style>
body{font:15px/1.5 system-ui;background:#f6f5f2;color:#292b29;max-width:1300px;padding:24px;margin:auto}
h1{font-size:clamp(22px,3vw,34px)}.intro{max-width:950px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,520px),1fr));gap:16px}
article{background:white;border:1px solid #ddd;border-radius:12px;padding:16px}
.compare{display:grid;grid-template-columns:1fr 1fr;gap:12px}
figure{margin:0;min-width:0}img{width:100%;height:330px;object-fit:contain;background:#f5f5f3}
figcaption{font-weight:600}small{display:block;font-weight:400}
.label{font-weight:700;margin-bottom:12px}article p{font-size:12px;color:#666}
select,input,button{padding:9px;font:inherit;border:1px solid #888;border-radius:6px}
button{color:white;background:#292b29;cursor:pointer}
.toolbar{position:sticky;top:0;display:flex;flex-wrap:wrap;gap:12px;align-items:center;
background:white;border:1px solid #ddd;padding:12px;margin:12px 0 24px;z-index:5}
</style><body><h1>Art Drift · 29 collegamenti da verificare</h1>
<p class="intro">Immagini AIC IIIF a 843 pixel. Le immagini sono caricate dal sito del museo e
non incorporate nel file. La proposta del modello non è un giudizio curatoriale.
Nessuna valutazione sblocca automaticamente i diritti o attiva l'app.</p>
<div class="toolbar"><label>Revisore <input id="reviewer"></label>
<label>Evidenza documentata <input id="evidence" placeholder="https://..."></label>
<strong id="progress">0 / 29</strong>
<button id="export" type="button">Esporta revisione (diritti HOLD)</button></div>
<div class="grid">%%CARDS%%</div>
<script id="data" type="application/json">%%DATA%%</script>
<script>
"use strict";
const rows=JSON.parse(document.getElementById("data").textContent);
const ratings=Array(rows.length).fill("");
document.querySelectorAll(".rating").forEach(s=>s.addEventListener("change",()=>{
 ratings[Number(s.dataset.index)]=s.value;
 document.getElementById("progress").textContent=
  ratings.filter(Boolean).length+" / "+rows.length;
}));
document.getElementById("export").addEventListener("click",()=>{
 const reviewer=document.getElementById("reviewer").value.trim();
 const evidence=document.getElementById("evidence").value.trim();
 if(!reviewer||!evidence.startsWith("https://")||ratings.some(x=>!x)){
  alert("Inserisci revisore, evidenza HTTPS e tutte le 29 valutazioni.");return;
 }
 const data=rows.map((r,i)=>({...r,rating:ratings[i],reviewer,evidence,
  model_license:"HOLD",derived_index_rights:"HOLD",release:"HOLD"}));
 const blob=new Blob([JSON.stringify(data,null,2)],{type:"application/json"});
 const url=URL.createObjectURL(blob);
 const a=document.createElement("a");a.href=url;
 a.download="tai036_29_highres_human_review_RIGHTS_HOLD.json";a.click();
 URL.revokeObjectURL(url);
});
</script></body></html>""".replace("%%CARDS%%","".join(cards)).replace("%%DATA%%",payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--shortlist", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    shortlist = json.loads(args.shortlist.read_text(encoding="utf-8"))
    catalog = json.loads((args.root / "assets/gallery/catalog.json").read_text(
        encoding="utf-8"))
    output = build_board(shortlist, catalog)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(output, encoding="utf-8")
    print("TAI036_29_HIGHRES_REVIEW_BOARD_READY")


if __name__ == "__main__":
    main()
