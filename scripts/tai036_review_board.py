#!/usr/bin/env python3
"""HTML artwork comparison board for 216 pairs, no embedded image bytes.

Uses immutable existing public GitHub thumbnail references. Browser accesses
only the already-public repository raw image links; nothing auto-approves.
Human ratings export a review CSV with evidence, but model/image rights gates
remain HOLD and the compact index builder still refuses release.
"""
import argparse
import html
import json
from pathlib import Path
from urllib.parse import quote

from tools.tai036_build_approved_neighbors import load_csv

REPO = "riccardopinato/ArtDrift-Infinite-Art-Gallery"
PINNED_ART_SHA = "1c5d178992db99df59715461cae994cdd30b15df"


def make_board(rows, revision=PINNED_ART_SHA):
    if not revision or any(ch not in "0123456789abcdef" for ch in revision) or len(revision) != 40:
        raise ValueError("Source image ref must be a full immutable commit SHA")
    cards = []
    for index, row in enumerate(rows):
        source = row["source_key"]
        target = row["target_key"]
        source_id = source.split(":")[1]
        target_id = target.split(":")[1]
        base = f"https://raw.githubusercontent.com/{REPO}/{revision}/assets/gallery/thumbs/"
        src = html.escape(base + quote(source_id) + ".webp", quote=True)
        dst = html.escape(base + quote(target_id) + ".webp", quote=True)
        title_source = html.escape(row["source_title"])
        title_target = html.escape(row["target_title"])
        artist_source = html.escape(row["source_artist"])
        artist_target = html.escape(row["target_artist"])
        support = html.escape(row["metadata_support"])
        cards.append(f"""
<article class="pair" data-index="{index}">
  <div class="info"><strong>{html.escape(source)} → {html.escape(target)}</strong>
    <span>Rank {html.escape(row["rank"])} · TAI cosine {html.escape(row["cosine"])}</span>
    <small>Metadati: {support} · NON certificato</small></div>
  <div class="images">
    <figure><img loading="lazy" src="{src}" alt="Opera di partenza {title_source}">
      <figcaption>{title_source}<small>{artist_source}</small></figcaption></figure>
    <figure><img loading="lazy" src="{dst}" alt="Opera suggerita {title_target}">
      <figcaption>{title_target}<small>{artist_target}</small></figcaption></figure>
  </div>
  <label>Valutazione umana della somiglianza
    <select class="rating" data-index="{index}">
      <option value="">Non valutato</option>
      <option value="STRONG">Forte</option>
      <option value="ACCEPTABLE">Accettabile</option>
      <option value="REJECT">Non pertinente</option>
    </select>
  </label>
</article>""")
    # JSON inserted into an inert script tag, with HTML-sensitive tokens escaped.
    payload = json.dumps(rows, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    page = """<!doctype html>
<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Art Drift — 216 coppie TAI-036 da revisionare</title>
<style>
:root{color-scheme:light;font:15px/1.45 system-ui,sans-serif;background:#f6f5f2;color:#292b29}
*{box-sizing:border-box} body{max-width:1260px;margin:0 auto;padding:24px}
h1{font-size:clamp(23px,3vw,34px);line-height:1.15} p{max-width:900px}
.toolbar{position:sticky;top:0;padding:14px;background:#fff;border:1px solid #d6d6d2;
display:flex;gap:12px;flex-wrap:wrap;align-items:center;z-index:5;border-radius:12px}
.toolbar label{display:flex;gap:6px;align-items:center}.toolbar input{max-width:220px}
button,input,select{font:inherit;padding:8px;border:1px solid #888;border-radius:6px}
button{background:#292b29;color:white;cursor:pointer}
#grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,460px),1fr));gap:16px;margin-top:24px}
.pair{background:white;border:1px solid #d6d6d2;padding:14px;border-radius:12px}
.info{display:grid;gap:3px;margin-bottom:12px}.info span,.info small{color:#555}
.images{display:grid;grid-template-columns:1fr 1fr;gap:10px}
figure{margin:0;min-width:0}img{width:100%;height:220px;object-fit:contain;background:#f2f1ee}
figcaption{font-weight:600;min-height:60px}figcaption small{font-weight:400;display:block}
.pair>label{display:block;margin-top:10px}.pair select{display:block;width:100%;margin-top:5px}
.notice{color:#754500;font-weight:600}#state{min-width:160px}
</style></head>
<body><h1>Art Drift · 216 confronti «Opere simili»</h1>
<p class="notice">Ricerche preliminari, non approvate. Questo foglio NON abilita pubblicazione,
non concede licenze e non assegna giudizi estetici in automatico. Le immagini
sono richieste direttamente al repository pubblico GitHub, senza incorporarle nel file.</p>
<p>Confronta soggetto, palette, composizione e pennellata. Indica «Non pertinente» anche
quando i quadri hanno lo stesso artista ma soggetti incompatibili. Le immagini piccole
possono nascondere dettagli: non trasformare una valutazione incerta in approvazione.</p>
<div class="toolbar">
<label>Revisore <input id="reviewer" placeholder="Identificativo revisore"></label>
<label>Evidenza <input id="evidence" placeholder="https://..."></label>
<label>Mostra <select id="filter"><option value="all">Tutte</option>
<option value="pending">Da valutare</option><option value="rated">Valutate</option></select></label>
<strong id="state">0 / 216 valutate</strong>
<button id="export" type="button">Esporta CSV di revisione</button>
</div><main id="grid">%%CARDS%%</main>
<script type="application/json" id="rows">%%DATA%%</script>
<script>
"use strict";
const rows=JSON.parse(document.getElementById("rows").textContent);
const ratings=new Array(rows.length).fill("");
const els=[...document.querySelectorAll(".pair")];
const selector=document.getElementById("filter");
function update(){
 const done=ratings.filter(Boolean).length;
 document.getElementById("state").textContent=done+" / "+rows.length+" valutate";
 for(let i=0;i<els.length;i++){
   els[i].hidden=(selector.value==="pending"&&!!ratings[i])||
                 (selector.value==="rated"&&!ratings[i]);
 }
}
document.querySelectorAll(".rating").forEach(control=>{
 control.addEventListener("change",()=>{
   ratings[Number(control.dataset.index)]=control.value;update();
 });
});
selector.addEventListener("change",update);
function escapeCsv(value){return '"'+String(value??"").replaceAll('"','""')+'"';}
document.getElementById("export").addEventListener("click",()=>{
 const reviewer=document.getElementById("reviewer").value.trim();
 const evidence=document.getElementById("evidence").value.trim();
 if(ratings.some(x=>!x)||!reviewer||!/^https:\/\//.test(evidence)){
   alert("Completa tutte le 216 valutazioni, il revisore e una URL di evidenza HTTPS.");
   return;
 }
 const columns=Object.keys(rows[0]);
 const lines=[columns.map(escapeCsv).join(",")];
 for(let i=0;i<rows.length;i++){
   const row={...rows[i]};
   row.visual_review=ratings[i];
   row.reviewer=reviewer;row.review_evidence=evidence;
   row.decision=(ratings[i]==="REJECT")?"REJECT":"APPROVE";
   // Never unlock rights or model distribution from a visual opinion.
   row.model_redistribution="HOLD";
   row.image_rights_gate="UNVERIFIED";
   lines.push(columns.map(k=>escapeCsv(row[k])).join(","));
 }
 const blob=new Blob([lines.join("\\n")+"\\n"],{type:"text/csv;charset=utf-8"});
 const url=URL.createObjectURL(blob);
 const a=document.createElement("a");
 a.href=url;a.download="tai036_216_human_review_RIGHTS_HOLD.csv";
 a.click();
 URL.revokeObjectURL(url);
});
update();
</script></body></html>"""
    return page.replace("%%CARDS%%", "".join(cards)).replace("%%DATA%%", payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screen", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    html_text = make_board(load_csv(args.screen))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(html_text, encoding="utf-8")
    print("TAI036_REVIEW_BOARD_READY: 216 image-side-by-side comparisons, all HOLD")


if __name__ == "__main__":
    main()
