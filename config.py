from __future__ import annotations

import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
DB_PATH = os.getenv("DB_PATH", "santa.db")
TIMEZONE = os.getenv("TIMEZONE", "Asia/Krasnoyarsk")


def _ids(value: str) -> set[int]:
    return {int(x) for x in value.replace(" ", "").split(",") if x.strip().isdigit()}


ADMIN_IDS = _ids(os.getenv("ADMIN_IDS", ""))

# Встроенные организации. Пользовательские организации загружаются из SQLite.
ROOMS: dict[str, dict] = {
    "oib": {
        "title": "9ОИБ-1.25",
        "emoji": "🛡",
        "tagline": "группа информационной безопасности",
        "admins": _ids(os.getenv("OIB_ADMINS", "")),
        "code": os.getenv("OIB_CODE", "").strip(),
        "budget": "500 ₽",
        "deadline": "будет объявлена организатором",
    },
    "media": {
        "title": "Медиа Центр",
        "emoji": "📸",
        "tagline": "команда фото, видео и монтажа",
        "admins": _ids(os.getenv("MEDIA_ADMINS", "")),
        "code": os.getenv("MEDIA_CODE", "").strip(),
        "budget": "500 ₽",
        "deadline": "будет объявлена организатором",
    },
}

DEFAULT_ROOMS = {code: cfg.copy() for code, cfg in ROOMS.items()}


def is_admin(user_id: int, room: str) -> bool:
    config = ROOMS.get(room)
    if not config:
        return False
    return (
        user_id in ADMIN_IDS
        or user_id in config["admins"]
        or config.get("creator_id") == user_id
    )


def is_superadmin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


def admin_rooms(user_id: int) -> list[str]:
    return [code for code in ROOMS if is_admin(user_id, code)]
