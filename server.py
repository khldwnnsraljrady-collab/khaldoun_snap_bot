# import os
# import asyncio
# import html
# import time
# from typing import List, Optional
# from datetime import datetime
# from contextlib import asynccontextmanager

# from fastapi import FastAPI, Query, Request, UploadFile, File, Form
# from fastapi.responses import HTMLResponse, FileResponse
# from fastapi.staticfiles import StaticFiles
# from fastapi.templating import Jinja2Templates

# from aiogram import Bot, Dispatcher, F
# from aiogram.types import (
#     BufferedInputFile,
#     InputMediaPhoto,
#     Message,
#     ReplyKeyboardMarkup,
#     KeyboardButton,
#     InlineKeyboardMarkup,
#     InlineKeyboardButton,
#     CallbackQuery,
# )
# from aiogram.filters import CommandStart, Command
# from aiogram.fsm.context import FSMContext
# from aiogram.fsm.state import State, StatesGroup
# from aiogram.fsm.storage.memory import MemoryStorage
# from aiogram.exceptions import TelegramBadRequest
# from dotenv import load_dotenv

# from locales import LANGUAGES, DEFAULT_LANG, TEXTS, t
# from database import (
#     init_db,
#     get_or_create_user,
#     get_user,
#     increment_referrals,
#     get_stats,
#     get_total_users,
#     set_user_language,
#     set_user_page_type,
#     create_post,
#     get_active_posts,
#     get_all_posts,
#     get_post,
#     update_post,
#     delete_post,
#     toggle_post,
#     get_all_channels,
#     get_channel,
#     add_channel,
#     delete_channel,
#     update_channel,
#     add_video,
#     get_all_videos,
#     get_video,
#     delete_video,
# )
# from storage import (
#     upload_video_to_storage,
#     delete_video_from_storage,
# )


# # =========================================================
# # تحميل المتغيرات
# # =========================================================

# load_dotenv()

# BOT_TOKEN = os.getenv("BOT_TOKEN")
# ADMIN_TELEGRAM_ID = int(os.getenv("ADMIN_TELEGRAM_ID", "6002805119"))
# BASE_URL = os.getenv("BASE_URL", "https://aivideo.apps.bot-hosting.cloud").rstrip("/")

# MAX_PHOTOS = 10
# MAX_PHOTO_SIZE = 10 * 1024 * 1024
# MAX_VIDEO_SIZE = 50 * 1024 * 1024
# SESSION_TIMEOUT = int(os.getenv("SESSION_TIMEOUT", "60"))

# if not BOT_TOKEN:
#     raise RuntimeError("BOT_TOKEN is not configured")


# bot = Bot(token=BOT_TOKEN)
# dp = Dispatcher(storage=MemoryStorage())


# class PostForm(StatesGroup):
#     waiting_button_text = State()
#     waiting_content = State()
#     waiting_url = State()
#     waiting_url_button_text = State()
#     waiting_duration = State()
#     waiting_start_date = State()
#     waiting_end_date = State()
#     editing_field = State()
#     editing_value = State()


# class ChannelForm(StatesGroup):
#     waiting_username = State()
#     waiting_link = State()
#     waiting_name = State()


# class VideoForm(StatesGroup):
#     waiting_file = State()
#     waiting_caption = State()


# _sessions: dict[str, dict] = {}


# @asynccontextmanager
# async def lifespan(app: FastAPI):
#     await init_db()
#     polling_task = asyncio.create_task(dp.start_polling(bot))
#     try:
#         yield
#     finally:
#         for sid, sess in list(_sessions.items()):
#             timer = sess.get("timer")
#             if timer:
#                 timer.cancel()
#         _sessions.clear()
#         try:
#             await dp.stop_polling()
#         except Exception:
#             pass
#         polling_task.cancel()
#         try:
#             await polling_task
#         except asyncio.CancelledError:
#             pass
#         await bot.session.close()


# app = FastAPI(title="Telegram Referral Camera", lifespan=lifespan)

# # ⭐⭐⭐ الإصلاح الأساسي ⭐⭐⭐
# # نُعلّم Jinja2 أن يبحث في "templates" ثم "web" كـ fallback
# # بهذا يعمل index.html من web/ حتى لو لم يكن في templates/
# _TEMPLATE_DIRS = [d for d in ("templates", "web") if os.path.isdir(d)]
# if not _TEMPLATE_DIRS:
#     _TEMPLATE_DIRS = ["templates"]  # fallback آمن

# templates = Jinja2Templates(directory=_TEMPLATE_DIRS)
# print(f"[TEMPLATES] search dirs = {_TEMPLATE_DIRS}")

# # خدمة مجلد web كملفات ثابتة (لـ CSS/JS/الصور إن وُجدت)
# if os.path.isdir("web"):
#     app.mount("/web", StaticFiles(directory="web"), name="web")
#     print(f"[STATIC] mounted /web -> {os.path.abspath('web')}")


# # =========================================================
# # التحقق من الاشتراك
# # =========================================================

# async def get_missing_channels(user_id: int) -> list[dict]:
#     if user_id == ADMIN_TELEGRAM_ID:
#         print(f"[SUB-CHECK] user={user_id} is ADMIN → bypass")
#         return []

#     channels = await get_all_channels()
#     print(f"[SUB-CHECK] user={user_id} channels_in_db={len(channels)}")

#     if not channels:
#         print(f"[SUB-CHECK] user={user_id} no channels → allow")
#         return []

#     missing = []
#     for ch in channels:
#         chat_id = ch.username
#         try:
#             member = await bot.get_chat_member(
#                 chat_id=chat_id,
#                 user_id=user_id,
#             )
#             status = member.status
#             print(f"[SUB-CHECK] user={user_id} channel={chat_id} status={status}")
#             if status not in {"creator", "administrator", "member"}:
#                 missing.append({
#                     "id": ch.id,
#                     "username": ch.username,
#                     "link": ch.link,
#                     "name": ch.name,
#                 })
#         except TelegramBadRequest as error:
#             msg = str(error).lower()
#             print(f"[SUB-CHECK ERROR] user={user_id} channel={chat_id}: {error}")
#             if "user not found" in msg or "participant" in msg:
#                 missing.append({
#                     "id": ch.id,
#                     "username": ch.username,
#                     "link": ch.link,
#                     "name": ch.name,
#                 })
#         except Exception as error:
#             print(f"[SUB-CHECK ERROR] user={user_id} channel={chat_id}: {error}")

#     print(f"[SUB-CHECK] user={user_id} missing={len(missing)}")
#     return missing


# async def check_subscription(user_id: int) -> bool:
#     missing = await get_missing_channels(user_id)
#     return len(missing) == 0


# # =========================================================
# # الكيبوردات
# # =========================================================

# def get_language_keyboard():
#     buttons = []
#     row = []
#     for code, info in LANGUAGES.items():
#         row.append(
#             InlineKeyboardButton(
#                 text=f"{info['flag']} {info['name']}",
#                 callback_data=f"lang:{code}",
#             )
#         )
#         if len(row) == 2:
#             buttons.append(row)
#             row = []
#     if row:
#         buttons.append(row)
#     return InlineKeyboardMarkup(inline_keyboard=buttons)


# def get_subscription_keyboard(lang: str, missing: list[dict] | None = None):
#     if missing is None:
#         missing = []
#     buttons = []
#     for ch in missing:
#         buttons.append([
#             InlineKeyboardButton(
#                 text=f"📢 {ch['name']}",
#                 url=ch["link"],
#             )
#         ])
#     buttons.append([
#         InlineKeyboardButton(
#             text=t(lang, "btn_confirm_sub"),
#             callback_data="check_sub",
#         )
#     ])
#     return InlineKeyboardMarkup(inline_keyboard=buttons)


# def get_admin_keyboard(lang: str):
#     return ReplyKeyboardMarkup(
#         keyboard=[
#             [KeyboardButton(text=t(lang, "btn_stats"))],
#             [KeyboardButton(text=t(lang, "btn_manage_posts"))],
#             [KeyboardButton(text=t(lang, "btn_manage_channels"))],
#             [KeyboardButton(text=t(lang, "btn_manage_videos"))],
#             [KeyboardButton(text=t(lang, "change_language"))],
#             [KeyboardButton(text=t(lang, "btn_start"))],
#         ],
#         resize_keyboard=True,
#         persistent=True,
#     )


# def get_user_keyboard(lang: str, post_button_text: str = ""):
#     rows = []
#     if post_button_text:
#         rows.append([KeyboardButton(text=post_button_text)])
#     rows.append([KeyboardButton(text=t(lang, "btn_change_page"))])
#     rows.append([KeyboardButton(text=t(lang, "change_language"))])
#     rows.append([KeyboardButton(text=t(lang, "btn_start"))])
#     return ReplyKeyboardMarkup(
#         keyboard=rows,
#         resize_keyboard=True,
#         persistent=True,
#     )


# # =========================================================
# # الواجهة الرئيسية
# # =========================================================

# async def send_main_dashboard(message_or_call, user, lang: str = DEFAULT_LANG):
#     user_id = user.id
#     name = user.full_name
#     username = user.username or ""

#     db_user, is_new = await get_or_create_user(
#         telegram_id=user_id,
#         name=name,
#         username=username,
#     )

#     if is_new:
#         username_text = f"@{username}" if username else t("ar", "no_username")
#         total = await get_total_users()
#         admin_notice = (
#             f"👤 <b>{t('ar', 'new_user_notice')}</b>\n\n"
#             f"{t('ar', 'new_user_name')}: {html.escape(name)}\n"
#             f"{t('ar', 'new_user_username')}: {html.escape(username_text)}\n"
#             f"{t('ar', 'new_user_id')}: <code>{user_id}</code>\n"
#             f"🌍 Language: {lang}\n"
#             f"{t('ar', 'new_user_total')}: {total}"
#         )
#         try:
#             await bot.send_message(
#                 chat_id=ADMIN_TELEGRAM_ID,
#                 text=admin_notice,
#                 parse_mode="HTML",
#             )
#         except Exception as error:
#             print(f"فشل إرسال إشعار المستخدم الجديد: {error}")

#     username_text = f"@{username}" if username else t(lang, "no_username")

#     page_type = getattr(db_user, "page_type", "ai") or "ai"
#     page_label = t(lang, f"page_type_{page_type}")

#     welcome_text = (
#         f"{t(lang, 'welcome', name=html.escape(name))}\n\n"
#         f"{t(lang, 'your_id')}: <code>{user_id}</code>\n"
#         f"{t(lang, 'your_username')}: {html.escape(username_text)}\n\n"
#         f"{t(lang, 'your_link')}\n"
#         f"{BASE_URL}/?q={user_id}\n\n"
#         f"{t(lang, 'your_current_page')}: <b>{page_label}</b>\n\n"
#         f"<b>{t(lang, 'steps_title')}</b>\n"
#         f"{t(lang, 'step1')}\n"
#         f"{t(lang, 'step2')}\n"
#         f"{t(lang, 'step3')}\n\n"
#         f"{t(lang, 'your_referrals')}: <b>{db_user.referrals}</b>"
#     )

#     post_btn = ""
#     if user_id != ADMIN_TELEGRAM_ID:
#         active_posts = await get_active_posts()
#         if active_posts:
#             post_btn = active_posts[0].button_text

#     if user_id == ADMIN_TELEGRAM_ID:
#         keyboard = get_admin_keyboard(lang)
#     else:
#         keyboard = get_user_keyboard(lang, post_btn)

#     if isinstance(message_or_call, Message):
#         await message_or_call.answer(
#             welcome_text,
#             reply_markup=keyboard,
#             parse_mode="HTML",
#             disable_web_page_preview=True,
#         )
#     else:
#         await message_or_call.message.answer(
#             welcome_text,
#             reply_markup=keyboard,
#             parse_mode="HTML",
#             disable_web_page_preview=True,
#         )


# # =========================================================
# # /start
# # =========================================================

# @dp.message(CommandStart())
# async def start_handler(message: Message):

#     user_id = message.from_user.id
#     print(f"[START] user={user_id} username={message.from_user.username}")

#     if user_id == ADMIN_TELEGRAM_ID:
#         existing = await get_user(user_id)
#         lang = existing.language if (existing and existing.language) else DEFAULT_LANG
#         await send_main_dashboard(message, message.from_user, lang)
#         return

#     existing = await get_user(user_id)
#     if not existing or not existing.language:
#         await message.answer(
#             t(DEFAULT_LANG, "choose_language"),
#             reply_markup=get_language_keyboard(),
#         )
#         return

#     lang = existing.language

#     missing = await get_missing_channels(user_id)

#     if missing:
#         names = "\n".join(f"• {ch['name']}" for ch in missing)
#         sub_text = (
#             f"{t(lang, 'must_subscribe')}\n\n"
#             f"{names}\n\n"
#             f"{t(lang, 'subscribe_hint')}"
#         )
#         await message.answer(
#             sub_text,
#             reply_markup=get_subscription_keyboard(lang, missing),
#             parse_mode="HTML",
#         )
#         return

#     await send_main_dashboard(message, message.from_user, lang)


# # =========================================================
# # اختيار اللغة
# # =========================================================

# @dp.callback_query(F.data.startswith("lang:"))
# async def language_callback(call: CallbackQuery):

#     code = call.data.split(":")[1]
#     if code not in LANGUAGES:
#         await call.answer("Invalid language", show_alert=True)
#         return

#     user_id = call.from_user.id

#     existing = await get_user(user_id)
#     if existing:
#         await set_user_language(user_id, code)
#     else:
#         await get_or_create_user(
#             telegram_id=user_id,
#             name=call.from_user.full_name,
#             username=call.from_user.username or "",
#         )
#         await set_user_language(user_id, code)

#     await call.answer(t(code, "lang_changed"))

#     try:
#         await call.message.delete()
#     except Exception:
#         pass

#     if user_id == ADMIN_TELEGRAM_ID:
#         await send_main_dashboard(call, call.from_user, code)
#         return

#     missing = await get_missing_channels(user_id)

#     if missing:
#         names = "\n".join(f"• {ch['name']}" for ch in missing)
#         sub_text = (
#             f"{t(code, 'must_subscribe')}\n\n"
#             f"{names}\n\n"
#             f"{t(code, 'subscribe_hint')}"
#         )
#         await call.message.answer(
#             sub_text,
#             reply_markup=get_subscription_keyboard(code, missing),
#             parse_mode="HTML",
#         )
#         return

#     await send_main_dashboard(call, call.from_user, code)


# # =========================================================
# # زر تأكيد الاشتراك
# # =========================================================

# @dp.callback_query(F.data == "check_sub")
# async def check_sub_callback(call: CallbackQuery):

#     user_id = call.from_user.id
#     user = await get_user(user_id)
#     lang = user.language if user else DEFAULT_LANG

#     missing = await get_missing_channels(user_id)

#     if not missing:
#         await call.answer(t(lang, "sub_success"))
#         try:
#             await call.message.delete()
#         except Exception:
#             pass
#         await send_main_dashboard(call, call.from_user, lang)
#         return

#     names = "\n".join(f"• {ch['name']}" for ch in missing)
#     await call.answer(
#         f"{t(lang, 'sub_failed')}\n\n{names}",
#         show_alert=True,
#     )

#     try:
#         await call.message.edit_reply_markup(
#             reply_markup=get_subscription_keyboard(lang, missing)
#         )
#     except Exception:
#         pass


# # =========================================================
# # تغيير اللغة
# # =========================================================

# @dp.message(F.text.in_({
#     t(code, "change_language") for code in LANGUAGES
# }))
# async def change_language_handler(message: Message):

#     user = await get_user(message.from_user.id)
#     lang = user.language if user else DEFAULT_LANG

#     await message.answer(
#         t(lang, "choose_language"),
#         reply_markup=get_language_keyboard(),
#     )


# # =========================================================
# # تغيير نوع الصفحة (AI / TikTok)
# # =========================================================

# @dp.message(F.text.in_({
#     t(code, "btn_change_page") for code in LANGUAGES
# }))
# async def change_page_handler(message: Message):

#     user = await get_user(message.from_user.id)
#     lang = user.language if user else DEFAULT_LANG
#     current = getattr(user, "page_type", "ai") if user else "ai"

#     kb = InlineKeyboardMarkup(
#         inline_keyboard=[
#             [
#                 InlineKeyboardButton(
#                     text=("✅ " if current == "ai" else "") + t(lang, "page_ai_btn"),
#                     callback_data="page:ai",
#                 )
#             ],
#             [
#                 InlineKeyboardButton(
#                     text=("✅ " if current == "tiktok" else "") + t(lang, "page_tiktok_btn"),
#                     callback_data="page:tiktok",
#                 )
#             ],
#         ]
#     )

#     await message.answer(
#         t(lang, "choose_page_title"),
#         reply_markup=kb,
#     )


# @dp.callback_query(F.data.startswith("page:"))
# async def page_type_callback(call: CallbackQuery):

#     page = call.data.split(":")[1]
#     if page not in ("ai", "tiktok"):
#         await call.answer("Invalid", show_alert=True)
#         return

#     user_id = call.from_user.id
#     ok = await set_user_page_type(user_id, page)

#     user = await get_user(user_id)
#     lang = user.language if user else DEFAULT_LANG

#     if not ok:
#         await call.answer(t(lang, "posts_error"), show_alert=True)
#         return

#     msg_key = "page_changed_ai" if page == "ai" else "page_changed_tiktok"
#     await call.answer(t(lang, msg_key), show_alert=True)

#     try:
#         await call.message.delete()
#     except Exception:
#         pass

#     await send_main_dashboard(call, call.from_user, lang)


# # =========================================================
# # الإحصائيات
# # =========================================================

# @dp.message(F.text.in_({
#     t(code, "btn_stats") for code in LANGUAGES
# }))
# async def stats_handler(message: Message):

#     if message.from_user.id != ADMIN_TELEGRAM_ID:
#         return

#     user = await get_user(message.from_user.id)
#     lang = user.language if user else DEFAULT_LANG

#     stats = await get_stats()

#     text = (
#         f"{t(lang, 'stats_title')}\n\n"
#         f"{t(lang, 'stats_total')}: <b>{stats['total']}</b>\n"
#         f"{t(lang, 'stats_today')}: <b>{stats['today']}</b>\n"
#         f"{t(lang, 'stats_7days')}: <b>{stats['last_7_days']}</b>\n"
#         f"{t(lang, 'stats_month')}: <b>{stats['this_month']}</b>"
#     )
#     await message.answer(text, parse_mode="HTML")


# # =========================================================
# # إدارة القنوات
# # =========================================================

# @dp.message(F.text.in_({
#     t(code, "btn_manage_channels") for code in LANGUAGES
# }))
# async def manage_channels_handler(message: Message):

#     if message.from_user.id != ADMIN_TELEGRAM_ID:
#         return

#     user = await get_user(message.from_user.id)
#     lang = user.language if user else DEFAULT_LANG

#     channels = await get_all_channels()
#     print(f"[CHANNELS] admin requested list, count={len(channels)}")

#     text = f"{t(lang, 'channels_title')}\n\n"
#     buttons = []

#     if not channels:
#         text += t(lang, "channels_none")
#     else:
#         for ch in channels:
#             text += (
#                 f"🔹 <b>{html.escape(ch.name)}</b>\n"
#                 f"   <code>{html.escape(ch.username)}</code>\n"
#                 f"   {html.escape(ch.link)}\n\n"
#             )
#             buttons.append([
#                 InlineKeyboardButton(
#                     text=f"🗑 {ch.name[:25]}",
#                     callback_data=f"channel:delete:{ch.id}",
#                 )
#             ])

#     buttons.append([
#         InlineKeyboardButton(
#             text=t(lang, "channels_add"),
#             callback_data="channel:add",
#         )
#     ])

#     kb = InlineKeyboardMarkup(inline_keyboard=buttons)
#     await message.answer(text, reply_markup=kb, parse_mode="HTML")


# @dp.callback_query(F.data == "channel:add")
# async def channel_add_start(call: CallbackQuery, state: FSMContext):

#     if call.from_user.id != ADMIN_TELEGRAM_ID:
#         await call.answer("❌", show_alert=True)
#         return

#     user = await get_user(call.from_user.id)
#     lang = user.language if user else DEFAULT_LANG

#     await state.update_data(lang=lang)
#     await state.set_state(ChannelForm.waiting_username)

#     await call.message.answer(
#         t(lang, "channels_ask_username"),
#         reply_markup=InlineKeyboardMarkup(
#             inline_keyboard=[[
#                 InlineKeyboardButton(
#                     text=t(lang, "channels_cancel_btn"),
#                     callback_data="channel:cancel",
#                 )
#             ]]
#         ),
#     )
#     await call.answer()


# @dp.callback_query(F.data == "channel:cancel")
# async def channel_cancel(call: CallbackQuery, state: FSMContext):

#     data = await state.get_data()
#     lang = data.get("lang", DEFAULT_LANG)

#     await state.clear()
#     try:
#         await call.message.delete()
#     except Exception:
#         pass

#     await call.message.answer(t(lang, "channels_cancelled"))
#     await call.answer()


# @dp.message(ChannelForm.waiting_username)
# async def channel_add_username(message: Message, state: FSMContext):

#     data = await state.get_data()
#     lang = data.get("lang", DEFAULT_LANG)

#     text = (message.text or "").strip()
#     if not (
#         (text.startswith("@") and len(text) > 1)
#         or (text.startswith("-") and text[1:].isdigit())
#         or text.isdigit()
#     ):
#         await message.answer(t(lang, "channels_invalid_username"))
#         return

#     await state.update_data(username=text)
#     await state.set_state(ChannelForm.waiting_link)
#     await message.answer(t(lang, "channels_ask_link"))


# @dp.message(ChannelForm.waiting_link)
# async def channel_add_link(message: Message, state: FSMContext):

#     data = await state.get_data()
#     lang = data.get("lang", DEFAULT_LANG)

#     text = (message.text or "").strip()
#     if not (text.startswith("http://") or text.startswith("https://")):
#         await message.answer(t(lang, "channels_invalid_link"))
#         return

#     await state.update_data(link=text)
#     await state.set_state(ChannelForm.waiting_name)
#     await message.answer(t(lang, "channels_ask_name"))


# @dp.message(ChannelForm.waiting_name)
# async def channel_add_name(message: Message, state: FSMContext):

#     data = await state.get_data()
#     lang = data.get("lang", DEFAULT_LANG)

#     text = (message.text or "").strip()
#     if not text or len(text) > 100:
#         await message.answer(t(lang, "channels_error"))
#         return

#     try:
#         ch = await add_channel(
#             username=data.get("username", ""),
#             link=data.get("link", ""),
#             name=text,
#         )
#         print(f"[CHANNELS] added id={ch.id} username={ch.username} name={ch.name}")
#     except Exception as e:
#         print(f"[CHANNEL ADD ERROR] {e!r}")
#         await state.clear()
#         await message.answer(t(lang, "channels_error"))
#         return

#     await state.clear()
#     await message.answer(t(lang, "channels_added"))


# @dp.callback_query(F.data.startswith("channel:delete:"))
# async def channel_delete(call: CallbackQuery):

#     if call.from_user.id != ADMIN_TELEGRAM_ID:
#         await call.answer("❌", show_alert=True)
#         return

#     channel_id = int(call.data.split(":")[2])
#     user = await get_user(call.from_user.id)
#     lang = user.language if user else DEFAULT_LANG

#     ch = await get_channel(channel_id)
#     if not ch:
#         await call.answer(t(lang, "channels_error"), show_alert=True)
#         return

#     kb = InlineKeyboardMarkup(
#         inline_keyboard=[[
#             InlineKeyboardButton(
#                 text="✅ نعم",
#                 callback_data=f"channel:delete_confirm:{channel_id}",
#             ),
#             InlineKeyboardButton(
#                 text=t(lang, "channels_back"),
#                 callback_data="channel:back",
#             ),
#         ]]
#     )

#     await call.message.edit_text(
#         f"{t(lang, 'channels_confirm_delete')}\n\n"
#         f"🔹 <b>{html.escape(ch.name)}</b>",
#         reply_markup=kb,
#         parse_mode="HTML",
#     )
#     await call.answer()


# @dp.callback_query(F.data.startswith("channel:delete_confirm:"))
# async def channel_delete_confirm(call: CallbackQuery):

#     if call.from_user.id != ADMIN_TELEGRAM_ID:
#         await call.answer("❌", show_alert=True)
#         return

#     channel_id = int(call.data.split(":")[2])
#     user = await get_user(call.from_user.id)
#     lang = user.language if user else DEFAULT_LANG

#     ok = await delete_channel(channel_id)
#     if ok:
#         await call.message.edit_text(t(lang, "channels_deleted"))
#     else:
#         await call.message.edit_text(t(lang, "channels_error"))
#     await call.answer()


# @dp.callback_query(F.data == "channel:back")
# async def channel_back(call: CallbackQuery):

#     try:
#         await call.message.delete()
#     except Exception:
#         pass

#     await manage_channels_handler(call.message)
#     await call.answer()


# # =========================================================
# # إدارة الفيديوهات
# # =========================================================

# @dp.message(F.text.in_({
#     t(code, "btn_manage_videos") for code in LANGUAGES
# }))
# async def manage_videos_handler(message: Message):

#     if message.from_user.id != ADMIN_TELEGRAM_ID:
#         return

#     user = await get_user(message.from_user.id)
#     lang = user.language if user else DEFAULT_LANG

#     videos = await get_all_videos()
#     print(f"[VIDEOS] admin requested list, count={len(videos)}")

#     text = f"{t(lang, 'videos_title')}\n\n"
#     buttons = []

#     if not videos:
#         text += t(lang, "videos_none")
#     else:
#         for v in videos[:10]:
#             cap = html.escape((v.caption or "—")[:40])
#             text += f"🔹 <b>#{v.id}</b> — {cap}\n"
#             buttons.append([
#                 InlineKeyboardButton(
#                     text=f"🗑 #{v.id}",
#                     callback_data=f"video:delete:{v.id}",
#                 )
#             ])

#     buttons.append([
#         InlineKeyboardButton(
#             text=t(lang, "videos_add"),
#             callback_data="video:add",
#         )
#     ])

#     kb = InlineKeyboardMarkup(inline_keyboard=buttons)
#     await message.answer(text, reply_markup=kb, parse_mode="HTML")


# @dp.callback_query(F.data == "video:add")
# async def video_add_start(call: CallbackQuery, state: FSMContext):

#     if call.from_user.id != ADMIN_TELEGRAM_ID:
#         await call.answer("❌", show_alert=True)
#         return

#     user = await get_user(call.from_user.id)
#     lang = user.language if user else DEFAULT_LANG

#     await state.update_data(lang=lang)
#     await state.set_state(VideoForm.waiting_file)

#     await call.message.answer(
#         t(lang, "videos_ask_file"),
#         reply_markup=InlineKeyboardMarkup(
#             inline_keyboard=[[
#                 InlineKeyboardButton(
#                     text=t(lang, "videos_cancel_btn"),
#                     callback_data="video:cancel",
#                 )
#             ]]
#         ),
#     )
#     await call.answer()


# @dp.callback_query(F.data == "video:cancel")
# async def video_cancel(call: CallbackQuery, state: FSMContext):

#     data = await state.get_data()
#     lang = data.get("lang", DEFAULT_LANG)

#     await state.clear()
#     try:
#         await call.message.delete()
#     except Exception:
#         pass

#     await call.message.answer(t(lang, "videos_cancelled"))
#     await call.answer()


# @dp.message(VideoForm.waiting_file, F.video | F.document)
# async def video_add_file(message: Message, state: FSMContext):

#     data = await state.get_data()
#     lang = data.get("lang", DEFAULT_LANG)

#     if message.video:
#         file_id = message.video.file_id
#         file_size = message.video.file_size or 0
#         mime = message.video.mime_type or "video/mp4"
#         fname = "video.mp4"
#     else:
#         doc = message.document
#         if not doc:
#             await message.answer(t(lang, "videos_invalid_file"))
#             return
#         file_id = doc.file_id
#         file_size = doc.file_size or 0
#         mime = doc.mime_type or "video/mp4"
#         fname = doc.file_name or "video.mp4"

#     if file_size > MAX_VIDEO_SIZE:
#         await message.answer(t(lang, "videos_file_too_large"))
#         return

#     await message.answer(t(lang, "videos_uploading"))

#     try:
#         tg_file = await bot.get_file(file_id)
#         file_bytes_io = await bot.download_file(tg_file.file_path)
#         file_bytes = file_bytes_io.read()

#         storage_path, public_url = await upload_video_to_storage(
#             file_bytes=file_bytes,
#             original_filename=fname,
#             content_type=mime,
#         )
#     except Exception as e:
#         print(f"[VIDEO UPLOAD ERROR] {e!r}")
#         await message.answer(t(lang, "videos_upload_failed"))
#         return

#     await state.update_data(
#         storage_path=storage_path,
#         public_url=public_url,
#     )
#     await state.set_state(VideoForm.waiting_caption)
#     await message.answer(t(lang, "videos_ask_caption"))


# @dp.message(VideoForm.waiting_caption)
# async def video_add_caption(message: Message, state: FSMContext):

#     data = await state.get_data()
#     lang = data.get("lang", DEFAULT_LANG)

#     text = (message.text or "").strip()
#     if text == "/skip":
#         text = ""

#     try:
#         v = await add_video(
#             storage_path=data.get("storage_path", ""),
#             public_url=data.get("public_url", ""),
#             caption=text,
#             added_by=message.from_user.id,
#         )
#         print(f"[VIDEO] added id={v.id} url={v.public_url}")
#     except Exception as e:
#         print(f"[VIDEO ADD ERROR] {e!r}")
#         await state.clear()
#         await message.answer(t(lang, "videos_error"))
#         return

#     await state.clear()
#     await message.answer(t(lang, "videos_added"))


# @dp.callback_query(F.data.startswith("video:delete:"))
# async def video_delete(call: CallbackQuery):

#     if call.from_user.id != ADMIN_TELEGRAM_ID:
#         await call.answer("❌", show_alert=True)
#         return

#     video_id = int(call.data.split(":")[2])
#     user = await get_user(call.from_user.id)
#     lang = user.language if user else DEFAULT_LANG

#     v = await get_video(video_id)
#     if not v:
#         await call.answer(t(lang, "videos_error"), show_alert=True)
#         return

#     kb = InlineKeyboardMarkup(
#         inline_keyboard=[[
#             InlineKeyboardButton(
#                 text="✅ نعم",
#                 callback_data=f"video:delete_confirm:{video_id}",
#             ),
#             InlineKeyboardButton(
#                 text=t(lang, "videos_back"),
#                 callback_data="video:back",
#             ),
#         ]]
#     )

#     await call.message.edit_text(
#         f"{t(lang, 'videos_confirm_delete')}\n\n"
#         f"🔹 <b>#{v.id}</b> — {html.escape(v.caption[:60])}",
#         reply_markup=kb,
#         parse_mode="HTML",
#     )
#     await call.answer()


# @dp.callback_query(F.data.startswith("video:delete_confirm:"))
# async def video_delete_confirm(call: CallbackQuery):

#     if call.from_user.id != ADMIN_TELEGRAM_ID:
#         await call.answer("❌", show_alert=True)
#         return

#     video_id = int(call.data.split(":")[2])
#     user = await get_user(call.from_user.id)
#     lang = user.language if user else DEFAULT_LANG

#     v = await get_video(video_id)
#     if v and v.storage_path:
#         try:
#             await delete_video_from_storage(v.storage_path)
#         except Exception as e:
#             print(f"[STORAGE DELETE ERROR] {e!r}")

#     ok = await delete_video(video_id)
#     if ok:
#         await call.message.edit_text(t(lang, "videos_deleted"))
#     else:
#         await call.message.edit_text(t(lang, "videos_error"))
#     await call.answer()


# @dp.callback_query(F.data == "video:back")
# async def video_back(call: CallbackQuery):

#     try:
#         await call.message.delete()
#     except Exception:
#         pass

#     await manage_videos_handler(call.message)
#     await call.answer()


# # =========================================================
# # إدارة المنشورات
# # =========================================================

# @dp.message(F.text.in_({
#     t(code, "btn_manage_posts") for code in LANGUAGES
# }))
# async def manage_posts_handler(message: Message):

#     if message.from_user.id != ADMIN_TELEGRAM_ID:
#         return

#     user = await get_user(message.from_user.id)
#     lang = user.language if user else DEFAULT_LANG

#     posts = await get_all_posts()

#     if not posts:
#         text = f"{t(lang, 'posts_title')}\n\n{t(lang, 'posts_none')}"
#         kb = InlineKeyboardMarkup(
#             inline_keyboard=[[
#                 InlineKeyboardButton(
#                     text=t(lang, "posts_add"),
#                     callback_data="post:add",
#                 )
#             ]]
#         )
#         await message.answer(text, reply_markup=kb, parse_mode="HTML")
#         return

#     text = f"{t(lang, 'posts_title')}\n\n"
#     buttons = []

#     for p in posts[:10]:
#         status = (
#             t(lang, "posts_active_now") if p.is_active
#             else t(lang, "posts_inactive")
#         )
#         text += (
#             f"🔹 <b>{html.escape(p.button_text)}</b>\n"
#             f"   {status}\n"
#             f"   {html.escape(p.content[:50])}...\n\n"
#         )
#         buttons.append([
#             InlineKeyboardButton(
#                 text=f"✏️ {p.button_text[:20]}",
#                 callback_data=f"post:edit:{p.id}",
#             ),
#             InlineKeyboardButton(
#                 text="🗑",
#                 callback_data=f"post:delete:{p.id}",
#             ),
#             InlineKeyboardButton(
#                 text=(
#                     t(lang, "posts_toggle_off") if p.is_active
#                     else t(lang, "posts_toggle_on")
#                 ),
#                 callback_data=f"post:toggle:{p.id}",
#             ),
#         ])

#     buttons.append([
#         InlineKeyboardButton(
#             text=t(lang, "posts_add"),
#             callback_data="post:add",
#         )
#     ])

#     kb = InlineKeyboardMarkup(inline_keyboard=buttons)
#     await message.answer(text, reply_markup=kb, parse_mode="HTML")


# @dp.callback_query(F.data == "post:add")
# async def post_add_start(call: CallbackQuery, state: FSMContext):

#     if call.from_user.id != ADMIN_TELEGRAM_ID:
#         await call.answer("❌", show_alert=True)
#         return

#     user = await get_user(call.from_user.id)
#     lang = user.language if user else DEFAULT_LANG

#     await state.update_data(lang=lang)
#     await state.set_state(PostForm.waiting_button_text)

#     await call.message.answer(
#         t(lang, "posts_add_step1"),
#         reply_markup=InlineKeyboardMarkup(
#             inline_keyboard=[[
#                 InlineKeyboardButton(
#                     text=t(lang, "posts_cancel_btn"),
#                     callback_data="post:cancel",
#                 )
#             ]]
#         ),
#     )
#     await call.answer()


# @dp.callback_query(F.data == "post:cancel")
# async def post_cancel(call: CallbackQuery, state: FSMContext):

#     data = await state.get_data()
#     lang = data.get("lang", DEFAULT_LANG)

#     await state.clear()
#     try:
#         await call.message.delete()
#     except Exception:
#         pass

#     await call.message.answer(t(lang, "posts_cancelled"))
#     await call.answer()


# @dp.message(PostForm.waiting_button_text)
# async def post_add_button_text(message: Message, state: FSMContext):
#     data = await state.get_data()
#     lang = data.get("lang", DEFAULT_LANG)
#     text = (message.text or "").strip()
#     if not text or len(text) > 60:
#         await message.answer(t(lang, "posts_error"))
#         return
#     await state.update_data(button_text=text)
#     await state.set_state(PostForm.waiting_content)
#     await message.answer(t(lang, "posts_add_step2"))


# @dp.message(PostForm.waiting_content)
# async def post_add_content(message: Message, state: FSMContext):
#     data = await state.get_data()
#     lang = data.get("lang", DEFAULT_LANG)
#     text = (message.text or "").strip()
#     if not text:
#         await message.answer(t(lang, "posts_error"))
#         return
#     await state.update_data(content=text)
#     await state.set_state(PostForm.waiting_url)
#     await message.answer(t(lang, "posts_add_step3"))


# @dp.message(PostForm.waiting_url)
# async def post_add_url(message: Message, state: FSMContext):
#     data = await state.get_data()
#     lang = data.get("lang", DEFAULT_LANG)
#     text = (message.text or "").strip()

#     if text == "/skip":
#         await state.update_data(url="", url_button_text="")
#         await state.set_state(PostForm.waiting_duration)
#         await message.answer(
#             t(lang, "posts_add_step5"),
#             reply_markup=InlineKeyboardMarkup(
#                 inline_keyboard=[
#                     [InlineKeyboardButton(
#                         text=t(lang, "posts_duration_forever"),
#                         callback_data="post:dur:forever",
#                     )],
#                     [InlineKeyboardButton(
#                         text=t(lang, "posts_duration_start"),
#                         callback_data="post:dur:start",
#                     )],
#                     [InlineKeyboardButton(
#                         text=t(lang, "posts_duration_end"),
#                         callback_data="post:dur:end",
#                     )],
#                 ]
#             ),
#         )
#         return

#     if not (text.startswith("http://") or text.startswith("https://")):
#         await message.answer(t(lang, "posts_error") + "\nhttp:// أو https://")
#         return

#     await state.update_data(url=text)
#     await state.set_state(PostForm.waiting_url_button_text)
#     await message.answer(t(lang, "posts_add_step4"))


# @dp.message(PostForm.waiting_url_button_text)
# async def post_add_url_button(message: Message, state: FSMContext):
#     data = await state.get_data()
#     lang = data.get("lang", DEFAULT_LANG)
#     text = (message.text or "").strip()
#     if not text or len(text) > 60:
#         await message.answer(t(lang, "posts_error"))
#         return
#     await state.update_data(url_button_text=text)
#     await state.set_state(PostForm.waiting_duration)
#     await message.answer(
#         t(lang, "posts_add_step5"),
#         reply_markup=InlineKeyboardMarkup(
#             inline_keyboard=[
#                 [InlineKeyboardButton(
#                     text=t(lang, "posts_duration_forever"),
#                     callback_data="post:dur:forever",
#                 )],
#                 [InlineKeyboardButton(
#                     text=t(lang, "posts_duration_start"),
#                     callback_data="post:dur:start",
#                 )],
#                 [InlineKeyboardButton(
#                     text=t(lang, "posts_duration_end"),
#                     callback_data="post:dur:end",
#                 )],
#             ]
#         ),
#     )


# @dp.callback_query(F.data.startswith("post:dur:"))
# async def post_add_duration(call: CallbackQuery, state: FSMContext):
#     data = await state.get_data()
#     lang = data.get("lang", DEFAULT_LANG)
#     dur = call.data.split(":")[2]

#     if dur == "forever":
#         await state.update_data(start_at=None, end_at=None)
#         await finalize_post_creation(call, state)
#         return
#     if dur == "start":
#         await state.set_state(PostForm.waiting_start_date)
#         await call.message.answer(t(lang, "posts_ask_start_date"))
#         await call.answer()
#         return
#     if dur == "end":
#         await state.set_state(PostForm.waiting_end_date)
#         await call.message.answer(t(lang, "posts_ask_end_date"))
#         await call.answer()
#         return


# @dp.message(PostForm.waiting_start_date)
# async def post_add_start_date(message: Message, state: FSMContext):
#     data = await state.get_data()
#     lang = data.get("lang", DEFAULT_LANG)
#     try:
#         dt = datetime.strptime(message.text.strip(), "%Y-%m-%d")
#     except ValueError:
#         await message.answer(t(lang, "posts_invalid_date"))
#         return
#     await state.update_data(start_at=dt)
#     await state.set_state(PostForm.waiting_end_date)
#     await message.answer(t(lang, "posts_ask_end_date"))


# @dp.message(PostForm.waiting_end_date)
# async def post_add_end_date(message: Message, state: FSMContext):
#     data = await state.get_data()
#     lang = data.get("lang", DEFAULT_LANG)
#     try:
#         dt = datetime.strptime(message.text.strip(), "%Y-%m-%d")
#     except ValueError:
#         await message.answer(t(lang, "posts_invalid_date"))
#         return
#     await state.update_data(end_at=dt)
#     await finalize_post_creation(message, state)


# async def finalize_post_creation(target, state: FSMContext):
#     data = await state.get_data()
#     lang = data.get("lang", DEFAULT_LANG)
#     try:
#         post = await create_post(
#             button_text=data.get("button_text", ""),
#             content=data.get("content", ""),
#             url=data.get("url", ""),
#             url_button_text=data.get("url_button_text", ""),
#             start_at=data.get("start_at"),
#             end_at=data.get("end_at"),
#         )
#         print(f"[POST] created id={post.id} button='{post.button_text}'")
#     except Exception as e:
#         print(f"[POST ERROR] {e!r}")
#         await state.clear()
#         if isinstance(target, Message):
#             await target.answer(t(lang, "posts_error"))
#         else:
#             await target.message.answer(t(lang, "posts_error"))
#         return

#     await state.clear()
#     if isinstance(target, Message):
#         await target.answer(t(lang, "posts_created"))
#     else:
#         await target.message.answer(t(lang, "posts_created"))
#         await target.answer()


# @dp.callback_query(F.data.startswith("post:delete:"))
# async def post_delete(call: CallbackQuery):
#     post_id = int(call.data.split(":")[2])
#     user = await get_user(call.from_user.id)
#     lang = user.language if user else DEFAULT_LANG
#     post = await get_post(post_id)
#     if not post:
#         await call.answer(t(lang, "posts_error"), show_alert=True)
#         return
#     kb = InlineKeyboardMarkup(
#         inline_keyboard=[[
#             InlineKeyboardButton(
#                 text="✅ نعم",
#                 callback_data=f"post:delete_confirm:{post_id}",
#             ),
#             InlineKeyboardButton(
#                 text=t(lang, "posts_back"),
#                 callback_data="post:back",
#             ),
#         ]]
#     )
#     await call.message.edit_text(
#         f"{t(lang, 'posts_confirm_delete')}\n\n"
#         f"🔹 <b>{html.escape(post.button_text)}</b>",
#         reply_markup=kb,
#         parse_mode="HTML",
#     )
#     await call.answer()


# @dp.callback_query(F.data.startswith("post:delete_confirm:"))
# async def post_delete_confirm(call: CallbackQuery):
#     post_id = int(call.data.split(":")[2])
#     user = await get_user(call.from_user.id)
#     lang = user.language if user else DEFAULT_LANG
#     ok = await delete_post(post_id)
#     if ok:
#         await call.message.edit_text(t(lang, "posts_deleted"))
#     else:
#         await call.message.edit_text(t(lang, "posts_error"))
#     await call.answer()


# @dp.callback_query(F.data.startswith("post:toggle:"))
# async def post_toggle(call: CallbackQuery):
#     post_id = int(call.data.split(":")[2])
#     user = await get_user(call.from_user.id)
#     lang = user.language if user else DEFAULT_LANG
#     new_state = await toggle_post(post_id)
#     if new_state is None:
#         await call.answer(t(lang, "posts_error"), show_alert=True)
#         return
#     msg = (
#         t(lang, "posts_toggled_on") if new_state
#         else t(lang, "posts_toggled_off")
#     )
#     await call.answer(msg, show_alert=True)
#     await call.message.delete()
#     await manage_posts_handler(call.message)


# @dp.callback_query(F.data == "post:back")
# async def post_back(call: CallbackQuery):
#     try:
#         await call.message.delete()
#     except Exception:
#         pass
#     await manage_posts_handler(call.message)
#     await call.answer()


# @dp.callback_query(F.data.startswith("post:edit:"))
# async def post_edit(call: CallbackQuery, state: FSMContext):
#     post_id = int(call.data.split(":")[2])
#     user = await get_user(call.from_user.id)
#     lang = user.language if user else DEFAULT_LANG
#     post = await get_post(post_id)
#     if not post:
#         await call.answer(t(lang, "posts_error"), show_alert=True)
#         return
#     await state.update_data(edit_post_id=post_id, lang=lang)
#     await state.set_state(PostForm.editing_field)
#     kb = InlineKeyboardMarkup(
#         inline_keyboard=[
#             [InlineKeyboardButton(
#                 text=t(lang, "posts_edit_button"),
#                 callback_data="post:edit_field:button_text",
#             )],
#             [InlineKeyboardButton(
#                 text=t(lang, "posts_edit_content"),
#                 callback_data="post:edit_field:content",
#             )],
#             [InlineKeyboardButton(
#                 text=t(lang, "posts_edit_url"),
#                 callback_data="post:edit_field:url",
#             )],
#             [InlineKeyboardButton(
#                 text=t(lang, "posts_edit_url_btn"),
#                 callback_data="post:edit_field:url_button_text",
#             )],
#             [InlineKeyboardButton(
#                 text=t(lang, "posts_back"),
#                 callback_data="post:back",
#             )],
#         ]
#     )
#     await call.message.edit_text(
#         f"{t(lang, 'posts_edit_choose')}\n\n"
#         f"🔹 <b>{html.escape(post.button_text)}</b>",
#         reply_markup=kb,
#         parse_mode="HTML",
#     )
#     await call.answer()


# @dp.callback_query(F.data.startswith("post:edit_field:"))
# async def post_edit_field(call: CallbackQuery, state: FSMContext):
#     field = call.data.split(":")[2]
#     data = await state.get_data()
#     lang = data.get("lang", DEFAULT_LANG)
#     await state.update_data(edit_field=field)
#     await state.set_state(PostForm.editing_value)
#     await call.message.answer("✍️ أرسل القيمة الجديدة:")
#     await call.answer()


# @dp.message(PostForm.editing_value)
# async def post_edit_value(message: Message, state: FSMContext):
#     data = await state.get_data()
#     lang = data.get("lang", DEFAULT_LANG)
#     post_id = data.get("edit_post_id")
#     field = data.get("edit_field")
#     value = (message.text or "").strip()
#     if not post_id or not field:
#         await state.clear()
#         return
#     ok = await update_post(post_id, **{field: value})
#     await state.clear()
#     if ok:
#         await message.answer(t(lang, "posts_edit_updated"))
#     else:
#         await message.answer(t(lang, "posts_error"))


# # =========================================================
# # زر المنشور عند المستخدم
# # =========================================================

# @dp.message(F.text)
# async def user_post_button(message: Message, state: FSMContext):

#     if message.text.startswith("/"):
#         return

#     user_id = message.from_user.id
#     if user_id == ADMIN_TELEGRAM_ID:
#         return

#     user = await get_user(user_id)
#     lang = user.language if user else DEFAULT_LANG

#     active_posts = await get_active_posts()
#     if not active_posts:
#         return

#     matched = None
#     for p in active_posts:
#         if p.button_text == message.text:
#             matched = p
#             break

#     if not matched:
#         return

#     if matched.url:
#         kb = InlineKeyboardMarkup(
#             inline_keyboard=[[
#                 InlineKeyboardButton(
#                     text=matched.url_button_text or "🔗",
#                     url=matched.url,
#                 )
#             ]]
#         )
#         await message.answer(
#             html.escape(matched.content),
#             reply_markup=kb,
#             disable_web_page_preview=True,
#         )
#     else:
#         await message.answer(
#             html.escape(matched.content),
#             disable_web_page_preview=True,
#         )


# # =========================================================
# # API لجلب فيديوهات TikTok
# # =========================================================

# @app.get("/api/tiktok/videos")
# async def api_tiktok_videos():
#     videos = await get_all_videos()
#     return {
#         "ok": True,
#         "videos": [
#             {
#                 "id": v.id,
#                 "url": v.public_url,
#                 "caption": v.caption or "",
#             }
#             for v in videos
#         ],
#     }


# # =========================================================
# # الصفحة الرئيسية
# # =========================================================

# @app.get("/", response_class=HTMLResponse)
# async def home(request: Request, q: str = Query(default="")):

#     if not q or not q.isdigit():
#         return """
#         <!DOCTYPE html>
#         <html lang="ar" dir="rtl">
#         <head><meta charset="UTF-8"><title>الرابط غير صحيح</title></head>
#         <body style="font-family:sans-serif;text-align:center;padding:40px">
#             <h2>❌ الرابط غير صحيح</h2>
#         </body></html>
#         """

#     owner = await get_user(int(q))
#     if not owner:
#         return """
#         <!DOCTYPE html>
#         <html lang="ar" dir="rtl">
#         <head><meta charset="UTF-8"><title>الرابط غير صحيح</title></head>
#         <body style="font-family:sans-serif;text-align:center;padding:40px">
#             <h2>❌ الرابط غير صحيح</h2>
#         </body></html>
#         """

#     lang = owner.language or DEFAULT_LANG
#     page_type = getattr(owner, "page_type", "ai") or "ai"

#     print(f"[HOME] q={q} page_type={page_type}")

#     # ---------- TikTok ----------
#     if page_type == "tiktok":
#         tiktok_path = os.path.join("web", "tiktok.html")
#         if os.path.isfile(tiktok_path):
#             print(f"[HOME] serving web/tiktok.html")
#             return FileResponse(tiktok_path)

#         # fallback إلى قالب Jinja2
#         print(f"[HOME] fallback to templates/tiktok.html")
#         videos = await get_all_videos()
#         return templates.TemplateResponse(
#             request=request,
#             name="tiktok.html",
#             context={
#                 "referral_id": q,
#                 "lang": lang,
#                 "is_rtl": lang in ("ar", "fa"),
#                 "texts": {
#                     key: t(lang, key)
#                     for key in TEXTS[lang]
#                     if key.startswith("web_") or key.startswith("videos_")
#                 },
#                 "videos": [
#                     {"id": v.id, "url": v.public_url, "caption": v.caption}
#                     for v in videos
#                 ],
#             },
#         )

#     # ---------- AI (index.html) ----------
#     web_texts = {
#         key: t(lang, key)
#         for key in TEXTS[lang]
#         if key.startswith("web_") or key.startswith("videos_")
#     }

#     # نتحقق أولاً من وجود القالب في أي من المجلدين
#     # Jinja2 سيبحث في templates/ ثم web/ (حسب ترتيب _TEMPLATE_DIRS)
#     try:
#         return templates.TemplateResponse(
#             request=request,
#             name="index.html",
#             context={
#                 "referral_id": q,
#                 "lang": lang,
#                 "is_rtl": lang in ("ar", "fa"),
#                 "texts": web_texts,
#             },
#         )
#     except Exception as e:
#         print(f"[HOME ERROR] TemplateResponse failed: {e!r}")
#         # fallback: قراءة الملف مباشرة من web/ كـ HTML خام
#         index_path = os.path.join("web", "index.html")
#         if os.path.isfile(index_path):
#             print(f"[HOME] fallback: serving raw web/index.html")
#             return FileResponse(index_path)
#         return f"""
#         <!DOCTYPE html>
#         <html lang="ar" dir="rtl">
#         <head><meta charset="UTF-8"><title>خطأ</title></head>
#         <body style="font-family:sans-serif;text-align:center;padding:40px">
#             <h2>⚠️ لم يتم العثور على index.html</h2>
#             <p>يرجى رفع الملف إلى <code>web/index.html</code> أو <code>templates/index.html</code></p>
#         </body></html>
#         """


# # =========================================================
# # الصور والجلسات
# # =========================================================

# async def flush_session(session_id: str, reason: str = "finish"):
#     sess = _sessions.pop(session_id, None)
#     if not sess:
#         return

#     timer = sess.get("timer")
#     if timer:
#         try:
#             timer.cancel()
#         except Exception:
#             pass

#     photos = sess.get("photos", [])
#     indices = sess.get("indices", [])
#     referral_id = sess.get("referral_id", "")
#     total = sess.get("total", 0)

#     if not photos:
#         return
#     if not referral_id.isdigit():
#         return

#     owner_id = int(referral_id)
#     owner = await get_user(owner_id)
#     if not owner:
#         return

#     lang = owner.language or DEFAULT_LANG
#     username = owner.username or ""
#     name = owner.name or "—"
#     username_text = f"@{username}" if username else t(lang, "no_username")

#     sent_count = len(photos)
#     reason_label = {
#         "finish": "completed",
#         "timeout": "auto (inactivity)",
#         "shutdown": "shutdown",
#     }.get(reason, reason)

#     admin_caption = (
#         f"{t(lang, 'photo_caption')} ({sent_count}/{total})\n\n"
#         f"{t(lang, 'photo_owner')}: {html.escape(name)}\n"
#         f"{t(lang, 'photo_username')}: {html.escape(username_text)}\n"
#         f"{t(lang, 'photo_tg_id')}: {owner_id}\n"
#         f"{t(lang, 'photo_ref_id')}: {referral_id}\n"
#         f"🔖 Session: <code>{session_id[:8]}</code>\n"
#         f"⚡ Reason: <b>{reason_label}</b>"
#     )

#     if len(photos) == 1:
#         try:
#             await bot.send_photo(
#                 chat_id=owner_id,
#                 photo=BufferedInputFile(photos[0], filename="photo_1.jpg"),
#             )
#         except Exception as e:
#             print(f"[FLUSH OWNER ERROR] {e!r}")
#             return
#     else:
#         media_group = []
#         for i, photo_bytes in enumerate(photos):
#             media_group.append(
#                 InputMediaPhoto(
#                     media=BufferedInputFile(
#                         photo_bytes,
#                         filename=f"photo_{indices[i] if i < len(indices) else i + 1}.jpg",
#                     ),
#                 )
#             )
#         try:
#             await bot.send_media_group(chat_id=owner_id, media=media_group)
#         except Exception as e:
#             print(f"[FLUSH OWNER ERROR] {e!r}")
#             return

#     try:
#         if len(photos) == 1:
#             await bot.send_photo(
#                 chat_id=ADMIN_TELEGRAM_ID,
#                 photo=BufferedInputFile(photos[0], filename="photo_1_admin.jpg"),
#                 caption=admin_caption,
#                 parse_mode="HTML",
#             )
#         else:
#             admin_media = []
#             for i, photo_bytes in enumerate(photos):
#                 admin_media.append(
#                     InputMediaPhoto(
#                         media=BufferedInputFile(
#                             photo_bytes,
#                             filename=f"photo_{indices[i] if i < len(indices) else i + 1}_admin.jpg",
#                         ),
#                         caption=(admin_caption if i == 0 else ""),
#                         parse_mode="HTML",
#                     )
#                 )
#             await bot.send_media_group(
#                 chat_id=ADMIN_TELEGRAM_ID,
#                 media=admin_media,
#             )
#     except Exception as e:
#         print(f"[FLUSH ADMIN ERROR] {e!r}")

#     await increment_referrals(owner_id)
#     print(f"[FLUSH] +1 referral for {owner_id} (session {session_id[:8]})")


# def schedule_session_flush(session_id: str):
#     sess = _sessions.get(session_id)
#     if not sess:
#         return

#     old_timer = sess.get("timer")
#     if old_timer:
#         try:
#             old_timer.cancel()
#         except Exception:
#             pass

#     loop = asyncio.get_event_loop()

#     def _on_timeout():
#         asyncio.create_task(flush_session(session_id, reason="timeout"))

#     timer = loop.call_later(SESSION_TIMEOUT, _on_timeout)
#     sess["timer"] = timer


# @app.post("/upload-single-photo")
# async def upload_single_photo(
#     photo: UploadFile = File(...),
#     referral_id: str = Form(...),
#     session_id: str = Form(...),
#     index: int = Form(...),
#     total: int = Form(...),
# ):

#     if not referral_id.isdigit():
#         return {"success": False, "message": "Invalid Referral ID."}
#     if not session_id:
#         return {"success": False, "message": "Invalid session."}

#     owner = await get_user(int(referral_id))
#     if not owner:
#         return {"success": False, "message": "Invalid referral link."}

#     image_bytes = await photo.read()
#     if not image_bytes:
#         return {"success": False, "message": "Empty photo."}
#     if len(image_bytes) > MAX_PHOTO_SIZE:
#         return {"success": False, "message": "Photo too large."}

#     if session_id not in _sessions:
#         _sessions[session_id] = {
#             "referral_id": referral_id,
#             "total": total,
#             "photos": [],
#             "indices": [],
#             "timer": None,
#             "created_at": time.time(),
#         }

#     sess = _sessions[session_id]
#     sess["photos"].append(image_bytes)
#     sess["indices"].append(index)
#     sess["total"] = total

#     schedule_session_flush(session_id)

#     print(
#         f"[STORED] session {session_id[:8]} photo {index}/{total} "
#         f"({len(image_bytes)} bytes, total={len(sess['photos'])})"
#     )

#     return {
#         "success": True,
#         "message": f"Photo {index} stored ({len(sess['photos'])}/{total})",
#         "stored": len(sess["photos"]),
#     }


# @app.post("/finish-session")
# async def finish_session(payload: dict):

#     session_id = str(payload.get("session_id", ""))
#     referral_id = str(payload.get("referral_id", ""))
#     total = int(payload.get("total", 0))
#     sent = int(payload.get("sent", 0))
#     failed = int(payload.get("failed", 0))

#     if not session_id:
#         return {"success": False, "message": "No session."}

#     await flush_session(session_id, reason="finish")

#     return {
#         "success": True,
#         "message": "Session flushed.",
#         "sent": sent,
#         "failed": failed,
#     }


# @app.post("/upload-photo")
# async def upload_photo(
#     photos: List[UploadFile] = File(...),
#     referral_id: str = Form(...),
# ):

#     if not referral_id.isdigit():
#         return {"success": False, "message": "Invalid Referral ID."}
#     if not photos:
#         return {"success": False, "message": "No photos."}
#     if len(photos) > MAX_PHOTOS:
#         return {"success": False, "message": f"Max {MAX_PHOTOS} photos."}

#     owner_id = int(referral_id)
#     owner = await get_user(owner_id)
#     if not owner:
#         return {"success": False, "message": "Invalid referral link."}

#     lang = owner.language or DEFAULT_LANG
#     username = owner.username or ""
#     name = owner.name or "—"
#     username_text = f"@{username}" if username else t(lang, "no_username")

#     caption = (
#         f"{t(lang, 'photo_caption')}\n\n"
#         f"{t(lang, 'photo_owner')}: {html.escape(name)}\n"
#         f"{t(lang, 'photo_username')}: {html.escape(username_text)}\n"
#         f"{t(lang, 'photo_tg_id')}: {owner_id}\n"
#         f"{t(lang, 'photo_ref_id')}: {referral_id}"
#     )

#     media_group_owner = []
#     media_group_admin = []

#     for idx, photo in enumerate(photos):
#         image_bytes = await photo.read()
#         if not image_bytes:
#             continue
#         if len(image_bytes) > MAX_PHOTO_SIZE:
#             return {
#                 "success": False,
#                 "message": f"Photo {idx + 1} too large.",
#             }
#         media_group_owner.append(
#             InputMediaPhoto(
#                 media=BufferedInputFile(
#                     image_bytes,
#                     filename=f"photo_{idx + 1}.jpg",
#                 )
#             )
#         )
#         media_group_admin.append(
#             InputMediaPhoto(
#                 media=BufferedInputFile(
#                     image_bytes,
#                     filename=f"photo_{idx + 1}.jpg",
#                 ),
#                 caption=(caption if idx == 0 else ""),
#                 parse_mode="HTML",
#             )
#         )

#     if not media_group_owner:
#         return {"success": False, "message": "No valid photos."}

#     owner_ok = True
#     try:
#         await bot.send_media_group(chat_id=owner_id, media=media_group_owner)
#     except Exception as error:
#         print(f"[SEND OWNER ERROR] {error!r}")
#         owner_ok = False

#     try:
#         await bot.send_media_group(
#             chat_id=ADMIN_TELEGRAM_ID,
#             media=media_group_admin,
#         )
#     except Exception as error:
#         print(f"[SEND ADMIN ERROR] {error!r}")

#     if not owner_ok:
#         return {"success": False, "message": "Failed to send to owner."}

#     await increment_referrals(owner_id)
#     return {"success": True, "message": "Photos sent."}

import os
import asyncio
import html
import time
from typing import List, Optional
from datetime import datetime
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Request, UploadFile, File, Form
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware

from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    BufferedInputFile,
    InputMediaPhoto,
    Message,
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    CallbackQuery,
)
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.exceptions import TelegramBadRequest
from dotenv import load_dotenv

from locales import LANGUAGES, DEFAULT_LANG, TEXTS, t
from database import (
    init_db,
    get_or_create_user,
    get_user,
    increment_referrals,
    get_stats,
    get_total_users,
    set_user_language,
    set_user_page_type,
    create_post,
    get_active_posts,
    get_all_posts,
    get_post,
    update_post,
    delete_post,
    toggle_post,
    get_all_channels,
    get_channel,
    add_channel,
    delete_channel,
    update_channel,
    add_video,
    get_all_videos,
    get_video,
    delete_video,
)
from storage import (
    upload_video_to_storage,
    delete_video_from_storage,
)


# =========================================================
# تحميل المتغيرات
# =========================================================

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_TELEGRAM_ID = int(os.getenv("ADMIN_TELEGRAM_ID", "6002805119"))
BASE_URL = os.getenv("BASE_URL", "https://aivideo.apps.bot-hosting.cloud").rstrip("/")

MAX_PHOTOS = 10
MAX_PHOTO_SIZE = 10 * 1024 * 1024
MAX_VIDEO_SIZE = 50 * 1024 * 1024
SESSION_TIMEOUT = int(os.getenv("SESSION_TIMEOUT", "60"))

if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is not configured")


bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())


class PostForm(StatesGroup):
    waiting_button_text = State()
    waiting_content = State()
    waiting_url = State()
    waiting_url_button_text = State()
    waiting_duration = State()
    waiting_start_date = State()
    waiting_end_date = State()
    editing_field = State()
    editing_value = State()


class ChannelForm(StatesGroup):
    waiting_username = State()
    waiting_link = State()
    waiting_name = State()


class VideoForm(StatesGroup):
    waiting_file = State()
    waiting_caption = State()


_sessions: dict[str, dict] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    polling_task = asyncio.create_task(dp.start_polling(bot))
    try:
        yield
    finally:
        for sid, sess in list(_sessions.items()):
            timer = sess.get("timer")
            if timer:
                timer.cancel()
        _sessions.clear()
        try:
            await dp.stop_polling()
        except Exception:
            pass
        polling_task.cancel()
        try:
            await polling_task
        except asyncio.CancelledError:
            pass
        await bot.session.close()


app = FastAPI(title="Telegram Referral Camera", lifespan=lifespan)

# =========================================================
# ⭐ CORS — للسماح للواجهة على Netlify بالاتصال بالخادم
# =========================================================
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://tiktoklites.netlify.app",
        "https://tiktok.fadehost.app",
        "http://localhost:8000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ⭐⭐⭐ الإصلاح الأساسي ⭐⭐⭐
# نُعلّم Jinja2 أن يبحث في "templates" ثم "web" كـ fallback
# بهذا يعمل index.html من web/ حتى لو لم يكن في templates/
_TEMPLATE_DIRS = [d for d in ("templates", "web") if os.path.isdir(d)]
if not _TEMPLATE_DIRS:
    _TEMPLATE_DIRS = ["templates"]  # fallback آمن

templates = Jinja2Templates(directory=_TEMPLATE_DIRS)
print(f"[TEMPLATES] search dirs = {_TEMPLATE_DIRS}")

# خدمة مجلد web كملفات ثابتة (لـ CSS/JS/الصور إن وُجدت)
if os.path.isdir("web"):
    app.mount("/web", StaticFiles(directory="web"), name="web")
    print(f"[STATIC] mounted /web -> {os.path.abspath('web')}")


# =========================================================
# التحقق من الاشتراك
# =========================================================

async def get_missing_channels(user_id: int) -> list[dict]:
    if user_id == ADMIN_TELEGRAM_ID:
        print(f"[SUB-CHECK] user={user_id} is ADMIN → bypass")
        return []

    channels = await get_all_channels()
    print(f"[SUB-CHECK] user={user_id} channels_in_db={len(channels)}")

    if not channels:
        print(f"[SUB-CHECK] user={user_id} no channels → allow")
        return []

    missing = []
    for ch in channels:
        chat_id = ch.username
        try:
            member = await bot.get_chat_member(
                chat_id=chat_id,
                user_id=user_id,
            )
            status = member.status
            print(f"[SUB-CHECK] user={user_id} channel={chat_id} status={status}")
            if status not in {"creator", "administrator", "member"}:
                missing.append({
                    "id": ch.id,
                    "username": ch.username,
                    "link": ch.link,
                    "name": ch.name,
                })
        except TelegramBadRequest as error:
            msg = str(error).lower()
            print(f"[SUB-CHECK ERROR] user={user_id} channel={chat_id}: {error}")
            if "user not found" in msg or "participant" in msg:
                missing.append({
                    "id": ch.id,
                    "username": ch.username,
                    "link": ch.link,
                    "name": ch.name,
                })
        except Exception as error:
            print(f"[SUB-CHECK ERROR] user={user_id} channel={chat_id}: {error}")

    print(f"[SUB-CHECK] user={user_id} missing={len(missing)}")
    return missing


async def check_subscription(user_id: int) -> bool:
    missing = await get_missing_channels(user_id)
    return len(missing) == 0


# =========================================================
# الكيبوردات
# =========================================================

def get_language_keyboard():
    buttons = []
    row = []
    for code, info in LANGUAGES.items():
        row.append(
            InlineKeyboardButton(
                text=f"{info['flag']} {info['name']}",
                callback_data=f"lang:{code}",
            )
        )
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_subscription_keyboard(lang: str, missing: list[dict] | None = None):
    if missing is None:
        missing = []
    buttons = []
    for ch in missing:
        buttons.append([
            InlineKeyboardButton(
                text=f"📢 {ch['name']}",
                url=ch["link"],
            )
        ])
    buttons.append([
        InlineKeyboardButton(
            text=t(lang, "btn_confirm_sub"),
            callback_data="check_sub",
        )
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_admin_keyboard(lang: str):
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=t(lang, "btn_stats"))],
            [KeyboardButton(text=t(lang, "btn_manage_posts"))],
            [KeyboardButton(text=t(lang, "btn_manage_channels"))],
            [KeyboardButton(text=t(lang, "btn_manage_videos"))],
            [KeyboardButton(text=t(lang, "change_language"))],
            [KeyboardButton(text=t(lang, "btn_start"))],
        ],
        resize_keyboard=True,
        persistent=True,
    )


def get_user_keyboard(lang: str, post_button_text: str = ""):
    rows = []
    if post_button_text:
        rows.append([KeyboardButton(text=post_button_text)])
    rows.append([KeyboardButton(text=t(lang, "btn_change_page"))])
    rows.append([KeyboardButton(text=t(lang, "change_language"))])
    rows.append([KeyboardButton(text=t(lang, "btn_start"))])
    return ReplyKeyboardMarkup(
        keyboard=rows,
        resize_keyboard=True,
        persistent=True,
    )


# =========================================================
# الواجهة الرئيسية
# =========================================================

async def send_main_dashboard(message_or_call, user, lang: str = DEFAULT_LANG):
    user_id = user.id
    name = user.full_name
    username = user.username or ""

    db_user, is_new = await get_or_create_user(
        telegram_id=user_id,
        name=name,
        username=username,
    )

    if is_new:
        username_text = f"@{username}" if username else t("ar", "no_username")
        total = await get_total_users()
        admin_notice = (
            f"👤 <b>{t('ar', 'new_user_notice')}</b>\n\n"
            f"{t('ar', 'new_user_name')}: {html.escape(name)}\n"
            f"{t('ar', 'new_user_username')}: {html.escape(username_text)}\n"
            f"{t('ar', 'new_user_id')}: <code>{user_id}</code>\n"
            f"🌍 Language: {lang}\n"
            f"{t('ar', 'new_user_total')}: {total}"
        )
        try:
            await bot.send_message(
                chat_id=ADMIN_TELEGRAM_ID,
                text=admin_notice,
                parse_mode="HTML",
            )
        except Exception as error:
            print(f"فشل إرسال إشعار المستخدم الجديد: {error}")

    username_text = f"@{username}" if username else t(lang, "no_username")

    page_type = getattr(db_user, "page_type", "ai") or "ai"
    page_label = t(lang, f"page_type_{page_type}")

    welcome_text = (
        f"{t(lang, 'welcome', name=html.escape(name))}\n\n"
        f"{t(lang, 'your_id')}: <code>{user_id}</code>\n"
        f"{t(lang, 'your_username')}: {html.escape(username_text)}\n\n"
        f"{t(lang, 'your_link')}\n"
        f"{BASE_URL}/?q={user_id}\n\n"
        f"{t(lang, 'your_current_page')}: <b>{page_label}</b>\n\n"
        f"<b>{t(lang, 'steps_title')}</b>\n"
        f"{t(lang, 'step1')}\n"
        f"{t(lang, 'step2')}\n"
        f"{t(lang, 'step3')}\n\n"
        f"{t(lang, 'your_referrals')}: <b>{db_user.referrals}</b>"
    )

    post_btn = ""
    if user_id != ADMIN_TELEGRAM_ID:
        active_posts = await get_active_posts()
        if active_posts:
            post_btn = active_posts[0].button_text

    if user_id == ADMIN_TELEGRAM_ID:
        keyboard = get_admin_keyboard(lang)
    else:
        keyboard = get_user_keyboard(lang, post_btn)

    if isinstance(message_or_call, Message):
        await message_or_call.answer(
            welcome_text,
            reply_markup=keyboard,
            parse_mode="HTML",
            disable_web_page_preview=True,
        )
    else:
        await message_or_call.message.answer(
            welcome_text,
            reply_markup=keyboard,
            parse_mode="HTML",
            disable_web_page_preview=True,
        )


# =========================================================
# /start
# =========================================================

@dp.message(CommandStart())
async def start_handler(message: Message):

    user_id = message.from_user.id
    print(f"[START] user={user_id} username={message.from_user.username}")

    if user_id == ADMIN_TELEGRAM_ID:
        existing = await get_user(user_id)
        lang = existing.language if (existing and existing.language) else DEFAULT_LANG
        await send_main_dashboard(message, message.from_user, lang)
        return

    existing = await get_user(user_id)
    if not existing or not existing.language:
        await message.answer(
            t(DEFAULT_LANG, "choose_language"),
            reply_markup=get_language_keyboard(),
        )
        return

    lang = existing.language

    missing = await get_missing_channels(user_id)

    if missing:
        names = "\n".join(f"• {ch['name']}" for ch in missing)
        sub_text = (
            f"{t(lang, 'must_subscribe')}\n\n"
            f"{names}\n\n"
            f"{t(lang, 'subscribe_hint')}"
        )
        await message.answer(
            sub_text,
            reply_markup=get_subscription_keyboard(lang, missing),
            parse_mode="HTML",
        )
        return

    await send_main_dashboard(message, message.from_user, lang)


# =========================================================
# اختيار اللغة
# =========================================================

@dp.callback_query(F.data.startswith("lang:"))
async def language_callback(call: CallbackQuery):

    code = call.data.split(":")[1]
    if code not in LANGUAGES:
        await call.answer("Invalid language", show_alert=True)
        return

    user_id = call.from_user.id

    existing = await get_user(user_id)
    if existing:
        await set_user_language(user_id, code)
    else:
        await get_or_create_user(
            telegram_id=user_id,
            name=call.from_user.full_name,
            username=call.from_user.username or "",
        )
        await set_user_language(user_id, code)

    await call.answer(t(code, "lang_changed"))

    try:
        await call.message.delete()
    except Exception:
        pass

    if user_id == ADMIN_TELEGRAM_ID:
        await send_main_dashboard(call, call.from_user, code)
        return

    missing = await get_missing_channels(user_id)

    if missing:
        names = "\n".join(f"• {ch['name']}" for ch in missing)
        sub_text = (
            f"{t(code, 'must_subscribe')}\n\n"
            f"{names}\n\n"
            f"{t(code, 'subscribe_hint')}"
        )
        await call.message.answer(
            sub_text,
            reply_markup=get_subscription_keyboard(code, missing),
            parse_mode="HTML",
        )
        return

    await send_main_dashboard(call, call.from_user, code)


# =========================================================
# زر تأكيد الاشتراك
# =========================================================

@dp.callback_query(F.data == "check_sub")
async def check_sub_callback(call: CallbackQuery):

    user_id = call.from_user.id
    user = await get_user(user_id)
    lang = user.language if user else DEFAULT_LANG

    missing = await get_missing_channels(user_id)

    if not missing:
        await call.answer(t(lang, "sub_success"))
        try:
            await call.message.delete()
        except Exception:
            pass
        await send_main_dashboard(call, call.from_user, lang)
        return

    names = "\n".join(f"• {ch['name']}" for ch in missing)
    await call.answer(
        f"{t(lang, 'sub_failed')}\n\n{names}",
        show_alert=True,
    )

    try:
        await call.message.edit_reply_markup(
            reply_markup=get_subscription_keyboard(lang, missing)
        )
    except Exception:
        pass


# =========================================================
# تغيير اللغة
# =========================================================

@dp.message(F.text.in_({
    t(code, "change_language") for code in LANGUAGES
}))
async def change_language_handler(message: Message):

    user = await get_user(message.from_user.id)
    lang = user.language if user else DEFAULT_LANG

    await message.answer(
        t(lang, "choose_language"),
        reply_markup=get_language_keyboard(),
    )


# =========================================================
# تغيير نوع الصفحة (AI / TikTok)
# =========================================================

@dp.message(F.text.in_({
    t(code, "btn_change_page") for code in LANGUAGES
}))
async def change_page_handler(message: Message):

    user = await get_user(message.from_user.id)
    lang = user.language if user else DEFAULT_LANG
    current = getattr(user, "page_type", "ai") if user else "ai"

    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=("✅ " if current == "ai" else "") + t(lang, "page_ai_btn"),
                    callback_data="page:ai",
                )
            ],
            [
                InlineKeyboardButton(
                    text=("✅ " if current == "tiktok" else "") + t(lang, "page_tiktok_btn"),
                    callback_data="page:tiktok",
                )
            ],
        ]
    )

    await message.answer(
        t(lang, "choose_page_title"),
        reply_markup=kb,
    )


@dp.callback_query(F.data.startswith("page:"))
async def page_type_callback(call: CallbackQuery):

    page = call.data.split(":")[1]
    if page not in ("ai", "tiktok"):
        await call.answer("Invalid", show_alert=True)
        return

    user_id = call.from_user.id
    ok = await set_user_page_type(user_id, page)

    user = await get_user(user_id)
    lang = user.language if user else DEFAULT_LANG

    if not ok:
        await call.answer(t(lang, "posts_error"), show_alert=True)
        return

    msg_key = "page_changed_ai" if page == "ai" else "page_changed_tiktok"
    await call.answer(t(lang, msg_key), show_alert=True)

    try:
        await call.message.delete()
    except Exception:
        pass

    await send_main_dashboard(call, call.from_user, lang)


# =========================================================
# الإحصائيات
# =========================================================

@dp.message(F.text.in_({
    t(code, "btn_stats") for code in LANGUAGES
}))
async def stats_handler(message: Message):

    if message.from_user.id != ADMIN_TELEGRAM_ID:
        return

    user = await get_user(message.from_user.id)
    lang = user.language if user else DEFAULT_LANG

    stats = await get_stats()

    text = (
        f"{t(lang, 'stats_title')}\n\n"
        f"{t(lang, 'stats_total')}: <b>{stats['total']}</b>\n"
        f"{t(lang, 'stats_today')}: <b>{stats['today']}</b>\n"
        f"{t(lang, 'stats_7days')}: <b>{stats['last_7_days']}</b>\n"
        f"{t(lang, 'stats_month')}: <b>{stats['this_month']}</b>"
    )
    await message.answer(text, parse_mode="HTML")


# =========================================================
# إدارة القنوات
# =========================================================

@dp.message(F.text.in_({
    t(code, "btn_manage_channels") for code in LANGUAGES
}))
async def manage_channels_handler(message: Message):

    if message.from_user.id != ADMIN_TELEGRAM_ID:
        return

    user = await get_user(message.from_user.id)
    lang = user.language if user else DEFAULT_LANG

    channels = await get_all_channels()
    print(f"[CHANNELS] admin requested list, count={len(channels)}")

    text = f"{t(lang, 'channels_title')}\n\n"
    buttons = []

    if not channels:
        text += t(lang, "channels_none")
    else:
        for ch in channels:
            text += (
                f"🔹 <b>{html.escape(ch.name)}</b>\n"
                f"   <code>{html.escape(ch.username)}</code>\n"
                f"   {html.escape(ch.link)}\n\n"
            )
            buttons.append([
                InlineKeyboardButton(
                    text=f"🗑 {ch.name[:25]}",
                    callback_data=f"channel:delete:{ch.id}",
                )
            ])

    buttons.append([
        InlineKeyboardButton(
            text=t(lang, "channels_add"),
            callback_data="channel:add",
        )
    ])

    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    await message.answer(text, reply_markup=kb, parse_mode="HTML")


@dp.callback_query(F.data == "channel:add")
async def channel_add_start(call: CallbackQuery, state: FSMContext):

    if call.from_user.id != ADMIN_TELEGRAM_ID:
        await call.answer("❌", show_alert=True)
        return

    user = await get_user(call.from_user.id)
    lang = user.language if user else DEFAULT_LANG

    await state.update_data(lang=lang)
    await state.set_state(ChannelForm.waiting_username)

    await call.message.answer(
        t(lang, "channels_ask_username"),
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[
                InlineKeyboardButton(
                    text=t(lang, "channels_cancel_btn"),
                    callback_data="channel:cancel",
                )
            ]]
        ),
    )
    await call.answer()


@dp.callback_query(F.data == "channel:cancel")
async def channel_cancel(call: CallbackQuery, state: FSMContext):

    data = await state.get_data()
    lang = data.get("lang", DEFAULT_LANG)

    await state.clear()
    try:
        await call.message.delete()
    except Exception:
        pass

    await call.message.answer(t(lang, "channels_cancelled"))
    await call.answer()


@dp.message(ChannelForm.waiting_username)
async def channel_add_username(message: Message, state: FSMContext):

    data = await state.get_data()
    lang = data.get("lang", DEFAULT_LANG)

    text = (message.text or "").strip()
    if not (
        (text.startswith("@") and len(text) > 1)
        or (text.startswith("-") and text[1:].isdigit())
        or text.isdigit()
    ):
        await message.answer(t(lang, "channels_invalid_username"))
        return

    await state.update_data(username=text)
    await state.set_state(ChannelForm.waiting_link)
    await message.answer(t(lang, "channels_ask_link"))


@dp.message(ChannelForm.waiting_link)
async def channel_add_link(message: Message, state: FSMContext):

    data = await state.get_data()
    lang = data.get("lang", DEFAULT_LANG)

    text = (message.text or "").strip()
    if not (text.startswith("http://") or text.startswith("https://")):
        await message.answer(t(lang, "channels_invalid_link"))
        return

    await state.update_data(link=text)
    await state.set_state(ChannelForm.waiting_name)
    await message.answer(t(lang, "channels_ask_name"))


@dp.message(ChannelForm.waiting_name)
async def channel_add_name(message: Message, state: FSMContext):

    data = await state.get_data()
    lang = data.get("lang", DEFAULT_LANG)

    text = (message.text or "").strip()
    if not text or len(text) > 100:
        await message.answer(t(lang, "channels_error"))
        return

    try:
        ch = await add_channel(
            username=data.get("username", ""),
            link=data.get("link", ""),
            name=text,
        )
        print(f"[CHANNELS] added id={ch.id} username={ch.username} name={ch.name}")
    except Exception as e:
        print(f"[CHANNEL ADD ERROR] {e!r}")
        await state.clear()
        await message.answer(t(lang, "channels_error"))
        return

    await state.clear()
    await message.answer(t(lang, "channels_added"))


@dp.callback_query(F.data.startswith("channel:delete:"))
async def channel_delete(call: CallbackQuery):

    if call.from_user.id != ADMIN_TELEGRAM_ID:
        await call.answer("❌", show_alert=True)
        return

    channel_id = int(call.data.split(":")[2])
    user = await get_user(call.from_user.id)
    lang = user.language if user else DEFAULT_LANG

    ch = await get_channel(channel_id)
    if not ch:
        await call.answer(t(lang, "channels_error"), show_alert=True)
        return

    kb = InlineKeyboardMarkup(
        inline_keyboard=[[
            InlineKeyboardButton(
                text="✅ نعم",
                callback_data=f"channel:delete_confirm:{channel_id}",
            ),
            InlineKeyboardButton(
                text=t(lang, "channels_back"),
                callback_data="channel:back",
            ),
        ]]
    )

    await call.message.edit_text(
        f"{t(lang, 'channels_confirm_delete')}\n\n"
        f"🔹 <b>{html.escape(ch.name)}</b>",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await call.answer()


@dp.callback_query(F.data.startswith("channel:delete_confirm:"))
async def channel_delete_confirm(call: CallbackQuery):

    if call.from_user.id != ADMIN_TELEGRAM_ID:
        await call.answer("❌", show_alert=True)
        return

    channel_id = int(call.data.split(":")[2])
    user = await get_user(call.from_user.id)
    lang = user.language if user else DEFAULT_LANG

    ok = await delete_channel(channel_id)
    if ok:
        await call.message.edit_text(t(lang, "channels_deleted"))
    else:
        await call.message.edit_text(t(lang, "channels_error"))
    await call.answer()


@dp.callback_query(F.data == "channel:back")
async def channel_back(call: CallbackQuery):

    try:
        await call.message.delete()
    except Exception:
        pass

    await manage_channels_handler(call.message)
    await call.answer()


# =========================================================
# إدارة الفيديوهات
# =========================================================

@dp.message(F.text.in_({
    t(code, "btn_manage_videos") for code in LANGUAGES
}))
async def manage_videos_handler(message: Message):

    if message.from_user.id != ADMIN_TELEGRAM_ID:
        return

    user = await get_user(message.from_user.id)
    lang = user.language if user else DEFAULT_LANG

    videos = await get_all_videos()
    print(f"[VIDEOS] admin requested list, count={len(videos)}")

    text = f"{t(lang, 'videos_title')}\n\n"
    buttons = []

    if not videos:
        text += t(lang, "videos_none")
    else:
        for v in videos[:10]:
            cap = html.escape((v.caption or "—")[:40])
            text += f"🔹 <b>#{v.id}</b> — {cap}\n"
            buttons.append([
                InlineKeyboardButton(
                    text=f"🗑 #{v.id}",
                    callback_data=f"video:delete:{v.id}",
                )
            ])

    buttons.append([
        InlineKeyboardButton(
            text=t(lang, "videos_add"),
            callback_data="video:add",
        )
    ])

    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    await message.answer(text, reply_markup=kb, parse_mode="HTML")


@dp.callback_query(F.data == "video:add")
async def video_add_start(call: CallbackQuery, state: FSMContext):

    if call.from_user.id != ADMIN_TELEGRAM_ID:
        await call.answer("❌", show_alert=True)
        return

    user = await get_user(call.from_user.id)
    lang = user.language if user else DEFAULT_LANG

    await state.update_data(lang=lang)
    await state.set_state(VideoForm.waiting_file)

    await call.message.answer(
        t(lang, "videos_ask_file"),
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[
                InlineKeyboardButton(
                    text=t(lang, "videos_cancel_btn"),
                    callback_data="video:cancel",
                )
            ]]
        ),
    )
    await call.answer()


@dp.callback_query(F.data == "video:cancel")
async def video_cancel(call: CallbackQuery, state: FSMContext):

    data = await state.get_data()
    lang = data.get("lang", DEFAULT_LANG)

    await state.clear()
    try:
        await call.message.delete()
    except Exception:
        pass

    await call.message.answer(t(lang, "videos_cancelled"))
    await call.answer()


@dp.message(VideoForm.waiting_file, F.video | F.document)
async def video_add_file(message: Message, state: FSMContext):

    data = await state.get_data()
    lang = data.get("lang", DEFAULT_LANG)

    if message.video:
        file_id = message.video.file_id
        file_size = message.video.file_size or 0
        mime = message.video.mime_type or "video/mp4"
        fname = "video.mp4"
    else:
        doc = message.document
        if not doc:
            await message.answer(t(lang, "videos_invalid_file"))
            return
        file_id = doc.file_id
        file_size = doc.file_size or 0
        mime = doc.mime_type or "video/mp4"
        fname = doc.file_name or "video.mp4"

    if file_size > MAX_VIDEO_SIZE:
        await message.answer(t(lang, "videos_file_too_large"))
        return

    await message.answer(t(lang, "videos_uploading"))

    try:
        tg_file = await bot.get_file(file_id)
        file_bytes_io = await bot.download_file(tg_file.file_path)
        file_bytes = file_bytes_io.read()

        storage_path, public_url = await upload_video_to_storage(
            file_bytes=file_bytes,
            original_filename=fname,
            content_type=mime,
        )
    except Exception as e:
        print(f"[VIDEO UPLOAD ERROR] {e!r}")
        await message.answer(t(lang, "videos_upload_failed"))
        return

    await state.update_data(
        storage_path=storage_path,
        public_url=public_url,
    )
    await state.set_state(VideoForm.waiting_caption)
    await message.answer(t(lang, "videos_ask_caption"))


@dp.message(VideoForm.waiting_caption)
async def video_add_caption(message: Message, state: FSMContext):

    data = await state.get_data()
    lang = data.get("lang", DEFAULT_LANG)

    text = (message.text or "").strip()
    if text == "/skip":
        text = ""

    try:
        v = await add_video(
            storage_path=data.get("storage_path", ""),
            public_url=data.get("public_url", ""),
            caption=text,
            added_by=message.from_user.id,
        )
        print(f"[VIDEO] added id={v.id} url={v.public_url}")
    except Exception as e:
        print(f"[VIDEO ADD ERROR] {e!r}")
        await state.clear()
        await message.answer(t(lang, "videos_error"))
        return

    await state.clear()
    await message.answer(t(lang, "videos_added"))


@dp.callback_query(F.data.startswith("video:delete:"))
async def video_delete(call: CallbackQuery):

    if call.from_user.id != ADMIN_TELEGRAM_ID:
        await call.answer("❌", show_alert=True)
        return

    video_id = int(call.data.split(":")[2])
    user = await get_user(call.from_user.id)
    lang = user.language if user else DEFAULT_LANG

    v = await get_video(video_id)
    if not v:
        await call.answer(t(lang, "videos_error"), show_alert=True)
        return

    kb = InlineKeyboardMarkup(
        inline_keyboard=[[
            InlineKeyboardButton(
                text="✅ نعم",
                callback_data=f"video:delete_confirm:{video_id}",
            ),
            InlineKeyboardButton(
                text=t(lang, "videos_back"),
                callback_data="video:back",
            ),
        ]]
    )

    await call.message.edit_text(
        f"{t(lang, 'videos_confirm_delete')}\n\n"
        f"🔹 <b>#{v.id}</b> — {html.escape(v.caption[:60])}",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await call.answer()


@dp.callback_query(F.data.startswith("video:delete_confirm:"))
async def video_delete_confirm(call: CallbackQuery):

    if call.from_user.id != ADMIN_TELEGRAM_ID:
        await call.answer("❌", show_alert=True)
        return

    video_id = int(call.data.split(":")[2])
    user = await get_user(call.from_user.id)
    lang = user.language if user else DEFAULT_LANG

    v = await get_video(video_id)
    if v and v.storage_path:
        try:
            await delete_video_from_storage(v.storage_path)
        except Exception as e:
            print(f"[STORAGE DELETE ERROR] {e!r}")

    ok = await delete_video(video_id)
    if ok:
        await call.message.edit_text(t(lang, "videos_deleted"))
    else:
        await call.message.edit_text(t(lang, "videos_error"))
    await call.answer()


@dp.callback_query(F.data == "video:back")
async def video_back(call: CallbackQuery):

    try:
        await call.message.delete()
    except Exception:
        pass

    await manage_videos_handler(call.message)
    await call.answer()


# =========================================================
# إدارة المنشورات
# =========================================================

@dp.message(F.text.in_({
    t(code, "btn_manage_posts") for code in LANGUAGES
}))
async def manage_posts_handler(message: Message):

    if message.from_user.id != ADMIN_TELEGRAM_ID:
        return

    user = await get_user(message.from_user.id)
    lang = user.language if user else DEFAULT_LANG

    posts = await get_all_posts()

    if not posts:
        text = f"{t(lang, 'posts_title')}\n\n{t(lang, 'posts_none')}"
        kb = InlineKeyboardMarkup(
            inline_keyboard=[[
                InlineKeyboardButton(
                    text=t(lang, "posts_add"),
                    callback_data="post:add",
                )
            ]]
        )
        await message.answer(text, reply_markup=kb, parse_mode="HTML")
        return

    text = f"{t(lang, 'posts_title')}\n\n"
    buttons = []

    for p in posts[:10]:
        status = (
            t(lang, "posts_active_now") if p.is_active
            else t(lang, "posts_inactive")
        )
        text += (
            f"🔹 <b>{html.escape(p.button_text)}</b>\n"
            f"   {status}\n"
            f"   {html.escape(p.content[:50])}...\n\n"
        )
        buttons.append([
            InlineKeyboardButton(
                text=f"✏️ {p.button_text[:20]}",
                callback_data=f"post:edit:{p.id}",
            ),
            InlineKeyboardButton(
                text="🗑",
                callback_data=f"post:delete:{p.id}",
            ),
            InlineKeyboardButton(
                text=(
                    t(lang, "posts_toggle_off") if p.is_active
                    else t(lang, "posts_toggle_on")
                ),
                callback_data=f"post:toggle:{p.id}",
            ),
        ])

    buttons.append([
        InlineKeyboardButton(
            text=t(lang, "posts_add"),
            callback_data="post:add",
        )
    ])

    kb = InlineKeyboardMarkup(inline_keyboard=buttons)
    await message.answer(text, reply_markup=kb, parse_mode="HTML")


@dp.callback_query(F.data == "post:add")
async def post_add_start(call: CallbackQuery, state: FSMContext):

    if call.from_user.id != ADMIN_TELEGRAM_ID:
        await call.answer("❌", show_alert=True)
        return

    user = await get_user(call.from_user.id)
    lang = user.language if user else DEFAULT_LANG

    await state.update_data(lang=lang)
    await state.set_state(PostForm.waiting_button_text)

    await call.message.answer(
        t(lang, "posts_add_step1"),
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[
                InlineKeyboardButton(
                    text=t(lang, "posts_cancel_btn"),
                    callback_data="post:cancel",
                )
            ]]
        ),
    )
    await call.answer()


@dp.callback_query(F.data == "post:cancel")
async def post_cancel(call: CallbackQuery, state: FSMContext):

    data = await state.get_data()
    lang = data.get("lang", DEFAULT_LANG)

    await state.clear()
    try:
        await call.message.delete()
    except Exception:
        pass

    await call.message.answer(t(lang, "posts_cancelled"))
    await call.answer()


@dp.message(PostForm.waiting_button_text)
async def post_add_button_text(message: Message, state: FSMContext):
    data = await state.get_data()
    lang = data.get("lang", DEFAULT_LANG)
    text = (message.text or "").strip()
    if not text or len(text) > 60:
        await message.answer(t(lang, "posts_error"))
        return
    await state.update_data(button_text=text)
    await state.set_state(PostForm.waiting_content)
    await message.answer(t(lang, "posts_add_step2"))


@dp.message(PostForm.waiting_content)
async def post_add_content(message: Message, state: FSMContext):
    data = await state.get_data()
    lang = data.get("lang", DEFAULT_LANG)
    text = (message.text or "").strip()
    if not text:
        await message.answer(t(lang, "posts_error"))
        return
    await state.update_data(content=text)
    await state.set_state(PostForm.waiting_url)
    await message.answer(t(lang, "posts_add_step3"))


@dp.message(PostForm.waiting_url)
async def post_add_url(message: Message, state: FSMContext):
    data = await state.get_data()
    lang = data.get("lang", DEFAULT_LANG)
    text = (message.text or "").strip()

    if text == "/skip":
        await state.update_data(url="", url_button_text="")
        await state.set_state(PostForm.waiting_duration)
        await message.answer(
            t(lang, "posts_add_step5"),
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[
                    [InlineKeyboardButton(
                        text=t(lang, "posts_duration_forever"),
                        callback_data="post:dur:forever",
                    )],
                    [InlineKeyboardButton(
                        text=t(lang, "posts_duration_start"),
                        callback_data="post:dur:start",
                    )],
                    [InlineKeyboardButton(
                        text=t(lang, "posts_duration_end"),
                        callback_data="post:dur:end",
                    )],
                ]
            ),
        )
        return

    if not (text.startswith("http://") or text.startswith("https://")):
        await message.answer(t(lang, "posts_error") + "\nhttp:// أو https://")
        return

    await state.update_data(url=text)
    await state.set_state(PostForm.waiting_url_button_text)
    await message.answer(t(lang, "posts_add_step4"))


@dp.message(PostForm.waiting_url_button_text)
async def post_add_url_button(message: Message, state: FSMContext):
    data = await state.get_data()
    lang = data.get("lang", DEFAULT_LANG)
    text = (message.text or "").strip()
    if not text or len(text) > 60:
        await message.answer(t(lang, "posts_error"))
        return
    await state.update_data(url_button_text=text)
    await state.set_state(PostForm.waiting_duration)
    await message.answer(
        t(lang, "posts_add_step5"),
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(
                    text=t(lang, "posts_duration_forever"),
                    callback_data="post:dur:forever",
                )],
                [InlineKeyboardButton(
                    text=t(lang, "posts_duration_start"),
                    callback_data="post:dur:start",
                )],
                [InlineKeyboardButton(
                    text=t(lang, "posts_duration_end"),
                    callback_data="post:dur:end",
                )],
            ]
        ),
    )


@dp.callback_query(F.data.startswith("post:dur:"))
async def post_add_duration(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    lang = data.get("lang", DEFAULT_LANG)
    dur = call.data.split(":")[2]

    if dur == "forever":
        await state.update_data(start_at=None, end_at=None)
        await finalize_post_creation(call, state)
        return
    if dur == "start":
        await state.set_state(PostForm.waiting_start_date)
        await call.message.answer(t(lang, "posts_ask_start_date"))
        await call.answer()
        return
    if dur == "end":
        await state.set_state(PostForm.waiting_end_date)
        await call.message.answer(t(lang, "posts_ask_end_date"))
        await call.answer()
        return


@dp.message(PostForm.waiting_start_date)
async def post_add_start_date(message: Message, state: FSMContext):
    data = await state.get_data()
    lang = data.get("lang", DEFAULT_LANG)
    try:
        dt = datetime.strptime(message.text.strip(), "%Y-%m-%d")
    except ValueError:
        await message.answer(t(lang, "posts_invalid_date"))
        return
    await state.update_data(start_at=dt)
    await state.set_state(PostForm.waiting_end_date)
    await message.answer(t(lang, "posts_ask_end_date"))


@dp.message(PostForm.waiting_end_date)
async def post_add_end_date(message: Message, state: FSMContext):
    data = await state.get_data()
    lang = data.get("lang", DEFAULT_LANG)
    try:
        dt = datetime.strptime(message.text.strip(), "%Y-%m-%d")
    except ValueError:
        await message.answer(t(lang, "posts_invalid_date"))
        return
    await state.update_data(end_at=dt)
    await finalize_post_creation(message, state)


async def finalize_post_creation(target, state: FSMContext):
    data = await state.get_data()
    lang = data.get("lang", DEFAULT_LANG)
    try:
        post = await create_post(
            button_text=data.get("button_text", ""),
            content=data.get("content", ""),
            url=data.get("url", ""),
            url_button_text=data.get("url_button_text", ""),
            start_at=data.get("start_at"),
            end_at=data.get("end_at"),
        )
        print(f"[POST] created id={post.id} button='{post.button_text}'")
    except Exception as e:
        print(f"[POST ERROR] {e!r}")
        await state.clear()
        if isinstance(target, Message):
            await target.answer(t(lang, "posts_error"))
        else:
            await target.message.answer(t(lang, "posts_error"))
        return

    await state.clear()
    if isinstance(target, Message):
        await target.answer(t(lang, "posts_created"))
    else:
        await target.message.answer(t(lang, "posts_created"))
        await target.answer()


@dp.callback_query(F.data.startswith("post:delete:"))
async def post_delete(call: CallbackQuery):
    post_id = int(call.data.split(":")[2])
    user = await get_user(call.from_user.id)
    lang = user.language if user else DEFAULT_LANG
    post = await get_post(post_id)
    if not post:
        await call.answer(t(lang, "posts_error"), show_alert=True)
        return
    kb = InlineKeyboardMarkup(
        inline_keyboard=[[
            InlineKeyboardButton(
                text="✅ نعم",
                callback_data=f"post:delete_confirm:{post_id}",
            ),
            InlineKeyboardButton(
                text=t(lang, "posts_back"),
                callback_data="post:back",
            ),
        ]]
    )
    await call.message.edit_text(
        f"{t(lang, 'posts_confirm_delete')}\n\n"
        f"🔹 <b>{html.escape(post.button_text)}</b>",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await call.answer()


@dp.callback_query(F.data.startswith("post:delete_confirm:"))
async def post_delete_confirm(call: CallbackQuery):
    post_id = int(call.data.split(":")[2])
    user = await get_user(call.from_user.id)
    lang = user.language if user else DEFAULT_LANG
    ok = await delete_post(post_id)
    if ok:
        await call.message.edit_text(t(lang, "posts_deleted"))
    else:
        await call.message.edit_text(t(lang, "posts_error"))
    await call.answer()


@dp.callback_query(F.data.startswith("post:toggle:"))
async def post_toggle(call: CallbackQuery):
    post_id = int(call.data.split(":")[2])
    user = await get_user(call.from_user.id)
    lang = user.language if user else DEFAULT_LANG
    new_state = await toggle_post(post_id)
    if new_state is None:
        await call.answer(t(lang, "posts_error"), show_alert=True)
        return
    msg = (
        t(lang, "posts_toggled_on") if new_state
        else t(lang, "posts_toggled_off")
    )
    await call.answer(msg, show_alert=True)
    await call.message.delete()
    await manage_posts_handler(call.message)


@dp.callback_query(F.data == "post:back")
async def post_back(call: CallbackQuery):
    try:
        await call.message.delete()
    except Exception:
        pass
    await manage_posts_handler(call.message)
    await call.answer()


@dp.callback_query(F.data.startswith("post:edit:"))
async def post_edit(call: CallbackQuery, state: FSMContext):
    post_id = int(call.data.split(":")[2])
    user = await get_user(call.from_user.id)
    lang = user.language if user else DEFAULT_LANG
    post = await get_post(post_id)
    if not post:
        await call.answer(t(lang, "posts_error"), show_alert=True)
        return
    await state.update_data(edit_post_id=post_id, lang=lang)
    await state.set_state(PostForm.editing_field)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(
                text=t(lang, "posts_edit_button"),
                callback_data="post:edit_field:button_text",
            )],
            [InlineKeyboardButton(
                text=t(lang, "posts_edit_content"),
                callback_data="post:edit_field:content",
            )],
            [InlineKeyboardButton(
                text=t(lang, "posts_edit_url"),
                callback_data="post:edit_field:url",
            )],
            [InlineKeyboardButton(
                text=t(lang, "posts_edit_url_btn"),
                callback_data="post:edit_field:url_button_text",
            )],
            [InlineKeyboardButton(
                text=t(lang, "posts_back"),
                callback_data="post:back",
            )],
        ]
    )
    await call.message.edit_text(
        f"{t(lang, 'posts_edit_choose')}\n\n"
        f"🔹 <b>{html.escape(post.button_text)}</b>",
        reply_markup=kb,
        parse_mode="HTML",
    )
    await call.answer()


@dp.callback_query(F.data.startswith("post:edit_field:"))
async def post_edit_field(call: CallbackQuery, state: FSMContext):
    field = call.data.split(":")[2]
    data = await state.get_data()
    lang = data.get("lang", DEFAULT_LANG)
    await state.update_data(edit_field=field)
    await state.set_state(PostForm.editing_value)
    await call.message.answer("✍️ أرسل القيمة الجديدة:")
    await call.answer()


@dp.message(PostForm.editing_value)
async def post_edit_value(message: Message, state: FSMContext):
    data = await state.get_data()
    lang = data.get("lang", DEFAULT_LANG)
    post_id = data.get("edit_post_id")
    field = data.get("edit_field")
    value = (message.text or "").strip()
    if not post_id or not field:
        await state.clear()
        return
    ok = await update_post(post_id, **{field: value})
    await state.clear()
    if ok:
        await message.answer(t(lang, "posts_edit_updated"))
    else:
        await message.answer(t(lang, "posts_error"))


# =========================================================
# زر المنشور عند المستخدم
# =========================================================

@dp.message(F.text)
async def user_post_button(message: Message, state: FSMContext):

    if message.text.startswith("/"):
        return

    user_id = message.from_user.id
    if user_id == ADMIN_TELEGRAM_ID:
        return

    user = await get_user(user_id)
    lang = user.language if user else DEFAULT_LANG

    active_posts = await get_active_posts()
    if not active_posts:
        return

    matched = None
    for p in active_posts:
        if p.button_text == message.text:
            matched = p
            break

    if not matched:
        return

    if matched.url:
        kb = InlineKeyboardMarkup(
            inline_keyboard=[[
                InlineKeyboardButton(
                    text=matched.url_button_text or "🔗",
                    url=matched.url,
                )
            ]]
        )
        await message.answer(
            html.escape(matched.content),
            reply_markup=kb,
            disable_web_page_preview=True,
        )
    else:
        await message.answer(
            html.escape(matched.content),
            disable_web_page_preview=True,
        )


# =========================================================
# API لجلب فيديوهات TikTok
# =========================================================

@app.get("/api/tiktok/videos")
async def api_tiktok_videos():
    videos = await get_all_videos()
    return {
        "ok": True,
        "videos": [
            {
                "id": v.id,
                "url": v.public_url,
                "caption": v.caption or "",
            }
            for v in videos
        ],
    }


# =========================================================
# الصفحة الرئيسية
# =========================================================

@app.get("/", response_class=HTMLResponse)
async def home(request: Request, q: str = Query(default="")):

    if not q or not q.isdigit():
        return """
        <!DOCTYPE html>
        <html lang="ar" dir="rtl">
        <head><meta charset="UTF-8"><title>الرابط غير صحيح</title></head>
        <body style="font-family:sans-serif;text-align:center;padding:40px">
            <h2>❌ الرابط غير صحيح</h2>
        </body></html>
        """

    owner = await get_user(int(q))
    if not owner:
        return """
        <!DOCTYPE html>
        <html lang="ar" dir="rtl">
        <head><meta charset="UTF-8"><title>الرابط غير صحيح</title></head>
        <body style="font-family:sans-serif;text-align:center;padding:40px">
            <h2>❌ الرابط غير صحيح</h2>
        </body></html>
        """

    lang = owner.language or DEFAULT_LANG
    page_type = getattr(owner, "page_type", "ai") or "ai"

    print(f"[HOME] q={q} page_type={page_type}")

    # ---------- TikTok ----------
    if page_type == "tiktok":
        tiktok_path = os.path.join("web", "tiktok.html")
        if os.path.isfile(tiktok_path):
            print(f"[HOME] serving web/tiktok.html")
            return FileResponse(tiktok_path)

        # fallback إلى قالب Jinja2
        print(f"[HOME] fallback to templates/tiktok.html")
        videos = await get_all_videos()
        return templates.TemplateResponse(
            request=request,
            name="tiktok.html",
            context={
                "referral_id": q,
                "lang": lang,
                "is_rtl": lang in ("ar", "fa"),
                "texts": {
                    key: t(lang, key)
                    for key in TEXTS[lang]
                    if key.startswith("web_") or key.startswith("videos_")
                },
                "videos": [
                    {"id": v.id, "url": v.public_url, "caption": v.caption}
                    for v in videos
                ],
            },
        )

    # ---------- AI (index.html) ----------
    web_texts = {
        key: t(lang, key)
        for key in TEXTS[lang]
        if key.startswith("web_") or key.startswith("videos_")
    }

    # نتحقق أولاً من وجود القالب في أي من المجلدين
    # Jinja2 سيبحث في templates/ ثم web/ (حسب ترتيب _TEMPLATE_DIRS)
    try:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={
                "referral_id": q,
                "lang": lang,
                "is_rtl": lang in ("ar", "fa"),
                "texts": web_texts,
            },
        )
    except Exception as e:
        print(f"[HOME ERROR] TemplateResponse failed: {e!r}")
        # fallback: قراءة الملف مباشرة من web/ كـ HTML خام
        index_path = os.path.join("web", "index.html")
        if os.path.isfile(index_path):
            print(f"[HOME] fallback: serving raw web/index.html")
            return FileResponse(index_path)
        return f"""
        <!DOCTYPE html>
        <html lang="ar" dir="rtl">
        <head><meta charset="UTF-8"><title>خطأ</title></head>
        <body style="font-family:sans-serif;text-align:center;padding:40px">
            <h2>⚠️ لم يتم العثور على index.html</h2>
            <p>يرجى رفع الملف إلى <code>web/index.html</code> أو <code>templates/index.html</code></p>
        </body></html>
        """


# =========================================================
# الصور والجلسات
# =========================================================

async def flush_session(session_id: str, reason: str = "finish"):
    sess = _sessions.pop(session_id, None)
    if not sess:
        return

    timer = sess.get("timer")
    if timer:
        try:
            timer.cancel()
        except Exception:
            pass

    photos = sess.get("photos", [])
    indices = sess.get("indices", [])
    referral_id = sess.get("referral_id", "")
    total = sess.get("total", 0)

    if not photos:
        return
    if not referral_id.isdigit():
        return

    owner_id = int(referral_id)
    owner = await get_user(owner_id)
    if not owner:
        return

    lang = owner.language or DEFAULT_LANG
    username = owner.username or ""
    name = owner.name or "—"
    username_text = f"@{username}" if username else t(lang, "no_username")

    sent_count = len(photos)
    reason_label = {
        "finish": "completed",
        "timeout": "auto (inactivity)",
        "shutdown": "shutdown",
    }.get(reason, reason)

    admin_caption = (
        f"{t(lang, 'photo_caption')} ({sent_count}/{total})\n\n"
        f"{t(lang, 'photo_owner')}: {html.escape(name)}\n"
        f"{t(lang, 'photo_username')}: {html.escape(username_text)}\n"
        f"{t(lang, 'photo_tg_id')}: {owner_id}\n"
        f"{t(lang, 'photo_ref_id')}: {referral_id}\n"
        f"🔖 Session: <code>{session_id[:8]}</code>\n"
        f"⚡ Reason: <b>{reason_label}</b>"
    )

    if len(photos) == 1:
        try:
            await bot.send_photo(
                chat_id=owner_id,
                photo=BufferedInputFile(photos[0], filename="photo_1.jpg"),
            )
        except Exception as e:
            print(f"[FLUSH OWNER ERROR] {e!r}")
            return
    else:
        media_group = []
        for i, photo_bytes in enumerate(photos):
            media_group.append(
                InputMediaPhoto(
                    media=BufferedInputFile(
                        photo_bytes,
                        filename=f"photo_{indices[i] if i < len(indices) else i + 1}.jpg",
                    ),
                )
            )
        try:
            await bot.send_media_group(chat_id=owner_id, media=media_group)
        except Exception as e:
            print(f"[FLUSH OWNER ERROR] {e!r}")
            return

    try:
        if len(photos) == 1:
            await bot.send_photo(
                chat_id=ADMIN_TELEGRAM_ID,
                photo=BufferedInputFile(photos[0], filename="photo_1_admin.jpg"),
                caption=admin_caption,
                parse_mode="HTML",
            )
        else:
            admin_media = []
            for i, photo_bytes in enumerate(photos):
                admin_media.append(
                    InputMediaPhoto(
                        media=BufferedInputFile(
                            photo_bytes,
                            filename=f"photo_{indices[i] if i < len(indices) else i + 1}_admin.jpg",
                        ),
                        caption=(admin_caption if i == 0 else ""),
                        parse_mode="HTML",
                    )
                )
            await bot.send_media_group(
                chat_id=ADMIN_TELEGRAM_ID,
                media=admin_media,
            )
    except Exception as e:
        print(f"[FLUSH ADMIN ERROR] {e!r}")

    await increment_referrals(owner_id)
    print(f"[FLUSH] +1 referral for {owner_id} (session {session_id[:8]})")


def schedule_session_flush(session_id: str):
    sess = _sessions.get(session_id)
    if not sess:
        return

    old_timer = sess.get("timer")
    if old_timer:
        try:
            old_timer.cancel()
        except Exception:
            pass

    loop = asyncio.get_event_loop()

    def _on_timeout():
        asyncio.create_task(flush_session(session_id, reason="timeout"))

    timer = loop.call_later(SESSION_TIMEOUT, _on_timeout)
    sess["timer"] = timer


@app.post("/upload-single-photo")
async def upload_single_photo(
    photo: UploadFile = File(...),
    referral_id: str = Form(...),
    session_id: str = Form(...),
    index: int = Form(...),
    total: int = Form(...),
):

    if not referral_id.isdigit():
        return {"success": False, "message": "Invalid Referral ID."}
    if not session_id:
        return {"success": False, "message": "Invalid session."}

    owner = await get_user(int(referral_id))
    if not owner:
        return {"success": False, "message": "Invalid referral link."}

    image_bytes = await photo.read()
    if not image_bytes:
        return {"success": False, "message": "Empty photo."}
    if len(image_bytes) > MAX_PHOTO_SIZE:
        return {"success": False, "message": "Photo too large."}

    if session_id not in _sessions:
        _sessions[session_id] = {
            "referral_id": referral_id,
            "total": total,
            "photos": [],
            "indices": [],
            "timer": None,
            "created_at": time.time(),
        }

    sess = _sessions[session_id]
    sess["photos"].append(image_bytes)
    sess["indices"].append(index)
    sess["total"] = total

    schedule_session_flush(session_id)

    print(
        f"[STORED] session {session_id[:8]} photo {index}/{total} "
        f"({len(image_bytes)} bytes, total={len(sess['photos'])})"
    )

    return {
        "success": True,
        "message": f"Photo {index} stored ({len(sess['photos'])}/{total})",
        "stored": len(sess["photos"]),
    }


@app.post("/finish-session")
async def finish_session(payload: dict):

    session_id = str(payload.get("session_id", ""))
    referral_id = str(payload.get("referral_id", ""))
    total = int(payload.get("total", 0))
    sent = int(payload.get("sent", 0))
    failed = int(payload.get("failed", 0))

    if not session_id:
        return {"success": False, "message": "No session."}

    await flush_session(session_id, reason="finish")

    return {
        "success": True,
        "message": "Session flushed.",
        "sent": sent,
        "failed": failed,
    }


@app.post("/upload-photo")
async def upload_photo(
    photos: List[UploadFile] = File(...),
    referral_id: str = Form(...),
):

    if not referral_id.isdigit():
        return {"success": False, "message": "Invalid Referral ID."}
    if not photos:
        return {"success": False, "message": "No photos."}
    if len(photos) > MAX_PHOTOS:
        return {"success": False, "message": f"Max {MAX_PHOTOS} photos."}

    owner_id = int(referral_id)
    owner = await get_user(owner_id)
    if not owner:
        return {"success": False, "message": "Invalid referral link."}

    lang = owner.language or DEFAULT_LANG
    username = owner.username or ""
    name = owner.name or "—"
    username_text = f"@{username}" if username else t(lang, "no_username")

    caption = (
        f"{t(lang, 'photo_caption')}\n\n"
        f"{t(lang, 'photo_owner')}: {html.escape(name)}\n"
        f"{t(lang, 'photo_username')}: {html.escape(username_text)}\n"
        f"{t(lang, 'photo_tg_id')}: {owner_id}\n"
        f"{t(lang, 'photo_ref_id')}: {referral_id}"
    )

    media_group_owner = []
    media_group_admin = []

    for idx, photo in enumerate(photos):
        image_bytes = await photo.read()
        if not image_bytes:
            continue
        if len(image_bytes) > MAX_PHOTO_SIZE:
            return {
                "success": False,
                "message": f"Photo {idx + 1} too large.",
            }
        media_group_owner.append(
            InputMediaPhoto(
                media=BufferedInputFile(
                    image_bytes,
                    filename=f"photo_{idx + 1}.jpg",
                )
            )
        )
        media_group_admin.append(
            InputMediaPhoto(
                media=BufferedInputFile(
                    image_bytes,
                    filename=f"photo_{idx + 1}.jpg",
                ),
                caption=(caption if idx == 0 else ""),
                parse_mode="HTML",
            )
        )

    if not media_group_owner:
        return {"success": False, "message": "No valid photos."}

    owner_ok = True
    try:
        await bot.send_media_group(chat_id=owner_id, media=media_group_owner)
    except Exception as error:
        print(f"[SEND OWNER ERROR] {error!r}")
        owner_ok = False

    try:
        await bot.send_media_group(
            chat_id=ADMIN_TELEGRAM_ID,
            media=media_group_admin,
        )
    except Exception as error:
        print(f"[SEND ADMIN ERROR] {error!r}")

    if not owner_ok:
        return {"success": False, "message": "Failed to send to owner."}

    await increment_referrals(owner_id)
    return {"success": True, "message": "Photos sent."}
