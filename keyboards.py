from __future__ import annotations

from aiogram.types import InlineKeyboardButton as Btn, InlineKeyboardMarkup as Markup

from callbacks import AdmCb, Cb, SuperCb
from config import ROOMS


def _kb(rows: list[list[Btn]]) -> Markup:
    return Markup(inline_keyboard=rows)


def home_kb() -> Markup:
    return _kb([
        [Btn(text="🎁 Я участник", callback_data=Cb(a="participant").pack())],
        [Btn(text="⚙️ Я организатор", callback_data=Cb(a="organizer").pack())],
    ])


def organizations_kb(codes: list[str]) -> Markup:
    rows = [
        [Btn(text=f"{ROOMS[code]['emoji']} {ROOMS[code]['title']}", callback_data=Cb(a="room", r=code).pack())]
        for code in codes
    ]
    rows.append([Btn(text="◀️ Назад", callback_data=Cb(a="home").pack())])
    return _kb(rows)


def organizer_home_kb(codes: list[str]) -> Markup:
    rows = [[Btn(text="➕ Создать организацию", callback_data=Cb(a="create_room").pack())]]
    rows.extend(
        [Btn(text=f"⚙️ {ROOMS[code]['emoji']} {ROOMS[code]['title']}",
             callback_data=AdmCb(a="room", r=code).pack())]
        for code in codes
    )
    rows.append([Btn(text="◀️ Назад", callback_data=Cb(a="home").pack())])
    return _kb(rows)


def create_room_cancel_kb() -> Markup:
    return _kb([[Btn(text="✖️ Отмена", callback_data=Cb(a="home").pack())]])


def room_kb(code: str, joined: bool, drawn: bool, admin: bool) -> Markup:
    rows: list[list[Btn]] = []
    if not drawn:
        if joined:
            rows.append([Btn(text="📝 Мой вишлист", callback_data=Cb(a="wish", r=code).pack()),
                         Btn(text="🚪 Выйти", callback_data=Cb(a="leave", r=code).pack())])
        else:
            rows.append([Btn(text="🎁 Участвовать", callback_data=Cb(a="join", r=code).pack())])
    elif joined:
        rows.append([Btn(text="🎅 Мой подопечный", callback_data=Cb(a="ward", r=code).pack())])
        rows.append([Btn(text="📝 Мой вишлист", callback_data=Cb(a="wish", r=code).pack())])
    rows.append([Btn(text="👥 Участники", callback_data=Cb(a="members", r=code).pack()),
                 Btn(text="📜 Правила", callback_data=Cb(a="rules", r=code).pack())])
    if admin:
        rows.append([Btn(text="⚙️ Управление", callback_data=AdmCb(a="room", r=code).pack())])
    rows.append([Btn(text="◀️ Назад", callback_data=Cb(a="home").pack())])
    return _kb(rows)


def cancel_kb(code: str) -> Markup:
    return _kb([[Btn(text="✖️ Отмена", callback_data=Cb(a="room", r=code).pack())]])


def back_kb(code: str) -> Markup:
    return _kb([[Btn(text="◀️ В меню", callback_data=Cb(a="room", r=code).pack())]])


def ward_kb(code: str, prepared: bool, given: bool) -> Markup:
    rows: list[list[Btn]] = []
    if not prepared:
        rows.append([Btn(text="🎁 Подарок подготовлен", callback_data=Cb(a="task_ready", r=code).pack())])
    elif not given:
        rows.append([Btn(text="✅ Подарок вручен", callback_data=Cb(a="task_given", r=code).pack())])
    rows.extend([
        [Btn(text="💌 Написать анонимно", callback_data=Cb(a="chat_ward", r=code).pack())],
        [Btn(text="◀️ Назад", callback_data=Cb(a="room", r=code).pack())],
    ])
    return _kb(rows)


def reply_to_santa_kb(code: str) -> Markup:
    return _kb([[Btn(text="↩️ Ответить Санте", callback_data=Cb(a="chat_santa", r=code).pack())]])


def reply_to_ward_kb(code: str) -> Markup:
    return _kb([[Btn(text="↩️ Ответить подопечному", callback_data=Cb(a="chat_ward", r=code).pack())]])


# ---------- админка ----------
def admin_rooms_kb(codes: list[str]) -> Markup:
    rows = [[Btn(text=f"{ROOMS[c]['emoji']} {ROOMS[c]['title']}",
                 callback_data=AdmCb(a="room", r=c).pack())] for c in codes]
    return _kb(rows)


def admin_panel_kb(code: str, drawn: bool, can_manage_admins: bool = False) -> Markup:
    A = lambda a: AdmCb(a=a, r=code).pack()  # noqa: E731
    rows = [
        [Btn(text="📋 Список участников", callback_data=A("list"))],
        [Btn(text="💰 Бюджет", callback_data=A("budget")), Btn(text="📅 Дата обмена", callback_data=A("deadline"))],
        [Btn(text="📢 Рассылка", callback_data=A("cast"))],
    ]
    if drawn:
        rows.append([Btn(text="♻️ Сбросить жеребьёвку", callback_data=A("reset"))])
    else:
        rows.append([Btn(text="🎲 Провести жеребьёвку", callback_data=A("draw"))])
    if can_manage_admins:
        rows.append([Btn(text="➕ Добавить администратора", callback_data=A("addadmin"))])
    rows.append([Btn(text="◀️ В меню участника", callback_data=Cb(a="room", r=code).pack())])
    return _kb(rows)


def confirm_kb(code: str, go: str) -> Markup:
    return _kb([[Btn(text="✅ Да", callback_data=AdmCb(a=go, r=code).pack()),
                 Btn(text="✖️ Нет", callback_data=AdmCb(a="room", r=code).pack())]])


def admin_back_kb(code: str) -> Markup:
    return _kb([[Btn(text="◀️ К управлению", callback_data=AdmCb(a="room", r=code).pack())]])


SUPER_PAGE_SIZE = 10


def superadmin_rooms_kb(rows, page: int, page_count: int) -> Markup:
    start = page * SUPER_PAGE_SIZE
    buttons = [
        [Btn(
            text=f"{row['emoji']} {row['title']} · {row['participant_count']} чел.",
            callback_data=SuperCb(a="room", r=row["code"]).pack(),
        )]
        for row in rows[start:start + SUPER_PAGE_SIZE]
    ]
    buttons.extend(_super_page_controls("home", page, page_count))
    buttons.append([Btn(text="◀️ В меню", callback_data=Cb(a="home").pack())])
    return _kb(buttons)


def superadmin_room_kb(code: str) -> Markup:
    return _kb([
        [Btn(text="👥 Участники", callback_data=SuperCb(a="members", r=code).pack())],
        [Btn(text="➕ Добавить администратора", callback_data=SuperCb(a="addadmin", r=code).pack())],
        [Btn(text="🗑 Удалить организацию", callback_data=SuperCb(a="delete_room", r=code).pack())],
        [Btn(text="◀️ К организациям", callback_data=SuperCb(a="home").pack())],
    ])


def superadmin_participants_kb(code: str, rows, page: int, page_count: int) -> Markup:
    buttons = []
    for participant in rows:
        label = participant["name"]
        if participant["username"]:
            label += f" · @{participant['username']}"
        buttons.append([Btn(
            text=f"🗑 {label[:50]}",
            callback_data=SuperCb(a="delete_user", r=code, u=participant["user_id"]).pack(),
        )])
    buttons.extend(_super_page_controls("members", page, page_count, code))
    buttons.append([Btn(text="◀️ К организации", callback_data=SuperCb(a="room", r=code).pack())])
    return _kb(buttons)


def superadmin_confirm_room_kb(code: str) -> Markup:
    return _kb([[
        Btn(text="✅ Удалить навсегда", callback_data=SuperCb(a="delete_room_yes", r=code).pack()),
        Btn(text="✖️ Отмена", callback_data=SuperCb(a="room", r=code).pack()),
    ]])


def superadmin_confirm_user_kb(code: str, user_id: int, page: int) -> Markup:
    return _kb([[
        Btn(
            text="✅ Удалить участника",
            callback_data=SuperCb(a="delete_user_yes", r=code, u=user_id, p=page).pack(),
        ),
        Btn(
            text="✖️ Отмена",
            callback_data=SuperCb(a="members", r=code, p=page).pack(),
        ),
    ]])


def _super_page_controls(action: str, page: int, page_count: int, code: str = "") -> list[list[Btn]]:
    if page_count <= 1:
        return []
    previous_page = max(0, page - 1)
    next_page = min(page_count - 1, page + 1)
    return [[
        Btn(
            text="◀️",
            callback_data=SuperCb(a=action, r=code, p=previous_page).pack(),
        ),
        Btn(text=f"{page + 1}/{page_count}", callback_data=SuperCb(a=action, r=code, p=page).pack()),
        Btn(
            text="▶️",
            callback_data=SuperCb(a=action, r=code, p=next_page).pack(),
        ),
    ]]
