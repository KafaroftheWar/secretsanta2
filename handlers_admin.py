from __future__ import annotations

import asyncio
import random
import re

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import db
import keyboards as kb
import texts
from callbacks import AdmCb, SuperCb
from config import ROOMS, is_superadmin
from states import Admin
from utils import safe_edit

router = Router()
TEXT = F.text & ~F.text.startswith("/")
SUPER_PAGE_SIZE = kb.SUPER_PAGE_SIZE


async def _show_superadmin_home(call: CallbackQuery, page: int = 0):
    rows = await db.list_rooms_with_counts()
    page_count = max(1, (len(rows) + SUPER_PAGE_SIZE - 1) // SUPER_PAGE_SIZE)
    page = max(0, min(page, page_count - 1))
    await safe_edit(
        call,
        texts.superadmin_home(page, page_count, len(rows)),
        kb.superadmin_rooms_kb(rows, page, page_count),
    )


async def _super_guard(call: CallbackQuery, code: str | None = None) -> bool:
    if not is_superadmin(call.from_user.id):
        await call.answer("🚫 Только для суперадмина", show_alert=True)
        return False
    if code is not None and code not in ROOMS:
        await call.answer("Организация не найдена", show_alert=True)
        return False
    return True


async def _guard(call: CallbackQuery, code: str) -> bool:
    if code not in ROOMS or not await db.is_room_admin(
        code,
        call.from_user.id,
        call.from_user.username,
    ):
        await call.answer("🚫 Нет доступа", show_alert=True)
        return False
    return True


async def _panel(code: str, user_id: int):
    room = await db.get_room(code)
    count = await db.count_participants(code)
    can_manage_admins = is_superadmin(user_id) or room["creator_id"] == user_id
    return (
        texts.admin_panel(code, room, count),
        kb.admin_panel_kb(code, room["status"] == "drawn", can_manage_admins),
    )


@router.message(Command("admin"))
async def cmd_admin(m: Message, state: FSMContext):
    await state.clear()
    if is_superadmin(m.from_user.id):
        rows = await db.list_rooms_with_counts()
        page_count = max(1, (len(rows) + SUPER_PAGE_SIZE - 1) // SUPER_PAGE_SIZE)
        await m.answer(
            texts.superadmin_home(0, page_count, len(rows)),
            reply_markup=kb.superadmin_rooms_kb(rows, 0, page_count),
        )
        return
    codes = await db.list_admin_rooms(m.from_user.id, m.from_user.username)
    if not codes:
        await m.answer(texts.organizer_home(), reply_markup=kb.organizer_home_kb([]))
        return
    if len(codes) == 1:
        text, markup = await _panel(codes[0], m.from_user.id)
        await m.answer(text, reply_markup=markup)
        return
    await m.answer(texts.admin_home(), reply_markup=kb.admin_rooms_kb(codes))


@router.callback_query(SuperCb.filter(F.a == "home"))
async def superadmin_home(call: CallbackQuery, callback_data: SuperCb):
    if not await _super_guard(call):
        return
    await _show_superadmin_home(call, callback_data.p)
    await call.answer()


@router.callback_query(SuperCb.filter(F.a == "room"))
async def superadmin_room(call: CallbackQuery, callback_data: SuperCb):
    code = callback_data.r
    if not await _super_guard(call, code):
        return
    room = await db.get_room(code)
    count = await db.count_participants(code)
    await safe_edit(call, texts.superadmin_room(code, room, count), kb.superadmin_room_kb(code))
    await call.answer()


@router.callback_query(SuperCb.filter(F.a == "addadmin"))
async def superadmin_add_admin(call: CallbackQuery, callback_data: SuperCb, state: FSMContext):
    code = callback_data.r
    if not await _super_guard(call, code):
        return
    await state.clear()
    await state.update_data(room=code)
    await state.set_state(Admin.add_admin)
    await safe_edit(
        call,
        f"➕ <b>Новый администратор · {texts.esc(ROOMS[code]['title'])}</b>\n"
        f"{texts.LINE}\nОтправь его username, например <code>@username</code>.\n"
        "Пользователю нужно будет запустить бота.",
        kb.admin_back_kb(code),
    )
    await call.answer()


@router.callback_query(SuperCb.filter(F.a == "members"))
async def superadmin_members(call: CallbackQuery, callback_data: SuperCb):
    code = callback_data.r
    if not await _super_guard(call, code):
        return
    if code not in ROOMS:
        return
    page_count = max(
        1,
        (await db.count_participants(code) + SUPER_PAGE_SIZE - 1) // SUPER_PAGE_SIZE,
    )
    page = max(0, min(callback_data.p, page_count - 1))
    rows, total = await db.list_participants_page(
        code,
        SUPER_PAGE_SIZE,
        page * SUPER_PAGE_SIZE,
    )
    await safe_edit(
        call,
        texts.superadmin_participants(code, rows, page, page_count, total),
        kb.superadmin_participants_kb(code, rows, page, page_count),
    )
    await call.answer()


@router.callback_query(SuperCb.filter(F.a == "delete_room"))
async def superadmin_confirm_room_delete(call: CallbackQuery, callback_data: SuperCb):
    code = callback_data.r
    if not await _super_guard(call, code):
        return
    await safe_edit(
        call,
        texts.confirm_delete_room(code),
        kb.superadmin_confirm_room_kb(code),
    )
    await call.answer()


@router.callback_query(SuperCb.filter(F.a == "delete_room_yes"))
async def superadmin_delete_room(call: CallbackQuery, callback_data: SuperCb):
    code = callback_data.r
    if not await _super_guard(call, code):
        return
    if not await db.superadmin_delete_room(code):
        await call.answer("Организация уже удалена", show_alert=True)
        return
    await _show_superadmin_home(call)
    await call.answer("Организация и связанные данные удалены")


@router.callback_query(SuperCb.filter(F.a == "delete_user"))
async def superadmin_confirm_user_delete(call: CallbackQuery, callback_data: SuperCb):
    code = callback_data.r
    if not await _super_guard(call, code):
        return
    room = await db.get_room(code)
    if room["status"] == "drawn":
        await call.answer("Нельзя удалять участников после жеребьёвки", show_alert=True)
        return
    participant = await db.get_participant(code, callback_data.u)
    if not participant:
        await call.answer("Участник уже удалён", show_alert=True)
        return
    await safe_edit(
        call,
        texts.confirm_delete_participant(code, participant),
        kb.superadmin_confirm_user_kb(code, callback_data.u, callback_data.p),
    )
    await call.answer()


@router.callback_query(SuperCb.filter(F.a == "delete_user_yes"))
async def superadmin_delete_participant(call: CallbackQuery, callback_data: SuperCb):
    code = callback_data.r
    if not await _super_guard(call, code):
        return
    result = await db.superadmin_remove_participant(code, callback_data.u)
    if result == "drawn":
        await call.answer("Нельзя удалять участников после жеребьёвки", show_alert=True)
        return
    if result != "deleted":
        await call.answer("Участник или организация уже удалены", show_alert=True)
        return

    page_count = max(
        1,
        (await db.count_participants(code) + SUPER_PAGE_SIZE - 1) // SUPER_PAGE_SIZE,
    )
    page = min(callback_data.p, page_count - 1)
    rows, total = await db.list_participants_page(code, SUPER_PAGE_SIZE, page * SUPER_PAGE_SIZE)
    await safe_edit(
        call,
        texts.superadmin_participants(code, rows, page, page_count, total),
        kb.superadmin_participants_kb(code, rows, page, page_count),
    )
    await call.answer("Участник и его переписка удалены")


@router.callback_query(AdmCb.filter(F.a == "room"))
async def adm_room(call: CallbackQuery, callback_data: AdmCb, state: FSMContext):
    if not await _guard(call, callback_data.r):
        return
    await state.clear()
    text, markup = await _panel(callback_data.r, call.from_user.id)
    await safe_edit(call, text, markup)
    await call.answer()


@router.callback_query(AdmCb.filter(F.a == "list"))
async def adm_list(call: CallbackQuery, callback_data: AdmCb):
    code = callback_data.r
    if not await _guard(call, code):
        return
    rows = await db.list_participants(code)
    await safe_edit(call, texts.admin_list(code, rows), kb.admin_back_kb(code))
    await call.answer()


@router.callback_query(AdmCb.filter(F.a == "addadmin"))
async def adm_add_admin(call: CallbackQuery, callback_data: AdmCb, state: FSMContext):
    code = callback_data.r
    if not await _guard(call, code):
        return
    room = await db.get_room(code)
    if not is_superadmin(call.from_user.id) and room["creator_id"] != call.from_user.id:
        await call.answer("Добавлять администраторов может только создатель организации", show_alert=True)
        return
    await state.clear()
    await state.update_data(room=code)
    await state.set_state(Admin.add_admin)
    await safe_edit(
        call,
        f"➕ <b>Новый администратор · {texts.esc(ROOMS[code]['title'])}</b>\n"
        f"{texts.LINE}\nОтправь его username, например <code>@username</code>.\n"
        "Пользователю нужно будет запустить бота.",
        kb.admin_back_kb(code),
    )
    await call.answer()


@router.message(Admin.add_admin, TEXT)
async def got_admin_username(m: Message, state: FSMContext):
    code = (await state.get_data())["room"]
    room = await db.get_room(code)
    if not room or (
        not is_superadmin(m.from_user.id)
        and room["creator_id"] != m.from_user.id
    ):
        await state.clear()
        await m.answer("🚫 Нет доступа")
        return

    username = m.text.strip().lstrip("@")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{4,31}", username):
        await m.answer("Проверь username: отправь без пробелов, например <code>@username</code>.")
        return
    if m.from_user.username and username.casefold() == m.from_user.username.casefold():
        await m.answer("Ты уже управляешь этой организацией.")
        return
    if not await db.add_room_admin(code, username, m.from_user.id):
        await m.answer("Этот пользователь уже добавлен или организация не найдена.")
        return

    await state.clear()
    text, markup = await _panel(code, m.from_user.id)
    await m.answer(f"✅ @{texts.esc(username)} добавлен в администраторы.")
    await m.answer(text, reply_markup=markup)


# ---------- жеребьёвка ----------
@router.callback_query(AdmCb.filter(F.a == "draw"))
async def adm_draw(call: CallbackQuery, callback_data: AdmCb):
    code = callback_data.r
    if not await _guard(call, code):
        return
    count = await db.count_participants(code)
    if count < 3:
        await call.answer("Нужно минимум 3 участника 👥", show_alert=True)
        return
    await safe_edit(
        call,
        f"🎲 <b>Провести жеребьёвку?</b>\n{texts.LINE}\nУчастников: <b>{count}</b>.\n"
        "Каждому в личные сообщения придёт его подопечный. Новых участников после этого принять нельзя.",
        kb.confirm_kb(code, "drawgo"),
    )
    await call.answer()


@router.callback_query(AdmCb.filter(F.a == "drawgo"))
async def adm_draw_go(call: CallbackQuery, callback_data: AdmCb):
    code = callback_data.r
    if not await _guard(call, code):
        return
    room = await db.get_room(code)
    if room["status"] == "drawn":
        await call.answer("Жеребьёвка уже проведена", show_alert=True)
        return
    people = await db.list_participants(code)
    if len(people) < 3:
        await call.answer("Нужно минимум 3 участника 👥", show_alert=True)
        return

    # Случайный цикл: каждый дарит следующему, никто не вытягивает себя.
    ids = [p["user_id"] for p in people]
    random.shuffle(ids)
    pairs = [(ids[i], ids[(i + 1) % len(ids)]) for i in range(len(ids))]
    await db.save_pairs(code, pairs)

    by_id = {p["user_id"]: p for p in people}
    room = await db.get_room(code)
    failed: list[str] = []
    await safe_edit(call, "⏳ Рассылаю подопечных…")
    for santa, ward in pairs:
        try:
            recipient = by_id[ward]
            details_length = len(recipient["name"])
            if recipient["username"]:
                details_length += len(f" · @{recipient['username']}")
            message = await call.bot.send_message(
                santa,
                texts.draw_result(code, recipient, room, person_chars=0),
            )
            step_count = min(4, details_length)
            for step in range(1, step_count + 1):
                await asyncio.sleep(0.4)
                visible_chars = (details_length * step + step_count - 1) // step_count
                await message.edit_text(
                    texts.draw_result(code, recipient, room, person_chars=visible_chars)
                )
        except TelegramAPIError:
            failed.append(by_id[santa]["name"])
        await asyncio.sleep(0.05)

    report = f"✅ <b>Жеребьёвка проведена!</b>\n{texts.LINE}\nРазослано: <b>{len(pairs) - len(failed)}</b> из {len(pairs)}."
    if failed:
        report += ("\n\n⚠️ Не получили сообщение (не запускали бота / заблокировали):\n"
                   + "\n".join(f"• {texts.esc(n)}" for n in failed)
                   + "\n\nПусть откроют бота и нажмут «🎅 Мой подопечный» в меню.")
    await safe_edit(call, report, kb.admin_back_kb(code))


@router.callback_query(AdmCb.filter(F.a == "reset"))
async def adm_reset(call: CallbackQuery, callback_data: AdmCb):
    code = callback_data.r
    if not await _guard(call, code):
        return
    await safe_edit(
        call,
        f"♻️ <b>Сбросить жеребьёвку?</b>\n{texts.LINE}\nПары удалятся, участники останутся. "
        "Потом можно провести жеребьёвку заново.",
        kb.confirm_kb(code, "resetgo"),
    )
    await call.answer()


@router.callback_query(AdmCb.filter(F.a == "resetgo"))
async def adm_reset_go(call: CallbackQuery, callback_data: AdmCb):
    code = callback_data.r
    if not await _guard(call, code):
        return
    room = await db.get_room(code)
    if room["status"] != "drawn":
        await call.answer("Жеребьёвка уже сброшена", show_alert=True)
        return
    people = await db.list_participants(code)
    await db.reset_room(code)
    failed: list[str] = []
    notification = texts.draw_reset_notification(code)
    await safe_edit(call, "⏳ Уведомляю участников о сбросе жеребьёвки…")
    await call.answer("Жеребьёвка сброшена")
    for participant in people:
        try:
            await call.bot.send_message(participant["user_id"], notification)
        except TelegramAPIError:
            failed.append(participant["name"])
        await asyncio.sleep(0.05)

    text, markup = await _panel(code, call.from_user.id)
    text = (
        f"✅ <b>Жеребьёвка сброшена.</b>\n{texts.LINE}\n"
        f"Уведомления отправлены: <b>{len(people) - len(failed)}</b> из {len(people)}.\n\n{text}"
    )
    if failed:
        text += (
            "\n\n⚠️ Не получили уведомление (не запускали бота / заблокировали):\n"
            + "\n".join(f"• {texts.esc(name)}" for name in failed)
        )
    await safe_edit(call, text, markup)


# ---------- настройки ----------
async def _ask(call: CallbackQuery, callback_data: AdmCb, state: FSMContext, st, prompt: str):
    code = callback_data.r
    if not await _guard(call, code):
        return
    await state.clear()
    await state.update_data(room=code)
    await state.set_state(st)
    await safe_edit(call, prompt, kb.admin_back_kb(code))
    await call.answer()


@router.callback_query(AdmCb.filter(F.a == "budget"))
async def adm_budget(call: CallbackQuery, callback_data: AdmCb, state: FSMContext):
    await _ask(call, callback_data, state, Admin.budget,
               "💰 <b>Новый бюджет</b>\nНапример: <i>500 ₽</i> или <i>до 700 ₽</i>")


@router.callback_query(AdmCb.filter(F.a == "deadline"))
async def adm_deadline(call: CallbackQuery, callback_data: AdmCb, state: FSMContext):
    await _ask(call, callback_data, state, Admin.deadline,
               "📅 <b>Дата обмена подарками</b>\nНапример: <i>25 декабря, 12:00, ауд. 301</i>")


@router.callback_query(AdmCb.filter(F.a == "cast"))
async def adm_cast(call: CallbackQuery, callback_data: AdmCb, state: FSMContext):
    await _ask(call, callback_data, state, Admin.broadcast,
               "📢 <b>Рассылка</b>\nОтправь текст — получат все участники этой части.")


async def _save_field(m: Message, state: FSMContext, field: str):
    code = (await state.get_data())["room"]
    if not await db.is_room_admin(code, m.from_user.id, m.from_user.username):
        await state.clear()
        return
    await db.set_room_field(code, field, m.text.strip()[:100])
    await state.clear()
    await m.answer("✅ Сохранено")
    text, markup = await _panel(code, m.from_user.id)
    await m.answer(text, reply_markup=markup)


@router.message(Admin.budget, TEXT)
async def got_budget(m: Message, state: FSMContext):
    await _save_field(m, state, "budget")


@router.message(Admin.deadline, TEXT)
async def got_deadline(m: Message, state: FSMContext):
    await _save_field(m, state, "deadline")


@router.message(Admin.broadcast, TEXT)
async def got_broadcast(m: Message, state: FSMContext):
    code = (await state.get_data())["room"]
    if not await db.is_room_admin(code, m.from_user.id, m.from_user.username):
        await state.clear()
        return
    await state.clear()
    sent = 0
    people = await db.list_participants(code)
    for p in people:
        try:
            await m.bot.send_message(p["user_id"], texts.broadcast_text(code, m.text))
            sent += 1
        except TelegramAPIError:
            pass
        await asyncio.sleep(0.05)
    await m.answer(f"📢 Доставлено: <b>{sent}</b> из {len(people)}", reply_markup=kb.admin_back_kb(code))


@router.message(Admin.budget)
@router.message(Admin.deadline)
@router.message(Admin.broadcast)
@router.message(Admin.add_admin)
async def admin_only_text(m: Message):
    await m.answer("Нужен текст ✍️")
