#!/usr/bin/env python3
"""Visual contact sheet and pixel/aspect sampling for live official CMA JPEGs.

Outputs a reviewer contact sheet as a CI artifact, never a redistributed
image asset in git. Validates decoded JPEGs and full-boundary aspect ratios.
Only official CC0 URLs recorded in source-verified 3x100 manifests.
"""
import concurrent.futures
import io
import json
from pathlib import Path
from urllib.request import Request, urlopen

from PIL import Image, ImageDraw, ImageFont, ImageStat

ROOT = Path(__file__).resolve().parents[1]
OUT = Path("/tmp/artdrift-fasttrack-visual-qa")
OUT.mkdir(parents=True, exist_ok=True)
URL_BASE = "https://openaccess-cdn.clevelandart.org/"

def entries():
    results = []
    for wave in range(1, 4):
        path = ROOT / "assets/museums" / f"catalog_fasttrack_cleveland_20261129_{wave:03}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        assert len(data) == 100
        for offset in range(0, 100, 8):
            row = data[offset]
            if not row["remote_preview_url"].startswith(URL_BASE):
                raise ValueError(f"untrusted provider: {row['id']}")
            results.append((wave, offset, row))
    return results

def fetch(item):
    wave, offset, row = item
    url = row["remote_preview_url"]
    req = Request(url, headers={
        "User-Agent": "ArtDriftImageQA/2.0",
        "Accept": "image/jpeg",
    })
    with urlopen(req, timeout=22) as response:
        if response.status != 200:
            raise ValueError(f"bad JPEG status: {response.status}")
        # A JPEG 'web' response should be substantially smaller than 8MB.
        payload = response.read(8 * 1024 * 1024 + 1)
        if len(payload) > 8 * 1024 * 1024:
            raise ValueError(f"oversized web response: {row['id']}")
    with Image.open(io.BytesIO(payload)) as source:
        if source.format != "JPEG":
            raise ValueError(f"unsupported image type: {row['id']}")
        source.load()
        width, height = source.size
        hint = row["thumbnail"]
        expected = float(hint["width"]) / float(hint["height"])
        actual = width / height
        # The official image metadata should describe the same complete
        # composition. This rejects mismatched/cropped alt photographs.
        if abs(actual / expected - 1) > 0.06:
            raise ValueError(
                f"metadata/real-pixel ratio mismatch {row['id']}: "
                f"{expected:.3f} versus {actual:.3f}")
        if max(width, height) < 800:
            raise ValueError(f"undersized JPEG {row['id']}: {width}x{height}")
        image = source.convert("RGB")
        image.thumbnail((220, 174), Image.Resampling.LANCZOS)
        variation = sum(ImageStat.Stat(image).stddev) / 3.0
        if variation < 3.0:
            raise ValueError(f"blank or near-solid content: {row['id']}")
        return {
            "id": row["id"], "source": row["source_identity"],
            "wave": wave, "offset": offset, "title": row["title"],
            "artist": row["artist_title"], "width": width,
            "height": height, "stddev": round(variation, 2),
        }, image

def main():
    selected = entries()
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        examined = list(pool.map(fetch, selected))
    # 3 waves x 13 samples = 39 artworks, not user supplied / generated.
    assert len(examined) == 39
    cols, rows = 6, 7
    tw, th, pad, caption = 220, 174, 13, 55
    sheet = Image.new("RGB",
                      (cols * (tw + pad) + pad,
                       rows * (th + caption + pad) + pad),
                      (239, 235, 229))
    draw = ImageDraw.Draw(sheet)
    report = []
    for i, (metadata, image) in enumerate(examined):
        col, row = i % cols, i // cols
        left = pad + col * (tw + pad)
        top = pad + row * (th + caption + pad)
        # Fill ONLY sheet background; painting keeps native proportion.
        x = left + (tw - image.width) // 2
        y = top + (th - image.height) // 2
        sheet.paste(image, (x, y))
        label = f"{metadata['wave']}.{metadata['offset']:02} {metadata['source']}"
        draw.text((left, top + th + 4), label, fill=(54, 41, 32))
        draw.text((left, top + th + 21), metadata["title"][:27],
                  fill=(66, 52, 40))
        draw.text((left, top + th + 38), metadata["artist"][:30],
                  fill=(95, 78, 64))
        report.append(metadata)
    sheet.save(OUT / "cleveland_39_artworks_visual_review.png",
               optimize=True)
    (OUT / "decoded_image_report.json").write_text(
        json.dumps({"count": len(report), "records": report},
                   indent=2, ensure_ascii=False),
        encoding="utf-8")
    print("FASTTRACK_VISUAL_IMAGE_QA_PASS", json.dumps({
        "decoded": len(report),
        "ratio_verified": len(report),
        "sample_min_stddev": min(record["stddev"] for record in report),
        "sample_min_width": min(record["width"] for record in report),
        "contact_sheet": str(OUT / "cleveland_39_artworks_visual_review.png"),
    }), flush=True)

if __name__ == "__main__":
    main()
