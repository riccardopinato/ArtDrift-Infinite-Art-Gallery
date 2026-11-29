#!/usr/bin/env python3
"""Build a verified, static Art Drift color index from REAL packaged WebP pixels.

Web and Android use this source-keyed manifest to open color palettes
immediately. No invented artwork colors, remote processing or runtime
4,499-image crawl. Rebuild whenever the verified source pack changes.
"""
import argparse
import base64
import json
import re
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = 'assets/museums/palette_histograms_v1.json'
FILE_NAME = re.compile(r'^([a-z]+)_([0-9]+)\.webp$')

def index_sources():
    paths = {}
    for folder, aic in (
        ('assets/gallery/thumbs', True),
        ('assets/museums/thumbs', False),
        ('web/museum_thumbs', False),
    ):
        for path in sorted((ROOT / folder).glob('*.webp')):
            if aic:
                key = 'aic:' + path.stem
            else:
                matched = FILE_NAME.fullmatch(path.name)
                if matched is None:
                    raise ValueError(f'Unknown source key for {path}')
                key = matched[1] + ':' + str(int(matched[2]))
            if key in paths:
                # The last source is the same preview used by the Web package.
                # All duplicate preview aspect ratios are already validated
                # by the source geometry workflow.
                paths[key] = path
            else:
                paths[key] = path
    if len(paths) < 4000:
        raise ValueError('Missing source-verified WebPs')
    return paths

def key_fingerprint(keys):
    value = 0x811c9dc5
    for key in sorted(keys):
        for byte in (key + '\0').encode('utf-8'):
            value = ((value ^ byte) * 16777619) & 0xFFFFFFFF
    return value

def measured_bins(path):
    with Image.open(path) as source:
        sample = source.convert('RGBA').resize((32, 32), Image.Resampling.BOX)
        data = list(sample.getdata())
    bins = {}
    total = 0
    for r, g, b, a in data:
        if a < 128:
            continue
        key = ((r >> 6) << 4) | ((g >> 6) << 2) | (b >> 6)
        bucket = bins.setdefault(key, [0, 0, 0, 0])
        bucket[0] += r
        bucket[1] += g
        bucket[2] += b
        bucket[3] += 1
        total += 1
    if total == 0:
        raise ValueError(f'No opaque pixels: {path}')
    out = bytearray()
    for key in sorted(bins):
        sr, sg, sb, count = bins[key]
        rid = (((sr // count) >> 3) << 10) | (
            (((sg // count) >> 3) << 5) | ((sb // count) >> 3))
        if not (0 <= rid < 32768 and 1 <= count <= 1024):
            raise ValueError(f'Invalid quantized color: {path}')
        out.extend(rid.to_bytes(2, 'little'))
        out.extend(count.to_bytes(2, 'little'))
    if len(out) > 256 or len(out) % 4:
        raise ValueError(f'Invalid compact color count: {path}')
    return base64.b64encode(out).decode('ascii')

def generate():
    paths = index_sources()
    entries = {key: measured_bins(paths[key]) for key in sorted(paths)}
    record = {
        'schema_version': 1,
        'source_count': len(entries),
        'catalog_fingerprint_fnv1a32': key_fingerprint(entries),
        'entries': entries,
    }
    return json.dumps(record, sort_keys=True, separators=(',', ':'))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--emit', action='store_true',
        help='Print numbered chunks to temporary CI logs for commit creation')
    parser.add_argument('--out', default=OUT)
    args = parser.parse_args()
    payload = generate()
    if args.emit:
        for index, start in enumerate(range(0, len(payload), 8000)):
            print(f'ARTDRIFT_PALETTE_CHUNK:{index:05}:'
                  f'{payload[start:start+8000]}', flush=True)
    else:
        dest = ROOT / args.out
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(payload + '\n', encoding='utf8')
    print(f'ARTDRIFT_PALETTE_MANIFEST_READY {len(payload)} bytes',
          flush=True)

if __name__ == '__main__':
    main()
