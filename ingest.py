"""Download trusted health pages and save them as JSON documents.

Usage (from the backend folder):
    python -m app.ingest

Edit data/sources.json to add or remove pages. Pages that fail to download are skipped.
When at least one page is downloaded, the built-in SAMPLE documents are removed.
"""
import json
import re
import sys
import time

import requests
from bs4 import BeautifulSoup

from . import config

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; HealthRAGBot/1.0; educational project)"}


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "doc"


def extract(html: str):
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form", "noscript"]):
        tag.decompose()
    h1 = soup.find("h1")
    if h1:
        title = h1.get_text(" ", strip=True)
    elif soup.title and soup.title.string:
        title = soup.title.string.strip()
    else:
        title = ""
    root = soup.find("article") or soup.find("main") or soup.body or soup
    seen, parts = set(), []
    for el in root.find_all(["p", "li"]):
        text = re.sub(r"\s+", " ", el.get_text(" ", strip=True))
        if len(text) < 40 or text in seen:
            continue
        seen.add(text)
        if text[-1] not in ".!?":
            text += "."
        parts.append(text)
    return title, " ".join(parts)[:15000]


def main() -> int:
    sources = json.loads(config.SOURCES_FILE.read_text(encoding="utf-8"))
    config.DOCS_DIR.mkdir(parents=True, exist_ok=True)
    saved = 0
    for src in sources:
        url = src["url"]
        try:
            resp = requests.get(url, headers=HEADERS, timeout=30)
            resp.raise_for_status()
            title, text = extract(resp.text)
            if len(text) < 300:
                raise ValueError("page text too short (page layout may have changed)")
            doc = {"title": title or src.get("title", url), "url": url, "text": text, "sample": False}
            path = config.DOCS_DIR / f"{slugify(src.get('title', title))}.json"
            path.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
            saved += 1
            print(f"[ok]   {url}  ({len(text)} chars)")
        except Exception as exc:
            print(f"[skip] {url}  -> {exc}")
        time.sleep(1)  # be polite to the server

    if saved == 0:
        print("\nNothing downloaded. Check your internet connection. Sample documents were kept.")
        return 1

    removed = 0
    for path in config.DOCS_DIR.glob("*.json"):
        if json.loads(path.read_text(encoding="utf-8")).get("sample"):
            path.unlink()
            removed += 1
    print(f"\nSaved {saved} document(s); removed {removed} sample document(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
