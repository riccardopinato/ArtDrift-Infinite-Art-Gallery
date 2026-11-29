#!/usr/bin/env python3
"""Measure genuine WebP intrinsic dimensions without Pillow or remote requests.
The resulting source-key map is used for aspect-accurate Art Drift layout.
A ratio is never guessed from metadata when a source thumbnail exists.
"""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATT = re.compile(r'^([a-z]+)_([0-9]+)\\.webp$')

def read_webp_dimensions(path: Path):
    with path.open('rb') as f:
        data = f.read(48)
    if len(data) < 30 or data[:4] != b'RIFF' or data[8:12] != b'WEBP':
        raise ValueError(f'not a WebP: {path}')
    kind = data[12:16]
    if kind == b'VP8X':
        width = 1 + int.from_bytes(data[24:27], 'little')
        height = 1 + int.from_bytes(data[27:30], 'little')
    elif kind == b'VP8L':
        if data[20] != 0x2F:
            raise ValueError(f'invalid VP8L header: {path}')
        b0, b1, b2, b3 = data[21:25]
        width = 1 + b0 + ((b1 & 0x3F) << 8)
        height = 1 + (b1 >> 6) + (b2 << 2) + ((b3 & 0x0F) << 10)
    elif kind == b'VP8 ':
        if data[23:26] != b'\\x9d\\x01\\x2a':
            raise ValueError(f'invalid VP8 header: {path}')
        width = int.from_bytes(data[26:28], 'little') & 0x3FFF
        height = int.from_bytes(data[28:30], 'little') & 0x3FFF
    else:
        raise ValueError(f'unsupported WebP chunk {kind!r}: {path}')
    if not (1 <= width <= 32768 and 1 <= height <= 32768):
        raise ValueError(f'out-of-range WebP dimensions: {path}')
    return [width, height]

def manifest():
    measured = {}
    mismatches = []
    directories = [
        ('assets/gallery/thumbs', True),
        ('assets/museums/thumbs', False),
        ('web/museum_thumbs', False),
    ]
    for dirname, aic in directories:
        for path in sorted((ROOT / dirname).glob('*.webp')):
            if aic:
                key = 'aic:' + path.stem
            else:
                matched = PATT.fullmatch(path.name)
                if matched is None:
                    raise ValueError(f'unrecognized image identity: {path}')
                key = matched[1] + ':' + str(int(matched[2]))
            dimensions = read_webp_dimensions(path)
            prev = measured.get(key)
            if prev is not None and abs(prev[0] / prev[1] -
                    dimensions[0] / dimensions[1]) > .015:
                mismatches.append(key)
            # Later packaged images (Web) are the preview rendered on Web;
            # otherwise the first measured original is retained.
            measured[key] = dimensions
    if not measured:
        raise ValueError('No verified WebP image dimensions')
    return {'schema_version': 1, 'source_count': len(measured),
            'sources': {key: measured[key] for key in sorted(measured)},
            'duplicate_aspect_mismatches': sorted(set(mismatches))}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--emit', action='store_true')
    parser.add_argument('--out', default='assets/museums/artwork_aspects_v1.json')
    args = parser.parse_args()
    record = manifest()
    payload = json.dumps(record, separators=(',', ':'), ensure_ascii=True)
    if args.emit:
        print('ARTDRIFT_ASPECT_MANIFEST_JSON=' + payload, flush=True)
    else:
        dest = ROOT / args.out
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(payload + '\\n', encoding='utf8')
    print('ARTDRIFT_VERIFIED_SHAPES', record['source_count'],
          'MISMATCHES', len(record['duplicate_aspect_mismatches']))

if __name__ == '__main__':
    main()
