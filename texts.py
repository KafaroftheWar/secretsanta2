from __future__ import annotations

import html

from config import ROOMS

LINE = "━━━━━━━━━━━━━━━━━━"


def esc(value: str | None) -> str:
    return html.escape(value or "")


def quote(value: str | None, empty: str = "— пока пусто —") -> str:
    value = (value or "").strip()
    return f"<blockquote>{esc(value) if value else empty}</blockquote>"


def person(p) -> str:
    tag = f" · @{esc(p['username'])}" if p["username"] else ""
    return f"<b>{esc(p['name'])}</b>{tag}"


# ---------- общее ----------
def welcome() -> str:
    return (
        f"🎅 <b>ТАЙНЫЙ САНТА</b> 🎄\n{LINE}\n"
        "Новогодний обмен подарками: ты — волшебник для одного человека, "
        "а кто-то втайне колдует для тебя ✨\n\n"
        "<i>Кто ты?</i>"
    )


def organization_list() -> str:
    return f"🎁 <b>Выбор организации</b>\n{LINE}\nВыбери, где хочешь участвовать:"


def organizer_home() -> str:
    return f"⚙️ <b>Организатор</b>\n{LINE}\nСоздай свою организацию или открой управление существующей:"


def created_room(code: str, invite_link: str, access_code: str) -> str:
    access = (
        f"\n🔐 Код для участников: <code>{esc(access_code)}</code>"
        if access_code
        else "\n🌐 Организация открытая — её можно найти в списке."
    )
    return (
        f"🎉 <b>Организация создана!</b> {ROOMS[code]['emoji']} <b>{esc(ROOMS[code]['title'])}</b>\n"
        f"{LINE}\nСсылка-приглашение:\n{invite_link}{access}\n\n"
        "Ты стал организатором и можешь настроить остальные параметры в управлении."
    )


def room_card(code: str, room, count: int, me) -> str:
    cfg = ROOMS[code]
    status = "🟢 Идёт набор участников" if room["status"] == "open" else "🎲 Жеребьёвка проведена"
    you = "✅ Ты в игре" if me else "➖ Ты пока не участвуешь"
    text = (
        f"{cfg['emoji']} <b>Тайный Санта · {cfg['title']}</b>\n{LINE}\n"
        f"{status}\n"
        f"👥 Участников: <b>{count}</b>\n"
        f"💰 Бюджет: <b>{esc(room['budget'])}</b>\n"
        f"📅 Обмен подарками: <b>{esc(room['deadline'])}</b>\n\n"
        f"{you}"
    )
    if me:
        text += f"\n\n🎁 <b>Твой вишлист</b>\n{quote(me['wishlist'])}"
    return text


def rules(code: str, room) -> str:
    cfg = ROOMS[code]
    return (
        f"📜 <b>Правила · {cfg['title']}</b>\n{LINE}\n"
        "1️⃣ Нажми «Участвовать» и напиши, что хочешь получить.\n"
        "2️⃣ Когда организатор проведёт жеребьёвку, бот пришлёт имя твоего подопечного и его вишлист.\n"
        f"3️⃣ Подарок в рамках бюджета: <b>{esc(room['budget'])}</b>.\n"
        f"4️⃣ Вручение: <b>{esc(room['deadline'])}</b>.\n"
        "5️⃣ Тайна — главное правило 🤫 Хочешь что-то уточнить — пиши подопечному "
        "анонимно прямо через бота.\n\n"
        "<i>После жеребьёвки выйти из игры нельзя — кто-то уже готовит тебе подарок 🎁</i>"
    )


def members(code: str, rows) -> str:
    cfg = ROOMS[code]
    if not rows:
        body = "<i>Пока никого нет. Стань первым! 🎄</i>"
    else:
        body = "\n".join(f"{i}. {esc(r['name'])}" for i, r in enumerate(rows, 1))
    return f"👥 <b>Участники · {cfg['title']}</b>\n{LINE}\n{body}"


# ---------- вход ----------
def ask_code(code: str) -> str:
    cfg = ROOMS[code]
    return (
        f"🔐 <b>{cfg['title']}</b>\n{LINE}\n"
        "Эта игра закрытая. Введи кодовое слово, которое дал организатор:"
    )


def wrong_code() -> str:
    return "❌ Код не подошёл. Попробуй ещё раз или нажми «Отмена»."


def ask_wishlist(code: str, joining: bool) -> str:
    cfg = ROOMS[code]
    head = "🎁 <b>Почти готово!</b>" if joining else "📝 <b>Твой вишлист</b>"
    tail = "Напиши «-», если хочешь сюрприз." if joining else "Отправь новый текст — он заменит старый."
    return (
        f"{head}\n{LINE}\n"
        f"{cfg['emoji']} {cfg['title']}\n\n"
        "Напиши одним сообщением, что бы тебе хотелось получить: хобби, любимые мелочи, "
        "чего точно не надо.\n\n"
        f"<i>{tail}</i>"
    )


def joined(code: str) -> str:
    return f"🎉 <b>Ты в игре!</b> {ROOMS[code]['emoji']}\nЖди жеребьёвку — бот напишет сам."


def wishlist_updated(code: str, participant) -> str:
    return (
        f"📝 <b>Вишлист подопечного обновлён</b> · {ROOMS[code]['title']}\n{LINE}\n"
        f"👤 {person(participant)}\n\n"
        f"🎁 <b>Новый вишлист</b>\n{quote(participant['wishlist'], '— не указан, придётся проявить фантазию —')}"
    )


def draw_reset_notification(code: str) -> str:
    return (
        f"♻️ <b>Жеребьёвка сброшена</b> · {ROOMS[code]['title']}\n{LINE}\n"
        "Предыдущие пары больше не действуют. Участники остаются в игре — "
        "организатор проведёт жеребьёвку заново.\n\n"
        "Пока ждёшь, можешь обновить свой вишлист в меню 🎁"
    )


def gift_prepared_notification(code: str) -> str:
    return (
        f"🎁 <b>Есть хорошие новости!</b> · {ROOMS[code]['title']}\n{LINE}\n"
        "Твой Тайный Санта отметил, что подарок для тебя уже готов. "
        "Кто именно — пока секрет 🤫"
    )


def countdown_message(code: str, label: str, wish: str) -> str:
    title = "Тестовый отсчёт" if code == "test" else ROOMS[code]["title"]
    return (
        f"🎅 <b>Пожелание от твоего Тайного Санты</b> · {title}\n"
        f"{LINE}\n"
        f"<b>{esc(label)}</b>\n\n"
        f"{esc(wish)}"
    )


def test_countdown_prompt() -> str:
    return (
        "🎄 <b>До Нового года осталась одна неделя</b>\n"
        f"{LINE}\n"
        "Напиши пожелание одним сообщением — тестовый отсчёт продолжится "
        "после твоего ответа."
    )


# ---------- подопечный и переписка ----------
def ward_card(code: str, ward, room, prepared: bool, given: bool) -> str:
    progress = (
        f"🎁 Подарок подготовлен: {'✅' if prepared else '⏳'}\n"
        f"🎉 Подарок вручен: {'✅' if given else '⏳'}"
    )
    return (
        f"🎅 <b>Твой подопечный</b> · {ROOMS[code]['title']}\n{LINE}\n"
        f"👤 {person(ward)}\n\n"
        f"🎁 <b>Вишлист</b>\n{quote(ward['wishlist'], '— не указан, придётся проявить фантазию —')}\n\n"
        f"💰 Бюджет: <b>{esc(room['budget'])}</b>\n"
        f"📅 Обмен: <b>{esc(room['deadline'])}</b>\n\n"
        f"<b>Выполнение задания</b>\n{progress}\n\n"
        "🤫 <i>Никому не говори, что ты его Санта!</i>"
    )


def draw_result(code: str, ward, room, person_chars: int | None = None) -> str:
    if person_chars is None:
        displayed_person = person(ward)
    else:
        name = ward["name"]
        details = name + (f" · @{ward['username']}" if ward["username"] else "")
        visible = details[:person_chars]
        displayed_person = (
            f"<b>{esc(visible[:len(name)])}</b>"
            f"{esc(visible[len(name):])}"
            if visible
            else "…"
        )
    return (
        f"🎲 <b>Жеребьёвка прошла!</b> {ROOMS[code]['emoji']} {ROOMS[code]['title']}\n{LINE}\n"
        "Ты — Тайный Санта для:\n\n"
        f"👤 {displayed_person}\n\n"
        f"🎁 <b>Вишлист</b>\n{quote(ward['wishlist'], '— не указан, придётся проявить фантазию —')}\n\n"
        f"💰 Бюджет: <b>{esc(room['budget'])}</b>\n"
        f"📅 Обмен: <b>{esc(room['deadline'])}</b>\n\n"
        "🤫 <i>Тсс! Это тайна.</i>"
    )


def chat_prompt(to_ward: bool) -> str:
    who = "подопечному" if to_ward else "своему Санте"
    return (
        f"💌 <b>Анонимное сообщение {who}</b>\n{LINE}\n"
        "Напиши текст одним сообщением — бот передаст его, не раскрывая тебя.\n"
        "<i>Только текст.</i>"
    )


def msg_from_santa(text: str) -> str:
    return f"💌 <b>Сообщение от твоего Тайного Санты</b>\n{LINE}\n{esc(text)}"


def msg_from_ward(text: str) -> str:
    return f"💌 <b>Ответ от твоего подопечного</b>\n{LINE}\n{esc(text)}"


def delivered() -> str:
    return "✅ Доставлено! Анонимность сохранена 🤫"


# ---------- админка ----------
def admin_home() -> str:
    return f"⚙️ <b>Управление</b>\n{LINE}\nВыбери часть, которой управляешь:"


def superadmin_home(page: int, page_count: int, total_rooms: int) -> str:
    return (
        f"🛡 <b>Суперадмин · организации</b>\n{LINE}\n"
        f"Всего организаций: <b>{total_rooms}</b>\n"
        f"Страница: <b>{page + 1}/{max(1, page_count)}</b>\n\n"
        "Выбери организацию, чтобы посмотреть участников или удалить её."
    )


def superadmin_room(code: str, room, participant_count: int) -> str:
    status = "🎲 Жеребьёвка проведена" if room["status"] == "drawn" else "🟢 Набор открыт"
    access = "🔐 Закрытая" if room["access_code"] else "🌐 Открытая"
    return (
        f"{ROOMS[code]['emoji']} <b>{esc(ROOMS[code]['title'])}</b>\n{LINE}\n"
        f"Код: <code>{esc(code)}</code>\n"
        f"Участников: <b>{participant_count}</b>\n"
        f"Статус: {status}\n"
        f"Доступ: {access}\n"
        f"Создатель ID: <code>{room['creator_id'] or '—'}</code>\n"
        f"Бюджет: <b>{esc(room['budget'])}</b>\n"
        f"Обмен: <b>{esc(room['deadline'])}</b>"
    )


def superadmin_participants(code: str, rows, page: int, page_count: int, total: int) -> str:
    if not rows:
        body = "<i>Участников пока нет.</i>"
    else:
        start = page * 10
        lines = []
        for i, row in enumerate(rows, 1):
            username = f" · @{esc(row['username'])}" if row["username"] else ""
            lines.append(
                f"{start + i}. {esc(row['name'])}{username} · <code>{row['user_id']}</code>"
            )
        body = "\n".join(lines)
    return (
        f"👥 <b>Участники · {ROOMS[code]['title']}</b>\n{LINE}\n"
        f"Всего: <b>{total}</b> · страница <b>{page + 1}/{max(1, page_count)}</b>\n\n"
        f"{body}\n\nВыбери участника ниже, чтобы удалить."
    )


def confirm_delete_room(code: str) -> str:
    return (
        f"⚠️ <b>Удалить организацию «{esc(ROOMS[code]['title'])}»?</b>\n{LINE}\n"
        "Будут безвозвратно удалены организация, все её участники, пары и история "
        "анонимных сообщений. Для встроенной организации удаление сохранится после перезапуска."
    )


def confirm_delete_participant(code: str, participant) -> str:
    username = f" · @{esc(participant['username'])}" if participant["username"] else ""
    return (
        f"⚠️ <b>Удалить участника?</b>\n{LINE}\n"
        f"{esc(participant['name'])}{username}\n"
        f"ID: <code>{participant['user_id']}</code>\n"
        f"Организация: <b>{esc(ROOMS[code]['title'])}</b>\n\n"
        "Участник и его анонимная переписка будут удалены. Удалять можно только "
        "до проведения жеребьёвки."
    )


def admin_panel(code: str, room, count: int) -> str:
    cfg = ROOMS[code]
    status = "🟢 набор открыт" if room["status"] == "open" else "🎲 жеребьёвка проведена"
    return (
        f"⚙️ <b>{cfg['emoji']} {cfg['title']}</b>\n{LINE}\n"
        f"Статус: {status}\n"
        f"👥 Участников: <b>{count}</b>\n"
        f"💰 Бюджет: <b>{esc(room['budget'])}</b>\n"
        f"📅 Обмен: <b>{esc(room['deadline'])}</b>"
    )


def admin_list(code: str, rows) -> str:
    cfg = ROOMS[code]
    if not rows:
        return f"📋 <b>{cfg['title']}</b>\n{LINE}\n<i>Участников пока нет.</i>"
    lines = []
    for i, r in enumerate(rows, 1):
        tag = f" (@{esc(r['username'])})" if r["username"] else ""
        mark = "🎁" if (r["wishlist"] or "").strip() else "▫️"
        lines.append(f"{i}. {esc(r['name'])}{tag} {mark}")
    body = "\n".join(lines)
    if len(body) > 3600:
        body = body[:3600] + "\n…"
    return f"📋 <b>{cfg['title']} · {len(rows)} чел.</b>\n{LINE}\n{body}\n\n🎁 — вишлист заполнен"


def broadcast_text(code: str, text: str) -> str:
    return f"📢 <b>От организатора · {ROOMS[code]['title']}</b>\n{LINE}\n{esc(text)}"
