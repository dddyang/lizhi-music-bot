# -*- coding: utf-8 -*-
"""全局单一消息总线引擎、数据库实例与用户持久化会话管理"""

import hashlib
import logging
import re
from pathlib import Path
from typing import Dict, Optional

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import CallbackQuery, FSInputFile, InlineKeyboardMarkup, Message

from config import DB_PATH
from database import MusicDatabase

logger = logging.getLogger("LiZhiMusicBot.Hub")

# 全局唯一数据库实例与资源路径
db = MusicDatabase(DB_PATH)
ASSETS_DIR = Path(__file__).resolve().parent / "assets"
WELCOME_BANNER = ASSETS_DIR / "welcome_banner.jpg"

# 双层架构会话状态（内存级极速命中 + SQLite 持久化兜底）
USER_ACTIVE_HUB: Dict[int, int] = {}      # user_id -> 当前唯一常驻控制台消息 ID
USER_LAST_CAT: Dict[int, str] = {}        # user_id -> 最后浏览的专辑分类
SEND_ALL_COOLDOWN: Dict[int, float] = {}  # user_id -> 连续点播防刷冷却时间戳
_WELCOME_BANNER_FILE_ID: Optional[str] = None  # 缓存欢迎大图 file_id，免重复读盘上传 790KB 图片

# 短码双向映射（解决长专辑名/视频分类导致 Telegram callback_data 超出 64 字节上限）
_KEY_TO_NAME: Dict[str, str] = {}
_NAME_TO_KEY: Dict[str, str] = {}
_HEX8_RE = re.compile(r"^[0-9a-f]{8}$")


def _refresh_short_key_cache() -> None:
    """从曲库与影音库加载全部专辑名和视频分类，刷新确定性 8 位短码映射"""
    try:
        for item in db.get_all_albums():
            alb = item.get("album")
            if alb and alb not in _NAME_TO_KEY:
                encode_short_key(alb)
        for cat_name, _ in db.get_all_video_categories():
            if cat_name and cat_name not in _NAME_TO_KEY:
                encode_short_key(cat_name)
    except Exception as e:
        logger.warning(f"刷新短码映射失败: {e}")


def encode_short_key(name: str) -> str:
    """将任意长度名称编码为 8 位十六进制确定性短码"""
    if not name:
        return ""
    cached = _NAME_TO_KEY.get(name)
    if cached:
        return cached
    digest = hashlib.md5(name.encode("utf-8")).hexdigest()[:8]
    while digest in _KEY_TO_NAME and _KEY_TO_NAME[digest] != name:
        digest = hashlib.md5((name + "_" + digest).encode("utf-8")).hexdigest()[:8]
    _KEY_TO_NAME[digest] = name
    _NAME_TO_KEY[name] = digest
    return digest


def decode_short_key(token: str) -> str:
    """将短码还原为完整名称；若未命中则返回原值，完美兼容历史明文老按钮"""
    if not token:
        return ""
    if token in _KEY_TO_NAME:
        return _KEY_TO_NAME[token]
    if _HEX8_RE.match(token):
        _refresh_short_key_cache()
        return _KEY_TO_NAME.get(token, token)
    return token


# 语义化别名（保持清晰可读与向后兼容）
encode_album_key = encode_short_key
decode_album_key = decode_short_key
encode_vcat_key = encode_short_key
decode_vcat_key = decode_short_key


def get_active_hub_mid(user_id: int) -> Optional[int]:
    """获取用户常驻消息 ID（优先内存缓存，未命中查 SQLite 持久化）"""
    if user_id in USER_ACTIVE_HUB:
        return USER_ACTIVE_HUB[user_id]
    try:
        sess = db.get_user_session(user_id)
        if sess and sess.get("message_id"):
            mid = sess["message_id"]
            USER_ACTIVE_HUB[user_id] = mid
            return mid
    except Exception as e:
        logger.warning(f"获取持久化会话失败 (user={user_id}): {e}")
    return None


def set_active_hub_mid(user_id: int, chat_id: int, message_id: int, last_cat: Optional[str] = None):
    """同步更新内存缓存与 SQLite 持久化会话"""
    USER_ACTIVE_HUB[user_id] = message_id
    if last_cat:
        USER_LAST_CAT[user_id] = last_cat
    try:
        db.set_user_session(user_id, chat_id, message_id, last_cat)
    except Exception as e:
        logger.warning(f"持久化保存会话失败 (user={user_id}): {e}")


def get_user_last_cat(user_id: int) -> str:
    """获取用户最后浏览的唱片分类"""
    if user_id in USER_LAST_CAT:
        return USER_LAST_CAT[user_id]
    try:
        sess = db.get_user_session(user_id)
        if sess and sess.get("last_category"):
            cat = sess["last_category"]
            USER_LAST_CAT[user_id] = cat
            return cat
    except Exception as e:
        logger.warning(f"获取持久化分类失败 (user={user_id}): {e}")
    return "chronology"


def set_user_last_cat(user_id: int, last_cat: str):
    """记录并持久化用户最后浏览分类"""
    USER_LAST_CAT[user_id] = last_cat
    try:
        db.update_user_last_cat(user_id, last_cat)
    except Exception as e:
        logger.warning(f"持久化保存分类记忆失败 (user={user_id}): {e}")


async def _safe_delete(bot: Bot, chat_id: int, message_id: int):
    """安全删除指定消息（仅忽略已不存在或超期等常规 Telegram 异常）"""
    try:
        await bot.delete_message(chat_id=chat_id, message_id=message_id)
    except (TelegramBadRequest, TelegramForbiddenError):
        pass


async def safe_answer(query: Optional[CallbackQuery], text: Optional[str] = None, show_alert: bool = False):
    """安全应答回调查询，忽略网络抖动后导致的 query is too old / invalid 过期异常"""
    if not query:
        return
    try:
        await query.answer(text=text, show_alert=show_alert)
    except TelegramBadRequest:
        pass


async def _safe_delete_msg(message, bot: Optional[Bot] = None):
    """安全删除消息对象（兼容超过 48 小时变成 InaccessibleMessage 的历史消息）"""
    if message is None:
        return
    if isinstance(message, Message):
        try:
            await message.delete()
        except (TelegramBadRequest, TelegramForbiddenError, AttributeError):
            pass
    elif bot is not None and getattr(message, "chat", None) and getattr(message, "message_id", None):
        await _safe_delete(bot, message.chat.id, message.message_id)


async def send_welcome_banner(
    bot: Bot,
    chat_id: int,
    text: str,
    reply_markup: InlineKeyboardMarkup,
) -> Message:
    """发送首页欢迎横幅：优先复用内存缓存的 file_id 秒发，失效或首次则读取本地图片并缓存"""
    global _WELCOME_BANNER_FILE_ID
    if _WELCOME_BANNER_FILE_ID:
        try:
            return await bot.send_photo(
                chat_id=chat_id,
                photo=_WELCOME_BANNER_FILE_ID,
                caption=text,
                reply_markup=reply_markup,
                parse_mode="Markdown",
            )
        except TelegramBadRequest:
            _WELCOME_BANNER_FILE_ID = None

    if WELCOME_BANNER.exists():
        new_msg = await bot.send_photo(
            chat_id=chat_id,
            photo=FSInputFile(WELCOME_BANNER),
            caption=text,
            reply_markup=reply_markup,
            parse_mode="Markdown",
        )
        if getattr(new_msg, "photo", None):
            _WELCOME_BANNER_FILE_ID = new_msg.photo[-1].file_id
        return new_msg

    return await bot.send_message(
        chat_id=chat_id,
        text=text,
        reply_markup=reply_markup,
        parse_mode="Markdown",
        disable_web_page_preview=True,
    )


async def render_hub(
    bot: Bot,
    chat_id: int,
    user_id: int,
    text: str,
    reply_markup: InlineKeyboardMarkup,
    query: Optional[CallbackQuery] = None,
    prefer_photo: bool = False
):
    """
    核心单消息引擎：保证整个机器人会话始终在唯一一条消息框内流畅流转。
    优先原地 edit；若为跨媒体类型或过期 InaccessibleMessage，自动平滑替换旧消息。
    """
    if query and query.message:
        q_msg = query.message
        if not isinstance(q_msg, Message):
            # 超过 48 小时的历史卡片会变成 InaccessibleMessage，直接通过 bot 接口删旧发新
            await _safe_delete(bot, chat_id, q_msg.message_id)
        else:
            is_audio = getattr(q_msg, "audio", None) is not None
            has_photo = getattr(q_msg, "photo", None) is not None

            if prefer_photo and not has_photo and not is_audio and WELCOME_BANNER.exists():
                await _safe_delete_msg(q_msg, bot)
            elif not is_audio:
                try:
                    if has_photo:
                        await q_msg.edit_caption(caption=text, reply_markup=reply_markup, parse_mode="Markdown")
                    else:
                        await q_msg.edit_text(text, reply_markup=reply_markup, parse_mode="Markdown", disable_web_page_preview=True)
                    set_active_hub_mid(user_id, chat_id, q_msg.message_id)
                    await safe_answer(query)
                    return
                except TelegramBadRequest as e:
                    if "message is not modified" in str(e).lower():
                        await safe_answer(query)
                        return
                    try:
                        await q_msg.edit_caption(caption=text, reply_markup=reply_markup, parse_mode="Markdown")
                        set_active_hub_mid(user_id, chat_id, q_msg.message_id)
                        await safe_answer(query)
                        return
                    except TelegramBadRequest:
                        await _safe_delete_msg(q_msg, bot)
            else:
                await _safe_delete_msg(q_msg, bot)

    old_mid = get_active_hub_mid(user_id)
    if old_mid and (not query or not query.message or query.message.message_id != old_mid):
        await _safe_delete(bot, chat_id, old_mid)

    if prefer_photo and WELCOME_BANNER.exists():
        new_msg = await send_welcome_banner(bot, chat_id, text, reply_markup)
    else:
        new_msg = await bot.send_message(
            chat_id=chat_id,
            text=text,
            reply_markup=reply_markup,
            parse_mode="Markdown",
            disable_web_page_preview=True
        )
    set_active_hub_mid(user_id, chat_id, new_msg.message_id)
    if query:
        await safe_answer(query)
