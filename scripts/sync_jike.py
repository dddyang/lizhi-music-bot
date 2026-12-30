# -*- coding: utf-8 -*-
"""
从 RSSHub / RSS 订阅源同步即刻公开动态到 archive_site/updates.json，
并可选将新增动态（含单图/多图相册）自动推送到 Telegram 频道。
仅使用 Python 标准库，无第三方依赖；抓取失败时保留原有数据并优雅退出。

环境变量（推荐在 GitHub Secrets 中配置）：
  JIKE_RSS_URL:  RSS/Atom 源地址
  TG_BOT_TOKEN:  Telegram Bot Token（可选，配置后开启频道自动推送）
  TG_CHANNEL_ID: Telegram 频道 ID 或 @username（如 @libimusic）
"""
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PATH = os.path.join(ROOT, "archive_site", "updates.json")
DEFAULT_PROFILE = "https://m.okjike.com/users/5284BC48-B604-455B-A52B-BC148AAFE9F4"
DEFAULT_RSS = "https://rsshub-jike-jjzifap4ma-ue.a.run.app/jike/user/5284BC48-B604-455B-A52B-BC148AAFE9F4"
MAX_TEXT_LEN = 3000
MAX_ITEMS = 2000
CN_TZ = timezone(timedelta(hours=8))


def strip_html(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"</p\s*>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    lines = [ln.strip() for ln in text.splitlines()]
    out = []
    for ln in lines:
        if ln:
            out.append(ln)
        elif out and out[-1] != "":
            out.append("")
    return "\n".join(out).strip()


def fmt_beijing(date_str: str) -> str:
    if not date_str:
        return ""
    s = date_str.strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}", s):
        return s[:16]
    try:
        dt = parsedate_to_datetime(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(CN_TZ).strftime("%Y-%m-%d %H:%M")
    except Exception:
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(CN_TZ).strftime("%Y-%m-%d %H:%M")
        except Exception:
            return s


def extract_images(raw_html: str) -> list:
    if not raw_html:
        return []
    return re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', raw_html, flags=re.I)[:9]


def parse_feed(xml_bytes: bytes) -> list:
    root = ET.fromstring(xml_bytes)
    items = []

    channel = root.find("channel")
    if channel is not None:
        for el in channel.findall("item"):
            link = (el.findtext("link") or "").strip()
            guid = (el.findtext("guid") or link).strip()
            desc = el.findtext("description") or ""
            pub = (el.findtext("pubDate") or "").strip()
            title = strip_html(el.findtext("title") or "")
            text = strip_html(desc) or title
            if not text and not link:
                continue
            items.append({
                "id": guid or link,
                "date": fmt_beijing(pub),
                "text": text[:MAX_TEXT_LEN],
                "images": extract_images(desc),
                "link": link or DEFAULT_PROFILE,
            })
        return items

    ns = {"a": "http://www.w3.org/2005/Atom"}
    for el in root.findall("a:entry", ns):
        entry_id = (el.findtext("a:id", "", ns) or "").strip()
        link_el = el.find("a:link", ns)
        link = link_el.attrib.get("href", "").strip() if link_el is not None else ""
        content = el.findtext("a:content", "", ns) or el.findtext("a:summary", "", ns)
        pub = (el.findtext("a:published", "", ns) or el.findtext("a:updated", "", ns) or "").strip()
        title = strip_html(el.findtext("a:title", "", ns) or "")
        text = strip_html(content) or title
        if not text and not link:
            continue
        items.append({
            "id": entry_id or link,
            "date": fmt_beijing(pub),
            "text": text[:MAX_TEXT_LEN],
            "images": extract_images(content),
            "link": link or DEFAULT_PROFILE,
        })
    return items


def load_existing() -> dict:
    if os.path.exists(OUT_PATH):
        try:
            with open(OUT_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and isinstance(data.get("items"), list):
                    return data
        except Exception:
            pass
    return {"source": "jike", "profile_url": DEFAULT_PROFILE, "updated_at": "", "items": []}


def tg_api(token: str, method: str, payload: dict) -> bool:
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status == 200
    except urllib.error.HTTPError as e:
        err = e.read().decode("utf-8", errors="replace")[:300]
        print(f"[tg_push] {method} HTTP {e.code}: {err}")
        return False
    except Exception as e:
        print(f"[tg_push] {method} error: {type(e).__name__}: {e}")
        return False


def build_tg_caption(item: dict, limit: int = 1000) -> str:
    header = "📢 即刻动态更新\n\n"
    footer = f"\n\n🔗 查看原文：{item.get('link') or DEFAULT_PROFILE}"
    body = (item.get("text") or "").strip()
    max_body = max(50, limit - len(header) - len(footer) - 2)
    if len(body) > max_body:
        body = body[:max_body].rstrip() + "…"
    return f"{header}{body}{footer}"


def push_item_to_tg(token: str, chat_id: str, item: dict) -> bool:
    imgs = [u for u in (item.get("images") or []) if isinstance(u, str) and u.startswith("http")]
    if len(imgs) == 1:
        ok = tg_api(token, "sendPhoto", {
            "chat_id": chat_id,
            "photo": imgs[0],
            "caption": build_tg_caption(item, limit=1024),
        })
        if ok:
            return True
    elif len(imgs) >= 2:
        media = []
        for idx, img_url in enumerate(imgs[:10]):
            entry = {"type": "photo", "media": img_url}
            if idx == 0:
                entry["caption"] = build_tg_caption(item, limit=1024)
            media.append(entry)
        ok = tg_api(token, "sendMediaGroup", {
            "chat_id": chat_id,
            "media": media,
        })
        if ok:
            return True

    # 无图或图片链接拉取失败时，降级发送纯文字 + 原文链接
    return tg_api(token, "sendMessage", {
        "chat_id": chat_id,
        "text": build_tg_caption(item, limit=3800),
        "disable_web_page_preview": False,
    })


def main():
    rss_url = (os.environ.get("JIKE_RSS_URL") or DEFAULT_RSS).strip()
    print(f"[sync_jike] Fetching: {rss_url}")
    req = urllib.request.Request(
        rss_url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; lizhi-archive-sync/1.0)",
            "Accept": "application/rss+xml,application/atom+xml,application/xml,text/xml,*/*",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as e:
        print(f"[sync_jike] Skip (HTTP {e.code} {e.reason}). Existing updates.json kept intact.")
        return 0
    except Exception as e:
        print(f"[sync_jike] Skip ({type(e).__name__}: {e}). Existing updates.json kept intact.")
        return 0

    try:
        fetched = parse_feed(raw)
    except Exception as e:
        print(f"[sync_jike] Skip (XML parse error: {e}). Existing updates.json kept intact.")
        return 0

    if not fetched:
        print("[sync_jike] No items parsed. Existing updates.json kept intact.")
        return 0

    existing = load_existing()
    seen = {it.get("id") for it in existing.get("items", []) if it.get("id")}
    new_items = [it for it in fetched if it.get("id") not in seen]

    # 也检查已有条目是否有之前被截断的短文本（仅补全，不重复推送）
    existing_map = {it.get("id"): it for it in existing.get("items", []) if it.get("id")}
    updated_existing = False
    for it in fetched:
        old = existing_map.get(it["id"])
        if old and len(it["text"]) > len(old.get("text") or ""):
            old["text"] = it["text"]
            old["images"] = it["images"]
            updated_existing = True

    if not new_items and not updated_existing:
        print(f"[sync_jike] Up to date ({len(fetched)} items checked, 0 new).")
        return 0

    # 按旧到新顺序推送真正新增的动态到 Telegram 频道
    tg_token = (os.environ.get("TG_BOT_TOKEN") or "").strip()
    tg_channel = (os.environ.get("TG_CHANNEL_ID") or "").strip()
    if new_items and tg_token and tg_channel:
        pushed = 0
        for item in reversed(new_items):
            if push_item_to_tg(tg_token, tg_channel, item):
                pushed += 1
        print(f"[tg_push] Pushed {pushed}/{len(new_items)} new item(s) to {tg_channel}.")

    merged = (new_items + existing.get("items", []))[:MAX_ITEMS]
    existing["profile_url"] = os.environ.get("JIKE_PROFILE_URL") or existing.get("profile_url") or DEFAULT_PROFILE
    existing["updated_at"] = datetime.now(CN_TZ).strftime("%Y-%m-%d %H:%M")
    existing["items"] = merged

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(existing, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(f"[sync_jike] Added {len(new_items)} new item(s). Total saved: {len(merged)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
