# -*- coding: utf-8 -*-
"""
从中文维基百科官方 API 同步「李志」词条（简体中文版）到 archive_site/bio.json。
仅使用 Python 标准库，无第三方依赖；抓取失败时保留原有 bio.json 并优雅退出。
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PATH = os.path.join(ROOT, "archive_site", "bio.json")
WIKI_TITLE = "李志 (歌手)"
SKIP_SECTIONS = {"参见", "注释", "参考文献", "参考资料", "外部链接", "延伸阅读", "脚注"}
CN_TZ = timezone(timedelta(hours=8))


def parse_sections(extract: str):
    text = (extract or "").replace("\r\n", "\n").strip()
    parts = re.split(r"\n*(={2,3})\s*([^=\n]+?)\s*\1\s*\n*", text)
    summary = [p.strip() for p in re.split(r"\n+", parts[0].strip()) if p.strip()]

    sections = []
    i = 1
    while i + 2 < len(parts):
        level = len(parts[i])
        heading = parts[i + 1].strip()
        body = parts[i + 2].strip()
        i += 3
        if heading in SKIP_SECTIONS:
            continue
        paras = [
            p.strip()
            for p in re.split(r"\n+", body)
            if p.strip() and not re.fullmatch(r"=+", p.strip())
        ]
        sections.append({"level": level, "heading": heading, "paragraphs": paras})

    filtered = []
    for idx, sec in enumerate(sections):
        if sec["paragraphs"]:
            filtered.append(sec)
        elif sec["level"] == 2:
            if any(nxt["paragraphs"] for nxt in _iter_children(sections, idx + 1)):
                filtered.append(sec)
    return summary, filtered


def _iter_children(sections: list, start: int):
    for nxt in sections[start:]:
        if nxt["level"] == 2:
            break
        yield nxt


def main():
    url = "https://zh.wikipedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query",
        "titles": WIKI_TITLE,
        "redirects": 1,
        "prop": "extracts|info",
        "inprop": "url",
        "explaintext": 1,
        "exsectionformat": "wiki",
        "variant": "zh-cn",
        "format": "json",
    })
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "lizhi-archive-site/1.0 (https://github.com/dddyang/lizhi-music-bot)"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"[sync_bio] Skip ({type(e).__name__}: {e}). Existing bio.json kept intact.")
        return 0

    pages = data.get("query", {}).get("pages", {})
    page = None
    for pid, p in pages.items():
        if pid != "-1" and ("南京" in (p.get("extract") or "") or "梵高" in (p.get("extract") or "")):
            page = p
            break

    if not page:
        print("[sync_bio] Matching page not found. Existing bio.json kept intact.")
        return 0

    summary, sections = parse_sections(page.get("extract") or "")
    if not summary and not sections:
        print("[sync_bio] Empty content parsed. Existing bio.json kept intact.")
        return 0

    if os.path.exists(OUT_PATH):
        try:
            with open(OUT_PATH, "r", encoding="utf-8") as f:
                old = json.load(f)
            if old.get("summary") == summary and old.get("sections") == sections:
                print("[sync_bio] Up to date (no content changes).")
                return 0
        except Exception:
            pass

    bio = {
        "title": page.get("title") or "李志",
        "source": "维基百科",
        "url": page.get("fullurl") or "https://zh.wikipedia.org/wiki/%E6%9D%8E%E5%BF%97",
        "license": "CC BY-SA 4.0",
        "updated_at": datetime.now(CN_TZ).strftime("%Y-%m-%d"),
        "summary": summary,
        "sections": sections,
    }
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(bio, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(f"[sync_bio] Updated bio.json ({len(sections)} sections).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
