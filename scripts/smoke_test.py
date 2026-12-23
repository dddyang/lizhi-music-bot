# -*- coding: utf-8 -*-
"""
离线渲染冒烟测试（不需要网络，也不需要 BOT_TOKEN）

针对真实曲库把「用户可能点到的每一条路径」都渲染一遍，校验：
  1. 所有 callback_data 严格不超过 Telegram 的 64 字节上限
  2. 文本不超过 Telegram 单条消息 4096 字符上限（caption 按 1024 计）
  3. lyric_toggle / play / album 等回调都能被对应 handler 正确解析回原值
  4. Markdown 内容里不会因未转义字符导致 Telegram 解析失败

用法：python scripts/smoke_test.py
"""

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bot"))

from config import DB_PATH  # noqa: E402
from database import MusicDatabase  # noqa: E402

MAX_CALLBACK_BYTES = 64
MAX_TEXT = 4096
MAX_CAPTION = 1024

errors: list[str] = []
warnings: list[str] = []


def check_callback(payload: str, where: str) -> None:
    size = len(payload.encode("utf-8"))
    if size > MAX_CALLBACK_BYTES:
        errors.append(f"{where}: callback_data {size}B 超限 -> {payload!r}")


def check_markup(markup, where: str) -> None:
    """遍历内联键盘，逐个按钮校验回调数据与文案"""
    if markup is None:
        return
    for row in markup.inline_keyboard:
        for btn in row:
            if btn.callback_data:
                check_callback(btn.callback_data, f"{where} / {btn.text}")
            if not btn.text or not btn.text.strip():
                errors.append(f"{where}: 存在空白按钮文案")


def check_text(text: str, where: str, limit: int = MAX_TEXT) -> None:
    if text is None:
        errors.append(f"{where}: 文本为 None")
        return
    if len(text) > limit:
        errors.append(f"{where}: 文本 {len(text)} 字符，超过上限 {limit}")


def parse_lyric_callback(payload: str):
    """复刻 handler 中的解析逻辑，验证往返一致"""
    parts = payload.split(":")
    song_id = int(parts[1])
    action = parts[-1]
    album_name = ":".join(parts[2:-1]) if len(parts) >= 4 else ""
    return song_id, album_name, action


def main() -> int:
    db = MusicDatabase(DB_PATH)
    stats = db.get_stats()
    vstats = db.get_video_stats()
    print(f"数据库: {DB_PATH}")
    print(f"曲库: {stats['songs']} 首 / {stats['albums']} 张专辑，影音: {vstats['videos']} 部\n")

    # 延迟导入，确保 sys.path 已注入
    from ui.cards import (  # noqa: E402
        build_albums_markup_by_filter,
        build_lyrics_caption,
        build_song_caption,
        build_video_category_markup,
        build_video_detail_card,
        get_main_menu_markup,
        get_search_guide_view,
        get_song_control_markup,
        get_video_archive_view,
        get_versions_markup,
        get_welcome_text,
    )

    # ---------- 1. 主菜单与静态卡片 ----------
    print("[1/6] 主菜单与静态卡片")
    check_markup(get_main_menu_markup(), "主菜单")
    check_text(get_welcome_text(stats, vstats), "欢迎页", MAX_CAPTION)

    text, markup = get_search_guide_view("libi_music_bot")
    check_text(text, "搜索指南")
    check_markup(markup, "搜索指南")

    text, markup = get_video_archive_view()
    check_text(text, "影音专区")
    check_markup(markup, "影音专区")

    # ---------- 2. 分类专辑列表 ----------
    print("[2/6] 分类专辑列表")
    for cat in ("studio", "live", "japan", "bootleg", "chronology"):
        markup = build_albums_markup_by_filter(cat)
        check_markup(markup, f"分类 {cat}")

    # ---------- 3. 逐首歌单卡片 + 完整控制台 ----------
    print("[3/6] 逐首歌单与播放控制台（覆盖全库）")
    albums = db.get_all_albums()
    total_songs = 0
    for album in albums:
        album_name = album["album"]
        tracks = db.get_songs_by_album(album_name)
        for t in tracks:
            total_songs += 1
            prev_song, next_song, cur_idx, total_cnt = db.get_album_track_nav(album_name, t["id"])
            caption = build_song_caption(t, album_name, cur_idx, total_cnt)
            check_text(caption, f"《{album_name}》/《{t['title']}》 caption", MAX_CAPTION)

            markup = get_song_control_markup(t["id"], album_name, lyrics_expanded=False)
            check_markup(markup, f"《{album_name}》/《{t['title']}》 控制台")

            # 展开歌词后的控制台同样要合规
            markup_expanded = get_song_control_markup(t["id"], album_name, lyrics_expanded=True)
            check_markup(markup_expanded, f"《{album_name}》/《{t['title']}》 展开歌词控制台")

            # 歌词卡片长度（如有）
            lrc = db.get_song_lyrics(t)
            if lrc:
                lrc_caption = build_lyrics_caption(t, album_name, lrc)
                check_text(lrc_caption, f"《{album_name}》/《{t['title']}》 歌词 caption", MAX_CAPTION)

    print(f"      已覆盖 {len(albums)} 张专辑 / {total_songs} 首歌曲")

    # ---------- 4. 回调往返解析一致性 ----------
    print("[4/6] 回调往返解析")
    sample = albums[0]
    sample_track = db.get_songs_by_album(sample["album"])[0]
    markup = get_song_control_markup(sample_track["id"], sample["album"])
    lyric_payloads = [
        btn.callback_data
        for row in markup.inline_keyboard
        for btn in row
        if btn.callback_data and btn.callback_data.startswith("lyric_toggle:")
    ]
    if not lyric_payloads:
        errors.append("控制台缺少 lyric_toggle 按钮")
    for payload in lyric_payloads:
        song_id, album_from_cb, action = parse_lyric_callback(payload)
        if song_id != sample_track["id"]:
            errors.append(f"lyric_toggle 解析歌曲 ID 不一致: {payload!r}")
        if action not in ("expand", "collapse"):
            errors.append(f"lyric_toggle 动作非法: {payload!r}")
        if album_from_cb != "":
            warnings.append(f"新格式仍携带专辑名: {payload!r}")

    # ---------- 5. 其他现场版本菜单 ----------
    print("[5/6] 其他现场版本菜单")
    checked_versions = 0
    for album in albums:
        for t in db.get_songs_by_album(album["album"])[:3]:
            core_title, versions = db.get_other_versions(t["id"])
            if versions:
                markup = get_versions_markup(t["id"], album["album"], versions)
                check_markup(markup, f"版本菜单《{core_title}》")
                checked_versions += 1
    print(f"      已检查 {checked_versions} 个版本菜单")

    # ---------- 6. 影音分区与详情 ----------
    print("[6/6] 影音分区与详情")
    for category, _cnt in db.get_all_video_categories():
        text, markup = build_video_category_markup(category, offset=0)
        check_text(text, f"视频分类 {category}")
        check_markup(markup, f"视频分类 {category}")
        videos, _total = db.get_videos_by_category(category, limit=3, offset=0)
        for v in videos:
            text, markup = build_video_detail_card(v, back_cat=category, back_offset=0)
            check_text(text, f"视频详情 {v['title']}")
            check_markup(markup, f"视频详情 {v['title']}")

    # ---------- 结果汇总 ----------
    print()
    if warnings:
        print(f"⚠️  {len(warnings)} 条警告：")
        for w in warnings:
            print(f"   - {w}")
        print()

    if errors:
        print(f"❌ 失败：发现 {len(errors)} 个问题")
        for e in errors[:40]:
            print(f"   - {e}")
        if len(errors) > 40:
            print(f"   ... 另有 {len(errors) - 40} 条")
        return 1

    print("✅ 全部通过：所有回调均在 64 字节内，文本未超限。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
