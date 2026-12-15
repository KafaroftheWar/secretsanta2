from __future__ import annotations

import asyncio
import logging
import secrets

import aiosqlite
from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import db
import keyboards as kb
import texts
from callbacks import Cb
from config import ROOMS, is_superadmin
from scheduler import run_test_countdown_remaining, run_test_countdown_start
from states import Chat, CreateRoom, EditWish, Join
from utils import room_view, safe_edit

router = Router()
logger = logging.getLogger(__name__)
TEXT = F.text & ~F.text.startswith("/")
MAX_WISH = 800
DEFAULT_ROOM_EMOJI = "🎄"


# ---------- команды ----------
@router.message(CommandStart())
async def cmd_start(m: Message, command: CommandObject, state: FSMContext):
    await state.clear()
    code = (command.args or "").strip().lower()
    if code in ROOMS:  # t.me/<bot>?start=oib — ссылка сразу в нужную часть
        text, markup = await room_view(code, m.from_user.id, m.from_user.username)
        await m.answer(text, reply_markup=markup)
        return
    await m.answer(texts.welcome(), reply_markup=kb.home_kb())


@router.message(Command("menu"))
async def cmd_menu(m: Message, state: FSMContext):
    await state.clear()
    await m.answer(texts.welcome(), reply_markup=kb.home_kb())


@router.message(Command("cancel"))
async def cmd_cancel(m: Message, state: FSMContext):
    await state.clear()
    await m.answer("Отменено ✖️", reply_markup=kb.home_kb())


@router.message(Command("help"))
async def cmd_help(m: Message):
    await m.answer(
        f"🎅 <b>Как это работает</b>\n{texts.LINE}\n"
        "/start — главное меню\n/menu — выбрать часть\n/cancel — отменить действие\n"
        "/admin — управление (для организаторов)"
    )


@router.message(Command("test_wishes"))
async def cmd_test_wishes(m: Message, state: FSMContext):
    if not is_superadmin(m.from_user.id):
        await m.answer("🚫 Тестовый отсчёт доступен только суперадмину.")
        return
    await state.clear()
    pairs = await db.list_drawn_pairs()
    if not pairs:
        await m.answer("🧪 Нет участников с проведённой жеребьёвкой.")
        return
    await db.start_test_countdown([
        (pair["room"], pair["santa_id"], pair["ward_id"])
        for pair in pairs
    ])
    recipient_ids = list(dict.fromkeys(pair["santa_id"] for pair in pairs))
    await m.answer(
        "🧪 <b>Тестовый отсчёт запущен для всех участников</b>\n"
        "Каждому придёт 14-дневное пожелание, затем через 5 секунд "
        "бот попросит написать пожелание."
    )
    asyncio.create_task(run_test_countdown_start(m.bot, recipient_ids))


# ---------- навигация ----------
@router.callback_query(Cb.filter(F.a == "home"))
async def cb_home(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await safe_edit(call, texts.welcome(), kb.home_kb())
    await call.answer()


@router.callback_query(Cb.filter(F.a == "participant"))
async def cb_participant(call: CallbackQuery, state: FSMContext):
    await state.clear()
    rooms = await db.list_available_rooms(call.from_user.id)
    if not rooms:
        await safe_edit(
            call,
            f"🎁 <b>Пока нет доступных организаций</b>\n{texts.LINE}\n"
            "Открытые организации появятся здесь. В закрытую можно попасть по ссылке-приглашению.",
            kb.home_kb(),
        )
    else:
        codes = [row["code"] for row in rooms]
        await safe_edit(call, texts.organization_list(), kb.organizations_kb(codes))
    await call.answer()


@router.callback_query(Cb.filter(F.a == "organizer"))
async def cb_organizer(call: CallbackQuery, state: FSMContext):
    await state.clear()
    codes = await db.list_admin_rooms(call.from_user.id, call.from_user.username)
    await safe_edit(call, texts.organizer_home(), kb.organizer_home_kb(codes))
    await call.answer()


@router.callback_query(Cb.filter(F.a == "create_room"))
async def cb_create_room(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(CreateRoom.name)
    await safe_edit(
        call,
        "🏷 <b>Создание организации</b>\n"
        "Напиши название организации (от 1 до 64 символов):",
        kb.create_room_cancel_kb(),
    )
    await call.answer()


@router.message(CreateRoom.name, TEXT)
async def got_room_name(m: Message, state: FSMContext):
    name = m.text.strip()
    if not 1 <= len(name) <= 64:
        await m.answer("Название должно быть длиной от 1 до 64 символов. Попробуй ещё раз.")
        return
    await state.update_data(room_title=name)
    await state.set_state(CreateRoom.budget)
    await m.answer("💰 Напиши бюджет подарка (например: 500 ₽ или до 700 ₽).")


@router.message(CreateRoom.budget, TEXT)
async def got_room_budget(m: Message, state: FSMContext):
    budget = m.text.strip()
    if not 1 <= len(budget) <= 100:
        await m.answer("Бюджет должен быть длиной от 1 до 100 символов. Попробуй ещё раз.")
        return
    await state.update_data(room_budget=budget)
    await state.set_state(CreateRoom.deadline)
    await m.answer("📅 Напиши дату и место обмена подарками.")


@router.message(CreateRoom.deadline, TEXT)
async def got_room_deadline(m: Message, state: FSMContext):
    deadline = m.text.strip()
    if not 1 <= len(deadline) <= 100:
        await m.answer("Дата и место должны быть длиной от 1 до 100 символов. Попробуй ещё раз.")
        return
    await state.update_data(room_deadline=deadline)
    await state.set_state(CreateRoom.code)
    await m.answer(
        "🔐 Напиши код доступа для закрытой организации или отправь «-», "
        "если она будет открыта и появится в списке участников."
    )


@router.message(CreateRoom.code, TEXT)
async def got_room_code(m: Message, state: FSMContext):
    access_code = m.text.strip()
    if not access_code:
        await m.answer("Отправь код доступа или «-», чтобы сделать организацию открытой.")
        return
    if len(access_code) > 64:
        await m.answer("Код доступа не должен превышать 64 символа. Попробуй ещё раз.")
        return
    if access_code == "-":
        access_code = ""

    data = await state.get_data()
    code = "org_" + secrets.token_hex(6)
    while await db.get_room(code):
        code = "org_" + secrets.token_hex(6)
    await db.create_room(
        code=code,
        title=data["room_title"],
        emoji=DEFAULT_ROOM_EMOJI,
        budget=data["room_budget"],
        deadline=data["room_deadline"],
        access_code=access_code,
        creator_id=m.from_user.id,
    )
    await state.clear()

    try:
        bot_user = await m.bot.get_me()
    except TelegramAPIError:
        logger.exception("Could not retrieve bot username after creating room %s", code)
        await m.answer(
            f"🎉 Организация «{texts.esc(data['room_title'])}» создана, но не удалось получить ссылку. "
            f"Код организации: <code>{code}</code>"
            + (f"\nКод доступа: <code>{texts.esc(access_code)}</code>" if access_code else "")
        )
        return

    invite_link = f"https://t.me/{bot_user.username}?start={code}"
    await m.answer(
        texts.created_room(code, invite_link, access_code),
        reply_markup=kb.admin_panel_kb(code, drawn=False),
    )


@router.callback_query(Cb.filter(F.a == "room"))
async def cb_room(call: CallbackQuery, callback_data: Cb, state: FSMContext):
    await state.clear()
    if callback_data.r not in ROOMS:
        await call.answer("Организация не найдена", show_alert=True)
        return
    text, markup = await room_view(callback_data.r, call.from_user.id, call.from_user.username)
    await safe_edit(call, text, markup)
    await call.answer()


@router.callback_query(Cb.filter(F.a == "rules"))
async def cb_rules(call: CallbackQuery, callback_data: Cb):
    room = await db.get_room(callback_data.r)
    await safe_edit(call, texts.rules(callback_data.r, room), kb.back_kb(callback_data.r))
    await call.answer()


@router.callback_query(Cb.filter(F.a == "members"))
async def cb_members(call: CallbackQuery, callback_data: Cb):
    rows = await db.list_participants(callback_data.r)
    await safe_edit(call, texts.members(callback_data.r, rows), kb.back_kb(callback_data.r))
    await call.answer()


# ---------- вступление ----------
@router.callback_query(Cb.filter(F.a == "join"))
async def cb_join(call: CallbackQuery, callback_data: Cb, state: FSMContext):
    code = callback_data.r
    room = await db.get_room(code)
    if room["status"] == "drawn":
        await call.answer("Жеребьёвка уже прошла 🎲", show_alert=True)
        return
    await state.clear()
    await state.update_data(room=code)
    if ROOMS[code]["code"]:
        await state.set_state(Join.code)
        await safe_edit(call, texts.ask_code(code), kb.cancel_kb(code))
    else:
        await state.set_state(Join.wishlist)
        await safe_edit(call, texts.ask_wishlist(code, joining=True), kb.cancel_kb(code))
    await call.answer()


@router.message(Join.code, TEXT)
async def got_code(m: Message, state: FSMContext):
    code = (await state.get_data())["room"]
    if m.text.strip().lower() != ROOMS[code]["code"].lower():
        await m.answer(texts.wrong_code(), reply_markup=kb.cancel_kb(code))
        return
    await state.set_state(Join.wishlist)
    await m.answer(texts.ask_wishlist(code, joining=True), reply_markup=kb.cancel_kb(code))


@router.message(Join.wishlist, TEXT)
async def got_wishlist_join(m: Message, state: FSMContext):
    code = (await state.get_data())["room"]
    room = await db.get_room(code)
    if room["status"] == "drawn":
        await state.clear()
        await m.answer("Жеребьёвка уже прошла 🎲", reply_markup=kb.back_kb(code))
        return
    wish = "" if m.text.strip() == "-" else m.text.strip()[:MAX_WISH]
    await db.add_participant(code, m.from_user.id, m.from_user.username, m.from_user.full_name, wish)
    await state.clear()
    await m.answer(texts.joined(code))
    text, markup = await room_view(code, m.from_user.id, m.from_user.username)
    await m.answer(text, reply_markup=markup)


@router.message(Join.code)
@router.message(Join.wishlist)
@router.message(EditWish.wishlist)
@router.message(CreateRoom.name)
@router.message(CreateRoom.budget)
@router.message(CreateRoom.deadline)
@router.message(CreateRoom.code)
async def only_text(m: Message):
    await m.answer("Пришли, пожалуйста, текстом ✍️")


# ---------- вишлист ----------
@router.callback_query(Cb.filter(F.a == "wish"))
async def cb_wish(call: CallbackQuery, callback_data: Cb, state: FSMContext):
    code = callback_data.r
    if not await db.get_participant(code, call.from_user.id):
        await call.answer("Сначала вступи в игру 🎁", show_alert=True)
        return
    await state.clear()
    await state.update_data(room=code)
    await state.set_state(EditWish.wishlist)
    await safe_edit(call, texts.ask_wishlist(code, joining=False), kb.cancel_kb(code))
    await call.answer()


@router.message(EditWish.wishlist, TEXT)
async def got_wishlist_edit(m: Message, state: FSMContext):
    code = (await state.get_data())["room"]
    await db.set_wishlist(code, m.from_user.id, m.text.strip()[:MAX_WISH])
    await state.clear()
    confirmation = "✅ Вишлист обновлён!"
    room = await db.get_room(code)
    if room["status"] == "drawn":
        santa_id = await db.get_santa_id(code, m.from_user.id)
        if santa_id:
            participant = await db.get_participant(code, m.from_user.id)
            try:
                await m.bot.send_message(santa_id, texts.wishlist_updated(code, participant))
            except TelegramAPIError:
                confirmation += "\n⚠️ Не удалось сообщить об изменении Санте. Покажи ему новый вишлист через бота."
            else:
                confirmation += "\n🤫 Твой Санта получил обновлённый вишлист."
    await m.answer(confirmation)
    text, markup = await room_view(code, m.from_user.id, m.from_user.username)
    await m.answer(text, reply_markup=markup)


@router.callback_query(Cb.filter(F.a == "leave"))
async def cb_leave(call: CallbackQuery, callback_data: Cb):
    code = callback_data.r
    room = await db.get_room(code)
    if room["status"] == "drawn":
        await call.answer("После жеребьёвки выйти нельзя 🎁", show_alert=True)
        return
    await db.remove_participant(code, call.from_user.id)
    text, markup = await room_view(code, call.from_user.id, call.from_user.username)
    await safe_edit(call, text, markup)
    await call.answer("Ты вышел из игры")


# ---------- подопечный ----------
@router.callback_query(Cb.filter(F.a == "ward"))
async def cb_ward(call: CallbackQuery, callback_data: Cb):
    code = callback_data.r
    ward_id = await db.get_ward_id(code, call.from_user.id)
    if not ward_id:
        await call.answer("Жеребьёвки ещё не было 🎲", show_alert=True)
        return
    ward = await db.get_participant(code, ward_id)
    room = await db.get_room(code)
    progress = await db.get_task_progress(code, call.from_user.id)
    await safe_edit(
        call,
        texts.ward_card(code, ward, room, bool(progress["prepared"]), bool(progress["given"])),
        kb.ward_kb(code, bool(progress["prepared"]), bool(progress["given"])),
    )
    await call.answer()


async def _mark_task_stage(call: CallbackQuery, code: str, stage: str):
    progress = await db.get_task_progress(code, call.from_user.id)
    if not progress:
        await call.answer("Жеребьёвка ещё не была проведена 🎲", show_alert=True)
        return
    if stage == "given" and not progress["prepared"]:
        await call.answer("Сначала отметь, что подарок подготовлен 🎁", show_alert=True)
        return
    if progress[stage]:
        await call.answer("Этот этап уже отмечен ✅")
        return
    if not await db.mark_task_progress(code, call.from_user.id, stage):
        await call.answer("Не удалось сохранить отметку. Попробуй ещё раз.", show_alert=True)
        return

    ward_id = await db.get_ward_id(code, call.from_user.id)
    if ward_id is None:
        await call.answer("Не удалось найти получателя. Обратись к организатору.", show_alert=True)
        return
    if stage == "prepared":
        try:
            await call.bot.send_message(ward_id, texts.gift_prepared_notification(code))
        except TelegramAPIError:
            await db.unmark_task_progress(code, call.from_user.id, stage)
            await call.answer(
                "Не удалось уведомить получателя. Отметка отменена — попробуй ещё раз позже.",
                show_alert=True,
            )
            return

    ward = await db.get_participant(code, ward_id)
    room = await db.get_room(code)
    updated = await db.get_task_progress(code, call.from_user.id)
    await safe_edit(
        call,
        texts.ward_card(code, ward, room, bool(updated["prepared"]), bool(updated["given"])),
        kb.ward_kb(code, bool(updated["prepared"]), bool(updated["given"])),
    )
    await call.answer("Отметка сохранена ✅")


@router.callback_query(Cb.filter(F.a == "task_ready"))
async def cb_task_ready(call: CallbackQuery, callback_data: Cb):
    await _mark_task_stage(call, callback_data.r, "prepared")


@router.callback_query(Cb.filter(F.a == "task_given"))
async def cb_task_given(call: CallbackQuery, callback_data: Cb):
    await _mark_task_stage(call, callback_data.r, "given")


# ---------- анонимная переписка ----------
@router.callback_query(Cb.filter(F.a == "chat_ward"))
async def cb_chat_ward(call: CallbackQuery, callback_data: Cb, state: FSMContext):
    code = callback_data.r
    if not await db.get_ward_id(code, call.from_user.id):
        await call.answer("Жеребьёвки ещё не было 🎲", show_alert=True)
        return
    await state.clear()
    await state.update_data(room=code)
    await state.set_state(Chat.to_ward)
    await call.message.answer(texts.chat_prompt(to_ward=True), reply_markup=kb.cancel_kb(code))
    await call.answer()


@router.callback_query(Cb.filter(F.a == "chat_santa"))
async def cb_chat_santa(call: CallbackQuery, callback_data: Cb, state: FSMContext):
    code = callback_data.r
    if not await db.get_santa_id(code, call.from_user.id):
        await call.answer("Жеребьёвки ещё не было 🎲", show_alert=True)
        return
    await state.clear()
    await state.update_data(room=code)
    await state.set_state(Chat.to_santa)
    await call.message.answer(texts.chat_prompt(to_ward=False), reply_markup=kb.cancel_kb(code))
    await call.answer()


async def _deliver(m: Message, state: FSMContext, to_ward: bool):
    code = (await state.get_data())["room"]
    if to_ward:
        target = await db.get_ward_id(code, m.from_user.id)
        text, markup = texts.msg_from_santa(m.text), kb.reply_to_santa_kb(code)
    else:
        target = await db.get_santa_id(code, m.from_user.id)
        text, markup = texts.msg_from_ward(m.text), kb.reply_to_ward_kb(code)
    await state.clear()
    if not target:
        await m.answer("Не нашёл адресата 🤔", reply_markup=kb.back_kb(code))
        return
    try:
        await m.bot.send_message(target, text, reply_markup=markup)
    except TelegramAPIError:
        await m.answer("😔 Не удалось доставить — возможно, адресат остановил бота.",
                       reply_markup=kb.back_kb(code))
        return
    try:
        await db.save_anonymous_message(code, m.from_user.id, target, m.text)
    except aiosqlite.Error:
        logger.exception("Could not save an anonymous message for room %s", code)
        await m.answer(
            "✅ Сообщение доставлено, но сохранить его в истории не удалось. "
            "Попробуй позже или сообщи организатору.",
            reply_markup=kb.back_kb(code),
        )
        return
    await m.answer(texts.delivered(), reply_markup=kb.back_kb(code))


@router.message(Chat.to_ward, TEXT)
async def send_to_ward(m: Message, state: FSMContext):
    await _deliver(m, state, to_ward=True)


@router.message(Chat.to_santa, TEXT)
async def send_to_santa(m: Message, state: FSMContext):
    await _deliver(m, state, to_ward=False)


@router.message(TEXT)
async def got_test_wish(m: Message):
    wish = m.text.strip()[:MAX_WISH]
    if not await db.is_test_wish_pending(m.from_user.id):
        await m.answer("Не понял 🤔 Нажми /start, чтобы открыть меню.", reply_markup=kb.home_kb())
        return
    complete_rows, remaining, submitted = await db.save_test_wish(m.from_user.id, wish)
    if not submitted:
        await m.answer("Пожелание уже принято. Ждём остальных участников.")
        return
    if complete_rows:
        await m.answer(
            "✅ Все пожелания собраны — оставшиеся события будут отправлены "
            "подопечным каждые 5 секунд."
        )
        asyncio.create_task(run_test_countdown_remaining(m.bot, complete_rows))
        return
    await m.answer(
        f"✅ Пожелание принято. Осталось написать пожелания: <b>{remaining}</b> пользователям."
    )


@router.message(Chat.to_ward)
@router.message(Chat.to_santa)
async def chat_only_text(m: Message):
    await m.answer("Пока можно отправлять только текст ✍️")


# ---------- всё остальное ----------
@router.message()
async def fallback(m: Message):
    if await db.is_test_wish_pending(m.from_user.id):
        await m.answer("Пожалуйста, пришли пожелание текстом ✍️")
        return
    await m.answer("Не понял 🤔 Нажми /start, чтобы открыть меню.", reply_markup=kb.home_kb())
