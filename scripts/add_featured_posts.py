#!/usr/bin/env python3
"""Extract X/Twitter post URLs from text (e.g. a GitHub Issue) and prepend them
to assets/featured_posts.json with deduplication and a max-item cap.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATH = ROOT / "assets" / "featured_posts.json"

STATUS_URL_RE = re.compile(
    r"https?://(?:www\.)?(?:x|twitter)\.com/([A-Za-z0-9_]{1,15})/status/(\d+)"
)


def extract_x_urls(text: str) -> list[str]:
    """Return unique normalized https://x.com/<user>/status/<id> URLs in order."""
    seen_ids: set[str] = set()
    urls: list[str] = []
    for match in STATUS_URL_RE.finditer(text or ""):
        user, status_id = match.group(1), match.group(2)
        if status_id in seen_ids:
            continue
        seen_ids.add(status_id)
        urls.append(f"https://x.com/{user}/status/{status_id}")
    return urls


def status_id_of(url: str) -> str | None:
    match = STATUS_URL_RE.search(url or "")
    return match.group(2) if match else None


def update_featured_posts(path: Path, text: str, max_items: int = 6) -> tuple[list[str], list[str]]:
    new_urls = extract_x_urls(text)
    if not new_urls:
        return [], []

    existing: list[str] = []
    if path.exists():
        raw = json.loads(path.read_text(encoding="utf-8"))
        for item in raw:
            if isinstance(item, str):
                u = item.strip()
            elif isinstance(item, dict):
                u = (item.get("url") or "").strip()
            else:
                u = ""
            if u:
                existing.append(u)

    existing_ids = {sid for u in existing if (sid := status_id_of(u))}
    added = [u for u in new_urls if status_id_of(u) not in existing_ids]
    if not added:
        return [], existing

    merged = sorted(
        added + existing,
        key=lambda u: int(status_id_of(u) or 0),
        reverse=True,
    )[:max_items]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return added, merged


def main() -> int:
    parser = argparse.ArgumentParser(description="Add X post URLs to featured_posts.json")
    parser.add_argument("--file", type=Path, default=DEFAULT_PATH)
    parser.add_argument("--max-items", type=int, default=6)
    parser.add_argument("--text", default=None, help="Input text containing X post URLs")
    args = parser.parse_args()

    text = args.text if args.text is not None else os.environ.get("ISSUE_TEXT", "")
    added, merged = update_featured_posts(args.file, text, max_items=args.max_items)

    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a", encoding="utf-8") as f:
            f.write(f"added_count={len(added)}\n")
            f.write(f"total_count={len(merged)}\n")

    if added:
        print(f"Added {len(added)} featured post(s); total kept: {len(merged)}")
        for u in added:
            print(f"  + {u}")
    else:
        print("No new valid X post URLs found.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
