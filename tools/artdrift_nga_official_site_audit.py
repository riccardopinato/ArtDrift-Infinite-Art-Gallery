#!/usr/bin/env python3
"""Read-only, bounded NGA page/link and image-rights research. No approval writes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
import hashlib
import json
from pathlib import Path
import re
import time
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

SOURCE = "assets/museums/catalog_fasttrack_modern_nga_20261202.json"
PIN = "c9bedb4c3d639ac12bd0aeeb8a510e9295ee69fd"
SKIP = {"a", "an", "the", "of", "by", "with", "in", "on", "at", "for", "to", "from"}
PUBLIC_DOMAIN = "this object's media is free and in the public domain"
UNAVAILABLE = "this object's media is not available for download"

def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()

def candidates(row):
    native = row["museum_native_id"]
    tokens = norm(row["title"]).split()
    if not tokens:
        return []
    known = urlsplit(row["remote_museum_url"]).path
    slugs = []
    if re.fullmatch(r"/artworks/" + re.escape(native) + r"-[a-z0-9-]+", known):
        slugs.append(known)
    slugs.extend(["/artworks/" + native + "-" +
                  "-".join(t for t in tokens if t not in SKIP),
                  "/artworks/" + native + "-" + "-".join(tokens)])
    return ["https://www.nga.gov" + s for i, s in enumerate(slugs)
            if s not in slugs[:i]]

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.hidden = 0
        self.heading = []
        self.headings = []
        self.words = []
    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript"}:
            self.hidden += 1
        if tag == "h1":
            self.depth += 1
            self.heading = []
    def handle_endtag(self, tag):
        if tag == "h1" and self.depth:
            self.headings.append(" ".join(self.heading).strip())
            self.depth -= 1
        if tag in {"script", "style", "noscript"} and self.hidden:
            self.hidden -= 1
    def handle_data(self, data):
        if not self.hidden:
            self.words.append(data)
            if self.depth:
                self.heading.append(data)

def classify(raw, url, native, title):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname != "www.nga.gov" or not re.fullmatch(
            r"/artworks/" + re.escape(native) + r"-[a-z0-9-]+/?", parsed.path):
        return "WRONG_DESTINATION"
    page = Page()
    page.feed(raw)
    if norm(title) not in {norm(v) for v in page.headings}:
        return "TITLE_MISMATCH"
    content = re.sub(r"\s+", " ", " ".join(page.words)).lower()
    content = content.replace("\u2019", "'").replace("\u2018", "'")
    if UNAVAILABLE in content:
        return "RIGHTS_HOLD_MEDIA_NOT_DOWNLOADABLE"
    if PUBLIC_DOMAIN in content:
        return "VERIFIED_PD_MEDIA"
    return "MEDIA_RIGHTS_UNVERIFIED"

def check(row, timeout=8):
    result = {"source_identity": row["source_identity"],
              "title": row["title"], "status": "NOT_VERIFIED",
              "canonical_url": None, "attempts": []}
    native = row["museum_native_id"]
    for url in candidates(row):
        time.sleep(0.35)
        try:
            request = Request(url, headers={"Accept": "text/html",
                "User-Agent": "ArtDrift-Official-Catalogue-QA/1.0"})
            with urlopen(request, timeout=timeout) as response:
                final = response.geturl()
                if "text/html" not in response.headers.get("Content-Type", ""):
                    raise ValueError("not HTML")
                b = response.read(2_000_001)
                if len(b) > 2_000_000:
                    raise ValueError("oversized")
            status = classify(b.decode("utf-8", errors="replace"),
                              final, native, row["title"])
            result["attempts"].append({"url": url, "result": status})
            if status in {"VERIFIED_PD_MEDIA", "RIGHTS_HOLD_MEDIA_NOT_DOWNLOADABLE",
                          "MEDIA_RIGHTS_UNVERIFIED"}:
                result.update({"status": status, "canonical_url": final,
                               "page_sha256": hashlib.sha256(b).hexdigest()})
                break
        except (HTTPError, URLError, TimeoutError, ValueError, OSError) as exc:
            result["attempts"].append({"url": url, "result": "UNVERIFIED_NETWORK",
                                      "http_status": getattr(exc, "code", None)})
    return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--timeout", type=float, default=8)
    parser.add_argument("--limit", type=int, default=150)
    args = parser.parse_args()
    assert 1 <= args.workers <= 3 and 1 <= args.limit <= 150
    rows = json.loads((args.root / SOURCE).read_text(encoding="utf-8"))
    assert len(rows) == 150
    results = []
    selected = rows[:args.limit]
    # A sequence of 403 responses indicates that the official host is denying
    # automated requests; avoid hundreds of additional retries to the museum.
    for offset in range(0, len(selected), 6):
        group = selected[offset:offset + 6]
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            outcomes = list(pool.map(lambda row: check(row, args.timeout), group))
        results.extend(outcomes)
        fully_blocked = sum(bool(outcome["attempts"]) and
                            all(a.get("http_status") == 403
                                for a in outcome["attempts"]) for outcome in outcomes)
        if len(outcomes) >= 4 and fully_blocked >= 4 and not any(
                x["status"] in {"VERIFIED_PD_MEDIA",
                                "RIGHTS_HOLD_MEDIA_NOT_DOWNLOADABLE"}
                for x in outcomes):
            for row in selected[offset + len(group):]:
                results.append({
                    "source_identity": row["source_identity"],
                    "title": row["title"],
                    "status": "NOT_CHECKED_SITE_BLOCKED_403",
                    "canonical_url": None,
                    "attempts": []})
            print("NGA_SITE_403_CIRCUIT_BREAKER", fully_blocked,
                  "blocked of", len(outcomes), "checked in last wave")
            break
    counts = {}
    for result in results:
        counts[result["status"]] = counts.get(result["status"], 0) + 1
    report = {"schema": 1, "mode": "RESEARCH_ONLY_NO_AUTO_PROMOTION",
              "pinned_NGA_commit": PIN,
              "checked_utc": datetime.now(timezone.utc).isoformat(),
              "workers": args.workers, "checked": len(results),
              "counts": counts, "records": results}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) +
                           "\n", encoding="utf-8")
    print("NGA_LIVE_PAGE_AUDIT_RESEARCH", json.dumps(counts, sort_keys=True))
    for item in results:
        if item["status"] in {"VERIFIED_PD_MEDIA", "RIGHTS_HOLD_MEDIA_NOT_DOWNLOADABLE"}:
            print(item["source_identity"], item["status"], item["canonical_url"])

if __name__ == "__main__":
    main()
