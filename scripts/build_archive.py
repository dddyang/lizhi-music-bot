# -*- coding: utf-8 -*-
"""
从 bot/music.db 导出公开、脱敏的静态数据到 archive_site/data.js
仅包含曲目、专辑、年份、歌词、视频及 Telegram 频道公开消息直链。
绝不导出任何用户隐私、会话、收藏或播放统计数据。
"""
import json
import os
import re
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(ROOT, "bot", "music.db")
OUT_DIR = os.path.join(ROOT, "archive_site")
OUT_DATA = os.path.join(OUT_DIR, "data.js")
CHANNEL_USER = "libimusic"

sys.path.insert(0, os.path.join(ROOT, "bot"))
from constants import (  # noqa: E402
    STUDIO_ALBUMS,
    OFFICIAL_LIVE_ALBUMS,
    JAPAN_ALBUMS,
    BOOTLEG_AND_FAN_ALBUMS,
    UNOFFICIAL_ALBUM_TAGS,
)


def classify_album(album: str) -> str:
    if album in STUDIO_ALBUMS:
        return "studio"
    if album in OFFICIAL_LIVE_ALBUMS:
        return "live"
    if album in JAPAN_ALBUMS:
        return "japan"
    if album in BOOTLEG_AND_FAN_ALBUMS:
        return "bootleg"
    return "other"


def norm_title(title: str) -> str:
    """去除括号内的现场/版本后缀，用于聚合同一首歌的不同版本。"""
    t = re.sub(r"[\(（\[【].*?[\)）\]】]", "", title or "").strip()
    t = re.sub(r"\s+", " ", t)
    return t or (title or "").strip()


def clean_lyrics(text: str) -> str:
    if not text:
        return ""
    lines = [ln.strip() for ln in text.replace("\r\n", "\n").split("\n")]
    # 去掉首尾空行，压缩连续空行
    out = []
    for ln in lines:
        if not ln:
            if out and out[-1] != "":
                out.append("")
        else:
            out.append(ln)
    while out and out[-1] == "":
        out.pop()
    return "\n".join(out)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    songs = []
    albums_map = {}

    for r in cur.execute(
        "SELECT id, title, album, year, duration, message_id, lyrics, pinyin "
        "FROM songs ORDER BY year ASC, album ASC, id ASC"
    ).fetchall():
        album = r["album"] or "未归类"
        year = int(r["year"] or 0)
        cat = classify_album(album)
        lyrics = clean_lyrics(r["lyrics"] or "")
        mid = int(r["message_id"] or 0)

        songs.append({
            "id": r["id"],
            "t": r["title"] or "",
            "nt": norm_title(r["title"] or ""),
            "al": album,
            "y": year,
            "d": int(r["duration"] or 0),
            "mid": mid,
            "cat": cat,
            "p": (r["pinyin"] or "").strip(),
            "ly": lyrics,
        })

        if album not in albums_map:
            tag_info = UNOFFICIAL_ALBUM_TAGS.get(album, {})
            desc = (tag_info.get("desc") or "").replace("**", "").replace("`", "").strip()
            albums_map[album] = {
                "name": album,
                "year": year,
                "cat": cat,
                "tag": tag_info.get("tag", ""),
                "desc": desc,
                "count": 0,
            }
        albums_map[album]["count"] += 1

    albums = sorted(albums_map.values(), key=lambda x: (x["year"] or 9999, x["name"]))

    videos = []
    for r in cur.execute(
        "SELECT id, title, category, year, duration_str, size_mb, link, message_id "
        "FROM videos ORDER BY CASE WHEN year = 0 THEN 9999 ELSE year END ASC, id ASC"
    ).fetchall():
        link = r["link"] or ""
        if not link and r["message_id"]:
            link = f"https://t.me/{CHANNEL_USER}/{r['message_id']}"
        videos.append({
            "id": r["id"],
            "t": r["title"] or "",
            "c": r["category"] or "其他",
            "y": int(r["year"] or 0),
            "ds": r["duration_str"] or "",
            "mb": round(float(r["size_mb"] or 0), 1),
            "lk": link,
        })

    conn.close()

    payload = {
        "channel": CHANNEL_USER,
        "bot": "libi_music_bot",
        "stats": {
            "albums": len(albums),
            "songs": len(songs),
            "videos": len(videos),
            "lyrics": sum(1 for s in songs if s["ly"]),
        },
        "albums": albums,
        "songs": songs,
        "videos": videos,
    }

    js_text = "window.ARCHIVE_DATA = " + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n"
    with open(OUT_DATA, "w", encoding="utf-8") as f:
        f.write(js_text)

    size_kb = os.path.getsize(OUT_DATA) / 1024
    print(f"Exported {OUT_DATA} ({size_kb:.1f} KB)")
    print(f"Stats: {payload['stats']}")


if __name__ == "__main__":
    main()
