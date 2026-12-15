from __future__ import annotations

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardMarkup

import db
import keyboards as kb
import texts
from config import is_admin


async def safe_edit(call: CallbackQuery, text: str, markup: InlineKeyboardMarkup | None = None) -> None:
    try:
        await call.message.edit_text(text, reply_markup=markup)
    except TelegramBadRequest as e:
        if "not modified" not in str(e):
            await call.message.answer(text, reply_markup=markup)


async def room_view(code: str, user_id: int, username: str | None = None):
    room = await db.get_room(code)
    count = await db.count_participants(code)
    me = await db.get_participant(code, user_id)
    text = texts.room_card(code, room, count, me)
    admin = is_admin(user_id, code) or await db.is_room_admin(code, user_id, username)
    markup = kb.room_kb(code, joined=bool(me), drawn=room["status"] == "drawn", admin=admin)
    return text, markup
