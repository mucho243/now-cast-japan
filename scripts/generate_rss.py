#!/usr/bin/env python3
"""Generate an Apple Podcasts / Spotify compatible RSS 2.0 feed for Now Cast Japan."""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, tostring
from xml.dom import minidom

ITUNES_NS = "http://www.itunes.com/dtds/podcast-1.0.dtd"
ATOM_NS = "http://www.w3.org/2005/Atom"


def format_duration(seconds: int) -> str:
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def build_rss(episodes: list[dict], base_url: str, author: str, owner_email: str) -> str:
    rss = Element(
        "rss",
        {
            "version": "2.0",
            "xmlns:itunes": ITUNES_NS,
            "xmlns:atom": ATOM_NS,
        },
    )
    channel = SubElement(rss, "channel")
    feed_url = f"{base_url.rstrip('/')}/feed.xml"
    cover_url = f"{base_url.rstrip('/')}/assets/cover.jpg"

    SubElement(channel, "title").text = "Now Cast Japan"
    SubElement(channel, "link").text = base_url
    SubElement(
        channel,
        "atom:link",
        {"href": feed_url, "rel": "self", "type": "application/rss+xml"},
    )
    SubElement(channel, "language").text = "ja"
    SubElement(channel, "copyright").text = "© 2026 Now Cast Japan"
    SubElement(
        channel,
        "description",
    ).text = (
        "ServiceNow Communityの最新情報・AI/開発者Tips・過去の人気投稿を、"
        "毎週月曜日 朝7:00（約8〜10分）に日本語ラジオ（ミナ＆ケンの掛け合い）でお届けします。"
        "2026年12月の第0回・開局前特番を経て、2027年1月4日（月）朝7時より本格開局！"
    )
    SubElement(channel, "itunes:author").text = author
    SubElement(channel, "itunes:explicit").text = "false"
    SubElement(channel, "itunes:type").text = "episodic"
    SubElement(channel, "itunes:image", {"href": cover_url})
    cat = SubElement(channel, "itunes:category", {"text": "Technology"})
    SubElement(cat, "itunes:category", {"text": "Tech News"})

    owner = SubElement(channel, "itunes:owner")
    SubElement(owner, "itunes:name").text = author
    SubElement(owner, "itunes:email").text = owner_email

    for ep in sorted(episodes, key=lambda x: x.get("episode_number", 0), reverse=True):
        item = SubElement(channel, "item")
        SubElement(item, "title").text = ep["title"]
        ep_num = ep.get("episode_number")
        if ep_num is not None and ep_num > 0:
            SubElement(item, "itunes:episode").text = str(ep_num)
            SubElement(item, "itunes:episodeType").text = "full"
        else:
            SubElement(item, "itunes:episodeType").text = "trailer" if ep_num is None else "bonus"
        SubElement(item, "itunes:subtitle").text = ep.get("subtitle", "")
        SubElement(item, "itunes:author").text = author
        SubElement(item, "itunes:explicit").text = "false"
        SubElement(item, "itunes:duration").text = format_duration(ep.get("duration_sec", 0))
        SubElement(item, "pubDate").text = ep["pub_date"]
        SubElement(item, "guid", {"isPermaLink": "false"}).text = ep["guid"]

        x_intent_url = (
            "https://x.com/intent/tweet?hashtags=NowCastJP&text="
            "%E3%80%90Now%20Cast%20Japan%E3%81%B8%E3%81%AE%E3%81%8A%E4%BE%BF%E3%82%8A%E3%80%91%0A"
        )
        issue_url = "https://github.com/mucho243/now-cast-japan/issues/new?template=listener_mail.yml"

        links_html = "".join(
            f'<li><a href="{html.escape(l["url"])}">{html.escape(l["title"])}</a></li>'
            for l in ep.get("links", [])
        )
        desc = f'<p>{html.escape(ep.get("summary", ""))}</p>'
        desc += (
            f'<p><strong>お便り・リクエスト</strong></p><ul>'
            f'<li><a href="{html.escape(x_intent_url)}">X で #NowCastJP をつけて送る</a></li>'
            f'<li><a href="{html.escape(issue_url)}">お便りフォーム（GitHub Issues）</a></li>'
            f'<li><a href="{html.escape(base_url)}">番組ポータル</a></li>'
            f'</ul>'
        )
        if links_html:
            desc += f'<p><strong>参照リンク</strong></p><ul>{links_html}</ul>'
        SubElement(item, "description").text = desc

        plain_summary = (
            f'{ep.get("summary", "")}\n\n'
            f'▼ お便り・リクエスト\n'
            f'Xで #NowCastJP をつけて送る: {x_intent_url}\n'
            f'お便りフォーム: {issue_url}\n'
            f'番組ポータル: {base_url}'
        )
        SubElement(item, "itunes:summary").text = plain_summary

        audio_url = f"{base_url.rstrip('/')}/audio/{ep['audio_file']}"
        SubElement(
            item,
            "enclosure",
            {
                "url": audio_url,
                "length": str(ep.get("audio_size_bytes", 0)),
                "type": "audio/mpeg",
            },
        )

    rough = tostring(rss, encoding="utf-8")
    return minidom.parseString(rough).toprettyxml(indent="  ", encoding="utf-8").decode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Podcast RSS feed.xml")
    parser.add_argument(
        "--episodes-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "episodes",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "dist" / "feed.xml",
    )
    parser.add_argument("--base-url", default="https://example.github.io/now-cast-japan")
    parser.add_argument("--author", default="Now Cast Japan")
    import os
    parser.add_argument(
        "--owner-email",
        default=os.environ.get("PODCAST_OWNER_EMAIL") or "contact@example.com",
    )
    args = parser.parse_args()

    episodes = []
    for meta_path in sorted(args.episodes_dir.glob("*/metadata.json")):
        episodes.append(json.loads(meta_path.read_text(encoding="utf-8")))

    if not episodes:
        raise SystemExit(f"No metadata.json files found under {args.episodes_dir}")

    xml_text = build_rss(episodes, args.base_url, args.author, args.owner_email)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(xml_text, encoding="utf-8")
    print(f"Generated RSS feed with {len(episodes)} episode(s): {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
