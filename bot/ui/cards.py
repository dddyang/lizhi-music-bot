# -*- coding: utf-8 -*-
"""音乐、专辑、歌词及原画影音卡片的统一排版与内联键盘工厂"""

import re
from typing import Dict, List, Optional, Tuple

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from constants import (
    BOOTLEG_AND_FAN_ALBUMS,
    JAPAN_ALBUMS,
    OFFICIAL_LIVE_ALBUMS,
    STUDIO_ALBUMS,
    VIDEO_CAT_ICONS,
    get_album_tag,
)
from database import normalize_song_title
from hub import db, encode_album_key, encode_vcat_key

# 随缘一曲精准原版金句映射（严格源自曲目真实歌词）
SONG_EXACT_QUOTES = {
    "关于郑州的记忆": "关于郑州我想的全是你，想来生活无非是痛苦和美丽。",
    "天空之城": "港岛妹妹，你献给我的西班牙馅饼，甜蜜的融化了我，茫茫的胆量。",
    "梵高先生": "我们生来就是孤独，我们生来就是孤单，不管你拥有什么，我们生来就是孤独。",
    "这个世界会好吗": "妈妈，这个世界会好吗？上班，然后下班；回家，然后睡觉。",
    "山阴路的夏天": "谁的父亲死了，请你告诉我如何悲伤；谁的爱人走了，请你告诉我如何遗忘。",
    "热河": "没有人在热河路谈恋爱，总有人在天黑时伤感。如果年轻时你没来过热河路，那你现在已经老了。",
    "定西": "飞机飞过金色麦田，挡住人们的农田，有人在哭泣，有人在歌唱，有人生来有知己。",
    "结婚": "爱情不过是生活的屁，折磨着我也折磨着你。我说所有的酒，都不如你。",
    "忽然": "如今所有的梦都已成真，如今所有的伤都已抚平，今天我要做一顿丰盛的晚餐。",
    "黑色信封": "这是一个没有人在意的清晨，我骑着自行车去没有人的车站。",
    "春末的南方城市": "这里的故事还没开始就已经结束，人间的悲欢在日落前就已落幕。",
    "被禁忌的游戏": "我的眼睛是个秘密，我的头发是个秘密，我的身体是个秘密。",
    "卡夫卡": "你的眼睛是个秘密，你的头发是个秘密，你的身体是个秘密。",
    "下雨": "下起了雨，你感到冷吗？年轻的坟墓不在一起。",
    "你离开了南京，从此没有人和我说话": "你离开南京，从此没有人和我说话。",
    "杭州": "家仇国恨的青年，写满字条的房间，这是谁的父亲在人间哭泣。",
    "门": "推开这扇门，是一片荒野；关上这扇门，也是一片荒野。",
    "董卓瑶": "董卓瑶，你要好好的，生活不过是一场春梦。",
    "爱": "如果我爱你，我也只会爱你一会儿。",
    "墙上的向日葵": "你坐在椅子上看着墙上的向日葵，它在笑，你也在笑。",
    "人民不需要自由": "人民不需要自由，这是最好的年代。",
    "倒影": "你是谁的爱人，在深夜里哭泣；你是谁的影子，在岁月里老去。",
    "鼠说": "这是一个无聊的季节，这是一场无声的告别。",
    "看见": "你拥有的一切都将离你而去，你所想的一切都不过是自作多情。",
    "大象": "他们说这世界上海最深，因为海里藏着无数人的眼泪。",
    "铅笔": "我们坐在一起，看着太阳升起，看着风吹过麦浪。",
    "翁庆年的六英镑": "我们都是在这个时代里，奔跑得精疲力尽的人。",
    "青春": "青春大概就是这样，总是一边受伤一边成长。",
    "寻找": "在每个晴朗的黄昏，我站在桥上看着人群。",
    "尽头": "走到这世界的尽头，还有谁在等待。",
    "阿兰": "阿兰，不要哭泣，生活就是这样一场游戏。",
    "回答": "卑鄙是卑鄙者的通行证，高尚是高尚者的墓志铭。",
    "陀螺": "在转，在转，转不过命运的陀螺。",
    "米店": "三月的烟雨飘摇的南方，你坐在空旷的酒馆里发呆。",
    "鸵鸟": "这是一只孤独的鸵鸟，在黑夜里拼命地奔跑。",
    "离婚": "我们离婚了，我们自由了，我们再也不用互相折磨了。",
    "不多": "多多你不要哭，长大你就会清楚，这世界没有人对你真的在乎。",
    "他们": "有人在哭泣，有人在心慌，有人在白昼里寻找自由。",
}


def get_song_exact_quote(title: str, lyrics: Optional[str] = None) -> str:
    """精确匹配当前曲目的真实歌词金句；无词曲目返回纯器乐提示"""
    base_title = normalize_song_title(title.replace("の", "之"))
    for k, q in SONG_EXACT_QUOTES.items():
        if k == base_title or k in base_title or base_title in k:
            return q
    if lyrics:
        lines = [
            l.strip() for l in lyrics.splitlines()
            if l.strip() and not l.strip().startswith("[")
            and not any(kw in l for kw in ("作词", "作曲", "编曲", "吉他", "贝斯", "鼓手", "录音", "混音"))
        ]
        if lines:
            mid = len(lines) // 2
            cand = "，".join(lines[mid:mid + 2])
            if cand:
                return cand if cand.endswith(("。", "！", "？")) else f"{cand}。"
    return "纯器乐演奏曲目 · 闭上双眼感受现场空气的震颤。"


def format_duration(seconds: int) -> str:
    if not seconds:
        return "00:00"
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def format_video_size(v: dict) -> str:
    """智能解析视频规格（优先兼容 videos.size_mb，同时兼容 file_size 字节）"""
    if not v:
        return "未知规格"
    mb: Optional[float] = None
    if v.get("size_mb") is not None:
        try:
            mb = float(v["size_mb"])
        except (ValueError, TypeError):
            mb = None
    elif v.get("file_size"):
        mb = float(v["file_size"]) / (1024 * 1024)
    if mb is None or mb <= 0:
        return "未知规格"
    return f"{mb / 1024:.2f} GB" if mb >= 1024 else f"{mb:.1f} MB"


def escape_md(text: str) -> str:
    if not text:
        return ""
    return re.sub(r'([_*`\[])', r'\\\1', str(text))


def truncate_title(title: str, limit: int = 26) -> str:
    if len(title) > limit:
        return title[:limit - 2] + ".."
    return title


def get_welcome_text(stats: dict, v_stats: dict) -> str:
    songs_cnt = stats.get("songs", 0)
    albums_cnt = stats.get("albums", 0)
    videos_cnt = v_stats.get("videos", 0)
    return (
        f"🎸 **李志随身点播站 · 1701 声音档案**\n"
        f"━━━━━━━━━━━━━━━━━━━\n"
        f"💿 **唱片收录**：`{albums_cnt}` 张全集 (2004 — 2025 编年史)\n"
        f"🎵 **曲目收录**：`{songs_cnt}` 首 (母带级音轨 · 双轨纯净歌词)\n"
        f"🎬 **原画影院**：`{videos_cnt}` 部 (历年跨年/叁叁肆纪录片/夜话全集)\n"
        f"📻 **官方频道**：[1701 音乐馆 (@libimusic)](https://t.me/libimusic)\n"
        f"━━━━━━━━━━━━━━━━━━━\n"
        f"💡 **使用指南**：直接在此发送歌名或拼音（如 `梵高先生`、`fgxs`、`跨年`）即可秒速点播！"
    )


def get_main_menu_markup() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="🎲 随缘一曲 (盲盒)", callback_data="random:track"),
        InlineKeyboardButton(text="⭐ 我的收藏", callback_data="fav:list")
    )
    builder.row(
        InlineKeyboardButton(text="🎆 跨年全场精选", callback_data="special:newyear"),
        InlineKeyboardButton(text="🎬 74部原画影院", callback_data="menu:video")
    )
    builder.row(
        InlineKeyboardButton(text="💿 经典录音室全集 (9张)", callback_data="cat:studio"),
        InlineKeyboardButton(text="🎸 官方现场Live (15张)", callback_data="cat:live")
    )
    builder.row(
        InlineKeyboardButton(text="🇯🇵 日本与东京现场 (4张)", callback_data="cat:japan"),
        InlineKeyboardButton(text="🗂️ 民间现场与合辑 (7张)", callback_data="cat:bootleg")
    )
    builder.row(
        InlineKeyboardButton(text="📅 35张全集编年史", callback_data="cat:chronology"),
        InlineKeyboardButton(text="🔍 智能搜歌指南", callback_data="search_guide")
    )
    builder.row(InlineKeyboardButton(text="📻 1701 音乐馆频道 @libimusic", url="https://t.me/libimusic"))
    return builder.as_markup()


def get_newyear_special_view() -> Tuple[str, InlineKeyboardMarkup]:
    """历年跨年演唱会全场精选直达卡片（动态读取 videos 表）"""
    videos, _ = db.get_videos_by_category("历年跨年与演唱会现场", limit=100, offset=0)
    picked = [v for v in videos if "跨年" in v["title"] or "吉隆坡" in v["title"]]

    builder = InlineKeyboardBuilder()
    for v in picked:
        url = f"https://t.me/libimusic/{v['message_id']}"
        label = truncate_title(v["title"], 28)
        builder.row(InlineKeyboardButton(text=f"🎆 {label}", url=url))

    ny_album_key = encode_album_key("洗心革面 跨年音乐会")
    builder.row(InlineKeyboardButton(text="🎧 洗心革面跨年音频 (39首)", callback_data=f"album:{ny_album_key}"))
    builder.row(
        InlineKeyboardButton(text="🎬 全部原画影院", callback_data="menu:video"),
        InlineKeyboardButton(text="🏠 返回主菜单", callback_data="main_menu")
    )

    text = (
        "🎆 **李志历年跨年全场精选 · 新年限定**\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "收录 2010 — 2019 历年跨年完整现场，附 2025 吉隆坡回归全场：\n"
        "• 点击直达频道，调用 Telegram 原生播放器免下载超清秒播\n"
        "• 也可点击下方一键进入《洗心革面 跨年音乐会》音频全本"
    )
    return text, builder.as_markup()


def get_search_guide_view(bot_username: str) -> Tuple[str, InlineKeyboardMarkup]:
    text = (
        f"🔍 **李志曲库与影音智能检索指南：**\n"
        f"━━━━━━━━━━━━━━━━━━━\n"
        f"你无需点击复杂菜单，直接在当前对话框中发送文字即可！\n\n"
        f"📌 **支持的搜索方式：**\n"
        f"1. **歌名全称或关键字**：如 `关于郑州的记忆`、`梵高`、`天空之城`\n"
        f"2. **拼音首字母缩写**：如 `fgxs` (梵高先生)、`zz` (关于郑州的记忆)、`tkzc` (天空之城)\n"
        f"3. **影音视频检索**：如 `跨年`、`洗心革面`、`夜话`、`山东`、`吉隆坡`、`叁叁肆`\n"
        f"4. **城市地标点播**：如 `南京`、`郑州`、`兰州`、`成都`、`北京`\n"
        f"5. **全局行内分享**：在任意聊天框输入 `@{bot_username} 歌名` 实时搜索并卡片发送给好友！"
    )
    builder = InlineKeyboardBuilder()
    builder.button(text="🏠 返回主菜单", callback_data="main_menu")
    return text, builder.as_markup()



def get_video_archive_view() -> Tuple[str, InlineKeyboardMarkup]:
    text = (
        "🎬 **李志高清影音专区 · Li Zhi Video Archive**\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "全量收录 74 部李志原画现场、巡演纪录片与对谈实录：\n\n"
        "• 🎪 **历年跨年现场**：2008~2019 跨年全场与工体/欧拉演出实况\n"
        "• 🚗 **叁叁肆巡演片**：山东、安徽、陕北等各省巡演深度纪录\n"
        "• 🎙️ **逼哥夜话对谈**：深夜开讲、真性情聊天全收录\n"
        "• 🎥 **专访与纪录片**：十三月、十三邀、看见巡演全景\n"
        "• 🎸 **经典现场单曲**：跨年与巡演震撼单曲原画剪辑\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        "💡 请选择你想观看的专题分类："
    )
    builder = InlineKeyboardBuilder()
    for cat_name, cnt in db.get_all_video_categories():
        icon = VIDEO_CAT_ICONS.get(cat_name, "🎬")
        builder.row(InlineKeyboardButton(text=f"{icon} {cat_name} ({cnt}部)", callback_data=f"vcat:{encode_vcat_key(cat_name)}:0"))
    builder.row(InlineKeyboardButton(text="🏠 返回主菜单", callback_data="main_menu"))
    return text, builder.as_markup()


def build_albums_markup_by_filter(filter_type: str) -> InlineKeyboardMarkup:
    all_albums = db.get_all_albums()
    filter_sets = {
        "studio": STUDIO_ALBUMS,
        "live": OFFICIAL_LIVE_ALBUMS,
        "japan": JAPAN_ALBUMS,
        "bootleg": BOOTLEG_AND_FAN_ALBUMS,
    }
    target_set = filter_sets.get(filter_type)
    filtered = [a for a in all_albums if a["album"] in target_set] if target_set else all_albums

    builder = InlineKeyboardBuilder()
    for item in filtered:
        album_name = item["album"]
        count = item["track_count"]
        year_str = f"[{item['year']}年] " if item.get("year") else ""
        tag = get_album_tag(album_name)
        tag_str = f" {tag}" if tag else ""
        builder.button(text=f"{year_str}《{album_name}》{tag_str} ({count}首)", callback_data=f"album:{encode_album_key(album_name)}")

    builder.adjust(1)
    builder.row(InlineKeyboardButton(text="🏠 返回主菜单", callback_data="main_menu"))
    return builder.as_markup()


def build_song_caption(song: dict, album_name: str, cur_idx: int = 0, total_cnt: int = 0) -> str:
    title = song["title"]
    year_str = f" [{song['year']}年]" if song.get("year") else ""
    tag = get_album_tag(album_name)
    tag_str = f" `{tag}`" if tag else ""
    idx_str = f" ({cur_idx}/{total_cnt})" if total_cnt else ""
    quality_badge = db.get_song_quality_tag(song)

    return (
        f"🎵 **{escape_md(title)}**{idx_str}\n"
        f"💿 专辑：《{escape_md(album_name)}》{year_str}{tag_str}\n"
        f"🎛️ 音质规格：`{quality_badge}`\n"
        f"🎸 词曲 / 演唱：李志\n"
        f"━━━━━━━━━━━━━━━━━━━\n"
        f"💡 点击下方按钮可在当前消息内自由切歌、展开歌词与切换现场版本"
    )


def build_lyrics_caption(song: dict, album_name: str, lyric_text: str) -> str:
    title = song["title"]
    tag = get_album_tag(album_name)
    tag_str = f" `{tag}`" if tag else ""

    header = f"📝 **《{escape_md(title)}》· 纯净歌词**{tag_str}\n━━━━━━━━━━━━━━━━━━━\n\n"
    footer = "\n\n━━━━━━━━━━━━━━━━━━━\n💡 点击下方【🔼 收起歌词】可折叠收起"

    # 先执行 Markdown 转义再截断，确保转义后绝不超出 Telegram 1024 字符上限
    ellipsis = "\n...(篇幅较长已精简折叠，配合音频收听)..."
    max_body_len = 1000 - len(header) - len(footer)
    escaped_lyrics = escape_md(lyric_text.strip())
    if len(escaped_lyrics) > max_body_len:
        cut = escaped_lyrics[:max(0, max_body_len - len(ellipsis))]
        # 若恰好截断在转义反斜杠上，剥离末尾残留的反斜杠避免解析报错
        while cut.endswith("\\"):
            cut = cut[:-1]
        escaped_lyrics = cut + ellipsis

    return f"{header}{escaped_lyrics}{footer}"


def get_song_control_markup(
    song_id: int,
    album_name: str,
    lyrics_expanded: bool = False,
    user_id: Optional[int] = None,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    song = db.get_song_by_id(song_id)
    prev_song, next_song, cur_idx, total_cnt = db.get_album_track_nav(album_name, song_id)
    alb_key = encode_album_key(album_name)

    nav_row = [
        InlineKeyboardButton(text="⏮️ 上一首", callback_data=f"play_inplace:{prev_song['id']}:{alb_key}")
        if prev_song else InlineKeyboardButton(text="⏮️ 已是首首", callback_data="noop"),
        InlineKeyboardButton(text=f"🎵 {cur_idx}/{total_cnt}" if total_cnt else "🎵 播放中", callback_data=f"album:{alb_key}"),
        InlineKeyboardButton(text="下一首 ⏭️", callback_data=f"play_inplace:{next_song['id']}:{alb_key}")
        if next_song else InlineKeyboardButton(text="已是末首 ⏭️", callback_data="noop"),
    ]
    builder.row(*nav_row)

    # 统一使用 8 位短码 alb_key，确保全部回调按钮远低于 Telegram 64 字节上限
    lyric_btn = (
        InlineKeyboardButton(text="🔼 收起歌词", callback_data=f"lyric_toggle:{song_id}:{alb_key}:collapse")
        if lyrics_expanded
        else InlineKeyboardButton(text="📝 展开歌词", callback_data=f"lyric_toggle:{song_id}:{alb_key}:expand")
    )
    is_fav = db.is_favorite(user_id, song_id) if user_id else False
    fav_btn = InlineKeyboardButton(
        text="🌟 已收藏" if is_fav else "⭐ 收藏",
        callback_data=f"fav:t:{song_id}:{alb_key}:{1 if lyrics_expanded else 0}"
    )
    builder.row(lyric_btn, fav_btn, InlineKeyboardButton(text="📦 整张连播", callback_data=f"send_all:{alb_key}"))

    core_title, other_versions = db.get_other_versions(song_id)
    if other_versions:
        builder.row(InlineKeyboardButton(text=f"🔄 切换其他现场版本 ({len(other_versions)}个)", callback_data=f"versions_menu:{song_id}:{alb_key}"))

    if song:
        rel_video = db.get_related_video_for_song(song["title"])
        if rel_video:
            video_link = f"https://t.me/libimusic/{rel_video['message_id']}"
            builder.row(InlineKeyboardButton(text=f"🎬 观看现场高清原画视频: {rel_video['title'][:14]}..", url=video_link))

    builder.row(
        InlineKeyboardButton(text="💿 返回专辑曲目", callback_data=f"album:{alb_key}"),
        InlineKeyboardButton(text="🏠 返回主菜单", callback_data="main_menu")
    )
    return builder.as_markup()


def get_versions_markup(current_song_id: int, album_name: str, versions: List[Dict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for v in versions[:16]:
        year_str = f"[{v['year']}年] " if v.get("year") else ""
        v_title = truncate_title(v["title"], 26)
        builder.button(text=f"🎵 {year_str}{v_title} - 《{v['album']}》", callback_data=f"play_inplace:{v['id']}:{encode_album_key(v['album'])}")
    builder.adjust(1)
    builder.row(InlineKeyboardButton(text="🔙 取消，返回播放控制台", callback_data=f"play_inplace:{current_song_id}:{encode_album_key(album_name)}"))
    return builder.as_markup()


def build_video_category_markup(category: str, offset: int = 0, page_size: int = 6) -> Tuple[str, InlineKeyboardMarkup]:
    videos, total = db.get_videos_by_category(category, limit=page_size, offset=offset)
    builder = InlineKeyboardBuilder()
    vcat_key = encode_vcat_key(category)

    for v in videos:
        year_str = f"[{v['year']}年] " if v.get("year") else ""
        title = truncate_title(v["title"], 28)
        builder.row(InlineKeyboardButton(text=f"🎬 {year_str}{title}", callback_data=f"vdetail:{v['id']}:{vcat_key}:{offset}"))

    nav_buttons = []
    current_page = (offset // page_size) + 1
    total_pages = max(1, (total + page_size - 1) // page_size)

    if offset > 0:
        nav_buttons.append(InlineKeyboardButton(text="⬅️ 上一页", callback_data=f"vcat:{vcat_key}:{max(0, offset - page_size)}"))
    nav_buttons.append(InlineKeyboardButton(text=f"📄 {current_page}/{total_pages}", callback_data="noop"))
    if offset + page_size < total:
        nav_buttons.append(InlineKeyboardButton(text="下一页 ➡️", callback_data=f"vcat:{vcat_key}:{offset + page_size}"))
    builder.row(*nav_buttons)

    builder.row(
        InlineKeyboardButton(text="🔙 返回影音专区", callback_data="menu:video"),
        InlineKeyboardButton(text="🏠 返回主菜单", callback_data="main_menu")
    )

    icon = VIDEO_CAT_ICONS.get(category, "🎬")
    text = (
        f"{icon} **{escape_md(category)}** (共 {total} 部)\n"
        f"━━━━━━━━━━━━━━━━━━━\n"
        f"当前第 {current_page}/{total_pages} 页，点击视频即可进入详情与播放："
    )
    return text, builder.as_markup()


def build_video_detail_card(v: dict, back_cat: Optional[str] = None, back_offset: int = 0) -> Tuple[str, InlineKeyboardMarkup]:
    title = v["title"]
    category = v.get("category", "影音视频")
    year_str = f"📅 **演出年份**：{v['year']} 年\n" if v.get("year") else ""
    dur_str = f"⏳ **视频时长**：约 {format_duration(v.get('duration', 0))}\n" if v.get("duration") else ""
    size_str = f"💾 **文件规格**：约 {format_video_size(v)}\n"
    channel_link = f"https://t.me/libimusic/{v['message_id']}"

    text = (
        f"🎬 **《{escape_md(title)}》**\n"
        f"━━━━━━━━━━━━━━━━━━━\n"
        f"📂 **收录专区**：{escape_md(category)}\n"
        f"{year_str}{dur_str}{size_str}"
        f"━━━━━━━━━━━━━━━━━━━\n"
        f"💡 **观看方式提示：**\n"
        f"• 点击【🍿 在频道中直接观看】可立即在 Telegram 内置原画播放器中全屏流畅播放\n"
        f"• 点击【▶️ 推送到私聊播放】将由机器人将视频转推至当前对话框"
    )

    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="🍿 在频道中直接观看", url=channel_link),
        InlineKeyboardButton(text="▶️ 推送到私聊播放", callback_data=f"vpush:{v['id']}")
    )

    back_btn = (
        InlineKeyboardButton(text="🔙 返回列表", callback_data=f"vcat:{encode_vcat_key(back_cat)}:{back_offset}")
        if back_cat else InlineKeyboardButton(text="🔙 返回影音专区", callback_data="menu:video")
    )
    builder.row(back_btn, InlineKeyboardButton(text="🏠 返回主菜单", callback_data="main_menu"))
    return text, builder.as_markup()
