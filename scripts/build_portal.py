#!/usr/bin/env python3
"""Build Now Cast Japan public Podcast portal HTML automatically from episodes/*/metadata.json."""

from __future__ import annotations

import base64
import html
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COVER_PATH = ROOT / "assets" / "cover.jpg"
PLATFORMS_PATH = ROOT / "assets" / "platforms.json"
FEATURED_POSTS_PATH = ROOT / "assets" / "featured_posts.json"
EPISODES_DIR = ROOT / "episodes"
DIST_INDEX = ROOT / "dist" / "index.html"


def render_featured_posts_html() -> tuple[str, bool]:
    if not FEATURED_POSTS_PATH.exists():
        return "", False
    items = json.loads(FEATURED_POSTS_PATH.read_text(encoding="utf-8"))
    if not items:
        return (
            '<p class="ep-summary" style="margin-top:12px;">'
            'ピックアップ投稿は現在募集中です。ぜひ <strong>#NowCastJP</strong> で感想や質問を投稿してください！'
            '</p>',
            False,
        )
    cards = []
    for item in items:
        if isinstance(item, str):
            url = item.strip()
        else:
            url = (item.get("url") or "").strip()
        if not url:
            continue
        # Ensure x.com/twitter.com URLs render cleanly with widgets.js
        embed_url = url.replace("https://x.com/", "https://twitter.com/")
        cards.append(
            f'<div class="x-embed"><blockquote class="twitter-tweet" data-theme="dark">'
            f'<a href="{html.escape(embed_url)}"></a></blockquote></div>'
        )
    if not cards:
        return "", False
    return f'<div class="x-grid">{"".join(cards)}</div>', True


def render_platforms_html() -> str:
    if not PLATFORMS_PATH.exists():
        return ""
    items = json.loads(PLATFORMS_PATH.read_text(encoding="utf-8"))
    parts = []
    for p in items:
        name = html.escape(p.get("name", ""))
        url = (p.get("url") or "").strip()
        if url:
            cls = "cta x" if p.get("id") == "rss" else "cta gh"
            parts.append(
                f'<a class="{cls}" href="{html.escape(url)}" target="_blank" rel="noopener">{name}</a>'
            )
        else:
            parts.append(f'<span class="pill muted">{name}（準備中）</span>')
    return "\n".join(parts)


def fmt_duration(sec: int) -> str:
    m, s = divmod(int(sec), 60)
    return f"{m:02d}:{s:02d}"


def embed_cover_b64() -> str:
    tmp_jpg = ROOT / "dist" / "_cover_512.jpg"
    tmp_jpg.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(COVER_PATH), "-vf", "scale=512:512", "-q:v", "4", str(tmp_jpg)],
        check=True,
        capture_output=True,
    )
    b64 = base64.b64encode(tmp_jpg.read_bytes()).decode("ascii")
    tmp_jpg.unlink(missing_ok=True)
    return b64


def render_episode_cards(episodes: list[dict]) -> str:
    cards = []
    for ep in sorted(episodes, key=lambda x: x.get("episode_number", 0), reverse=True):
        links = "\n".join(
            f'<li><a href="{html.escape(l["url"])}" target="_blank" rel="noopener">'
            f'{html.escape(l["title"])}</a></li>'
            for l in ep.get("links", [])
        )
        audio_file = html.escape(ep.get("audio_file", ""))
        player_html = (
            f'<audio controls preload="none" style="width:100%;margin:4px 0 12px;" src="audio/{audio_file}"></audio>'
            if audio_file
            else ""
        )
        cards.append(
            f"""
            <article class="card">
              <h2>🎧 最新エピソード</h2>
              <p class="ep-title">{html.escape(ep["title"])}</p>
              <div class="ep-meta">公開: {html.escape(ep["pub_date"])} ・ 収録尺: {fmt_duration(ep.get("duration_sec", 0))}</div>
              <p class="ep-summary">{html.escape(ep.get("summary", ""))}</p>
              {player_html}
              <ul class="links">{links}</ul>
            </article>
            """
        )
    return "\n".join(cards)


def main() -> int:
    episodes = [
        json.loads(p.read_text(encoding="utf-8"))
        for p in sorted(EPISODES_DIR.glob("*/metadata.json"))
    ]
    cover_b64 = embed_cover_b64()
    ep_html = render_episode_cards(episodes)
    platforms_html = render_platforms_html()
    featured_html, has_x_embeds = render_featured_posts_html()
    widgets_script = (
        '<script async src="https://platform.twitter.com/widgets.js" charset="utf-8"></script>'
        if has_x_embeds
        else ""
    )

    ga4_id = os.environ.get("GA4_MEASUREMENT_ID", "").strip()
    if ga4_id:
        safe_id = html.escape(ga4_id)
        ga4_head = (
            f'<script async src="https://www.googletagmanager.com/gtag/js?id={safe_id}"></script>\n'
            f'<script>\n'
            f'  window.dataLayer = window.dataLayer || [];\n'
            f'  function gtag(){{dataLayer.push(arguments);}}\n'
            f'  gtag("js", new Date());\n'
            f'  gtag("config", "{safe_id}");\n'
            f'  document.addEventListener("click", function(e) {{\n'
            f'    var a = e.target.closest("a");\n'
            f'    if (!a || !a.href) return;\n'
            f'    gtag("event", "outbound_click", {{ link_text: (a.textContent || "").trim().slice(0, 60), link_url: a.href }});\n'
            f'  }});\n'
            f'  document.addEventListener("play", function(e) {{\n'
            f'    if (e.target && e.target.tagName === "AUDIO") {{\n'
            f'      gtag("event", "audio_play", {{ src: e.target.currentSrc || e.target.src }});\n'
            f'    }}\n'
            f'  }}, true);\n'
            f'</script>\n'
        )
    else:
        ga4_head = ""

    site_url = "https://mucho243.github.io/now-cast-japan/"
    og_image_url = f"{site_url}assets/cover.jpg"
    og_title = "Now Cast Japan — ServiceNow Community Radio"
    og_desc = "ServiceNow Community の最新情報・AI/開発Tips・人気投稿・イベントを毎週月曜朝7時に日本語で届けるラジオ番組。"

    doc = f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{og_title}</title>
<meta name="description" content="{og_desc}" />
<link rel="canonical" href="{site_url}" />
<meta property="og:type" content="website" />
<meta property="og:site_name" content="Now Cast Japan" />
<meta property="og:title" content="{og_title}" />
<meta property="og:description" content="{og_desc}" />
<meta property="og:url" content="{site_url}" />
<meta property="og:image" content="{og_image_url}" />
<meta property="og:image:type" content="image/jpeg" />
<meta property="og:image:width" content="3000" />
<meta property="og:image:height" content="3000" />
<meta property="og:image:alt" content="{og_title}" />
<meta property="og:locale" content="ja_JP" />
<meta name="twitter:card" content="summary" />
<meta name="twitter:title" content="{og_title}" />
<meta name="twitter:description" content="{og_desc}" />
<meta name="twitter:image" content="{og_image_url}" />
<meta name="twitter:image:alt" content="{og_title}" />
{ga4_head}<style>
  :root {{
    --bg: #081520;
    --card: #0f2433;
    --border: rgba(98, 216, 78, 0.22);
    --mint: #62d84e;
    --teal: #00c2a8;
    --text: #eef6f8;
    --muted: #9eb7c4;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Hiragino Kaku Gothic ProN", "Noto Sans JP", sans-serif;
    background: radial-gradient(circle at top right, #123346 0%, var(--bg) 55%);
    color: var(--text);
    line-height: 1.65;
    padding: 28px 18px 64px;
  }}
  .wrap {{ max-width: 860px; margin: 0 auto; }}
  .hero {{
    display: grid;
    grid-template-columns: 210px 1fr;
    gap: 26px;
    background: linear-gradient(135deg, rgba(15,36,51,0.96), rgba(9,26,38,0.96));
    border: 1px solid var(--border);
    border-radius: 20px;
    padding: 24px;
    box-shadow: 0 20px 50px rgba(0,0,0,0.35);
    align-items: center;
  }}
  .hero img {{
    width: 210px;
    height: 210px;
    border-radius: 16px;
    display: block;
    box-shadow: 0 10px 28px rgba(0,194,168,0.22);
  }}
  h1 {{ margin: 0 0 8px; font-size: 32px; letter-spacing: 0.02em; }}
  .sub {{ margin: 0 0 12px; color: var(--mint); font-weight: 600; font-size: 15px; }}
  .lead {{ margin: 0 0 14px; color: var(--muted); font-size: 14.5px; }}
  .hosts {{ display: flex; flex-wrap: wrap; gap: 10px; }}
  .pill {{
    background: rgba(255,255,255,0.06);
    border: 1px solid rgba(255,255,255,0.12);
    border-radius: 999px;
    padding: 5px 12px;
    font-size: 13px;
  }}
  .card {{
    margin-top: 20px;
    background: var(--card);
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 16px;
    padding: 22px;
  }}
  h2 {{
    margin: 0 0 14px;
    font-size: 18px;
    color: var(--mint);
    display: flex;
    align-items: center;
    gap: 8px;
  }}
  .corners {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 12px;
  }}
  .corner {{
    background: rgba(255,255,255,0.03);
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 12px;
    padding: 12px 14px;
  }}
  .corner .time {{ font-size: 12px; color: var(--teal); font-weight: 700; }}
  .corner .name {{ font-weight: 700; margin: 2px 0 4px; font-size: 14px; }}
  .corner .desc {{ font-size: 13px; color: var(--muted); margin: 0; }}
  .ep-title {{ font-size: 17px; font-weight: 700; margin: 0 0 6px; }}
  .ep-meta {{ font-size: 13px; color: var(--teal); margin-bottom: 10px; }}
  .ep-summary {{ margin: 0 0 12px; color: var(--muted); font-size: 14px; }}
  .audio-note {{
    background: rgba(0, 194, 168, 0.08);
    border: 1px solid rgba(0, 194, 168, 0.25);
    border-radius: 10px;
    padding: 10px 12px;
    font-size: 13px;
    color: #cceef0;
    margin-bottom: 12px;
  }}
  ul.links {{ margin: 10px 0 0; padding-left: 18px; }}
  ul.links li {{ margin-bottom: 6px; font-size: 14px; }}
  a {{ color: #7ee3ff; text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}
  .cta {{
    display: inline-block;
    border-radius: 999px;
    padding: 9px 16px;
    font-size: 13.5px;
    font-weight: 700;
    text-decoration: none !important;
  }}
  .cta.x {{ background: linear-gradient(90deg, var(--mint), var(--teal)); color: #061b14; }}
  .cta.gh {{ background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.2); color: var(--text); }}
  .pill.muted {{ color: var(--muted); opacity: 0.8; }}
  .x-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
    gap: 14px;
    margin-top: 16px;
  }}
  .x-embed {{ display: flex; justify-content: center; }}
  @media (max-width: 640px) {{
    .hero {{ grid-template-columns: 1fr; text-align: center; justify-items: center; }}
    .hosts {{ justify-content: center; }}
  }}
</style>
</head>
<body>
  <div class="wrap">
    <section class="hero">
      <img src="data:image/jpeg;base64,{cover_b64}" alt="Now Cast Japan" />
      <div>
        <h1>NOW CAST JAPAN</h1>
        <p class="sub">ServiceNow Community Radio</p>
        <p class="lead">英語の ServiceNow Community を、通勤の10分でまるっとキャッチアップ。最新リリース・AI・開発者Tips・過去の人気投稿を届ける週次日本語ポッドキャスト。</p>
        <div class="hosts">
          <span class="pill">ミナ（MC / ナビゲーター）</span>
          <span class="pill">ケン（解説 / テックエディター）</span>
          <span class="pill">毎週月曜 朝7:00・約8〜10分</span>
        </div>
      </div>
    </section>

    <section class="card">
      <h2>📡 配信先・購読リンク</h2>
      <p class="ep-summary">お好きなポッドキャストアプリや RSS リーダーから購読できます。</p>
      <div class="hosts">
        {platforms_html}
      </div>
    </section>

    <section class="card">
      <h2>📻 番組コーナー構成</h2>
      <div class="corners">
        <div class="corner">
          <div class="name">オープニング</div>
          <p class="desc">今回の注目トピックをサクッと予告</p>
        </div>
        <div class="corner">
          <div class="name">今週のNowヘッドライン</div>
          <p class="desc">最新リリース・Store更新・公式アナウンスをスピード紹介</p>
        </div>
        <div class="corner">
          <div class="name">ディープダイブ・ラボ</div>
          <p class="desc">AI・Flow Designer・ITSM/ITOM/CSM の深掘り解説</p>
        </div>
        <div class="corner">
          <div class="name">コミュニティ名作アーカイブ</div>
          <p class="desc">過去の人気投稿・不朽のベストプラクティスを発掘</p>
        </div>
        <div class="corner">
          <div class="name">イベント＆掲示板</div>
          <p class="desc">now[dev]・ウェビナー・注目スレッド・日本のSNUG情報</p>
        </div>
        <div class="corner">
          <div class="name">エンディング</div>
          <p class="desc">明日から試せる一言＆次回予告</p>
        </div>
      </div>
    </section>

    {ep_html}

    <section class="card">
      <h2>✉️ お便り・取り上げてほしい記事リクエスト</h2>
      <p class="ep-summary">感想・質問・紹介してほしい ServiceNow Community の投稿があれば、X でハッシュタグ <strong>#NowCastJP</strong> をつけて投稿するか、GitHub Issues からお気軽にお送りください！次回の番組でピックアップします。</p>
      <div class="hosts">
        <a class="cta x" href="https://x.com/intent/tweet?hashtags=NowCastJP&amp;text=%E3%80%90Now%20Cast%20Japan%E3%81%B8%E3%81%AE%E3%81%8A%E4%BE%BF%E3%82%8A%E3%80%91%0A" target="_blank" rel="noopener">Xで #NowCastJP をつけて送る</a>
        <a class="cta gh" href="https://x.com/hashtag/NowCastJP?src=hashtag_click" target="_blank" rel="noopener">#NowCastJP の投稿を見る</a>
        <a class="cta gh" href="https://github.com/mucho243/now-cast-japan/issues/new?template=listener_mail.yml" target="_blank" rel="noopener">GitHub Issues から送る</a>
      </div>
      {featured_html}
    </section>
  </div>
  {widgets_script}
</body>
</html>
"""

    DIST_INDEX.parent.mkdir(parents=True, exist_ok=True)
    DIST_INDEX.write_text(doc, encoding="utf-8")
    print(f"Built portal HTML with {len(episodes)} episode(s): {DIST_INDEX}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
