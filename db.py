from __future__ import annotations

import aiosqlite

from config import ADMIN_IDS, DB_PATH, DEFAULT_ROOMS, ROOMS

SCHEMA = """
CREATE TABLE IF NOT EXISTS rooms (
    code     TEXT PRIMARY KEY,
    budget   TEXT NOT NULL,
    deadline TEXT NOT NULL,
    status   TEXT NOT NULL DEFAULT 'open',     -- open | drawn
    title       TEXT NOT NULL DEFAULT '',
    emoji       TEXT NOT NULL DEFAULT '🎄',
    tagline     TEXT NOT NULL DEFAULT '',
    access_code TEXT NOT NULL DEFAULT '',
    creator_id  INTEGER,
    is_default  INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS deleted_default_rooms (
    code TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS room_admins (
    room       TEXT    NOT NULL,
    username   TEXT    NOT NULL,
    user_id    INTEGER,
    added_by   INTEGER NOT NULL,
    created_at TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (room, username)
);
CREATE TABLE IF NOT EXISTS participants (
    room      TEXT    NOT NULL,
    user_id   INTEGER NOT NULL,
    username  TEXT,
    name      TEXT    NOT NULL,
    wishlist  TEXT    NOT NULL DEFAULT '',
    joined_at TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (room, user_id)
);
CREATE TABLE IF NOT EXISTS pairs (
    room     TEXT    NOT NULL,
    santa_id INTEGER NOT NULL,
    ward_id  INTEGER NOT NULL,
    prepared INTEGER NOT NULL DEFAULT 0,
    given    INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (room, santa_id)
);
CREATE TABLE IF NOT EXISTS anonymous_messages (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    room         TEXT    NOT NULL,
    sender_id    INTEGER NOT NULL,
    recipient_id INTEGER NOT NULL,
    text         TEXT    NOT NULL,
    sent_at      TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS countdown_deliveries (
    room      TEXT    NOT NULL,
    santa_id  INTEGER NOT NULL,
    ward_id   INTEGER NOT NULL,
    event_key TEXT    NOT NULL,
    sent_at   TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (room, santa_id, ward_id, event_key)
);
CREATE TABLE IF NOT EXISTS test_countdown (
    room      TEXT    NOT NULL,
    santa_id  INTEGER NOT NULL,
    ward_id   INTEGER NOT NULL,
    wish      TEXT,
    sent      INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (room, santa_id, ward_id)
);
"""


async def _all(query: str, params: tuple = ()):
    async with aiosqlite.connect(DB_PATH) as conn:
        conn.row_factory = aiosqlite.Row
        async with conn.execute(query, params) as cur:
            return await cur.fetchall()


async def _one(query: str, params: tuple = ()):
    rows = await _all(query, params)
    return rows[0] if rows else None


async def _run(query: str, params: tuple = ()):
    async with aiosqlite.connect(DB_PATH) as conn:
        await conn.execute(query, params)
        await conn.commit()


async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as conn:
        await conn.executescript(SCHEMA)
        async with conn.execute("PRAGMA table_info(rooms)") as cur:
            room_columns = {row[1] for row in await cur.fetchall()}
        room_migrations = {
            "title": "TEXT NOT NULL DEFAULT ''",
            "emoji": "TEXT NOT NULL DEFAULT '🎄'",
            "tagline": "TEXT NOT NULL DEFAULT ''",
            "access_code": "TEXT NOT NULL DEFAULT ''",
            "creator_id": "INTEGER",
            "is_default": "INTEGER NOT NULL DEFAULT 0",
        }
        for column, definition in room_migrations.items():
            if column not in room_columns:
                await conn.execute(f"ALTER TABLE rooms ADD COLUMN {column} {definition}")

        async with conn.execute("PRAGMA table_info(pairs)") as cur:
            pair_columns = {row[1] for row in await cur.fetchall()}
        if "prepared" not in pair_columns:
            await conn.execute("ALTER TABLE pairs ADD COLUMN prepared INTEGER NOT NULL DEFAULT 0")
        if "given" not in pair_columns:
            await conn.execute("ALTER TABLE pairs ADD COLUMN given INTEGER NOT NULL DEFAULT 0")
        async with conn.execute("SELECT code FROM deleted_default_rooms") as cur:
            deleted_defaults = {row[0] for row in await cur.fetchall()}
        for code, cfg in DEFAULT_ROOMS.items():
            if code in deleted_defaults:
                continue
            await conn.execute(
                """INSERT OR IGNORE INTO rooms(
                       code, budget, deadline, title, emoji, tagline, access_code, is_default
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, 1)""",
                (
                    code,
                    cfg["budget"],
                    cfg["deadline"],
                    cfg["title"],
                    cfg["emoji"],
                    cfg["tagline"],
                    cfg["code"],
                ),
            )
            await conn.execute(
                """UPDATE rooms SET title = ?, emoji = ?, tagline = ?, access_code = ?, is_default = 1
                   WHERE code = ?""",
                (cfg["title"], cfg["emoji"], cfg["tagline"], cfg["code"], code),
            )
        conn.row_factory = aiosqlite.Row
        async with conn.execute("SELECT * FROM rooms") as cur:
            persisted_rooms = await cur.fetchall()
        ROOMS.clear()
        for row in persisted_rooms:
            code = row["code"]
            defaults = DEFAULT_ROOMS.get(code, {})
            ROOMS[code] = {
                "title": row["title"],
                "emoji": row["emoji"],
                "tagline": row["tagline"],
                "admins": defaults.get("admins", set()),
                "code": row["access_code"],
                "budget": row["budget"],
                "deadline": row["deadline"],
                "creator_id": row["creator_id"],
                "is_default": bool(row["is_default"]),
            }
        await conn.commit()


# ---------- комнаты ----------
async def get_room(code: str):
    return await _one("SELECT * FROM rooms WHERE code = ?", (code,))


async def list_available_rooms(user_id: int):
    return await _all(
        """SELECT code FROM rooms
           WHERE is_default = 1 OR access_code = ''
              OR EXISTS (
                  SELECT 1 FROM participants
                  WHERE participants.room = rooms.code AND participants.user_id = ?
              )
           ORDER BY title COLLATE NOCASE""",
        (user_id,),
    )


async def list_rooms_with_counts():
    return await _all(
        """SELECT rooms.code, rooms.title, rooms.emoji, rooms.status,
                  COUNT(participants.user_id) AS participant_count
           FROM rooms
           LEFT JOIN participants ON participants.room = rooms.code
           GROUP BY rooms.code
           ORDER BY rooms.title COLLATE NOCASE"""
    )


async def list_participants_page(room: str, limit: int, offset: int):
    rows = await _all(
        """SELECT * FROM participants WHERE room = ?
           ORDER BY joined_at, user_id LIMIT ? OFFSET ?""",
        (room, limit, offset),
    )
    total = await count_participants(room)
    return rows, total


async def create_room(
    code: str,
    title: str,
    emoji: str,
    budget: str,
    deadline: str,
    access_code: str,
    creator_id: int,
) -> None:
    await _run(
        """INSERT INTO rooms(
               code, title, emoji, tagline, budget, deadline, access_code, creator_id
           ) VALUES (?, ?, ?, '', ?, ?, ?, ?)""",
        (code, title, emoji, budget, deadline, access_code, creator_id),
    )
    ROOMS[code] = {
        "title": title,
        "emoji": emoji,
        "tagline": "",
        "admins": set(),
        "code": access_code,
        "budget": budget,
        "deadline": deadline,
        "creator_id": creator_id,
        "is_default": False,
    }


async def is_room_admin(room: str, user_id: int, username: str | None = None) -> bool:
    config = ROOMS.get(room)
    if not config:
        return False
    if (
        user_id in ADMIN_IDS
        or user_id in config["admins"]
        or config.get("creator_id") == user_id
    ):
        return True
    if username:
        normalized_username = username.lstrip("@").lower()
        async with aiosqlite.connect(DB_PATH) as conn:
            async with conn.execute(
                """SELECT username FROM room_admins
                   WHERE room = ? AND (
                       user_id = ? OR username = ? COLLATE NOCASE
                   ) LIMIT 1""",
                (room, user_id, normalized_username),
            ) as cur:
                row = await cur.fetchone()
            if row:
                await conn.execute(
                    """UPDATE room_admins SET user_id = ?
                       WHERE room = ? AND username = ? COLLATE NOCASE""",
                    (user_id, room, row[0]),
                )
                await conn.commit()
                return True
    async with aiosqlite.connect(DB_PATH) as conn:
        async with conn.execute(
            "SELECT 1 FROM room_admins WHERE room = ? AND user_id = ? LIMIT 1",
            (room, user_id),
        ) as cur:
            return await cur.fetchone() is not None


async def list_admin_rooms(user_id: int, username: str | None = None) -> list[str]:
    codes = []
    for code in ROOMS:
        if await is_room_admin(code, user_id, username):
            codes.append(code)
    return codes


async def add_room_admin(room: str, username: str, added_by: int) -> bool:
    normalized_username = username.lstrip("@").lower()
    async with aiosqlite.connect(DB_PATH) as conn:
        async with conn.execute(
            "SELECT creator_id FROM rooms WHERE code = ?",
            (room,),
        ) as cur:
            if not await cur.fetchone():
                return False
        async with conn.execute(
            """INSERT OR IGNORE INTO room_admins(room, username, added_by)
               VALUES (?, ?, ?)""",
            (room, normalized_username, added_by),
        ) as cur:
            added = cur.rowcount > 0
        await conn.commit()
        return added


async def set_room_field(code: str, field: str, value: str) -> None:
    assert field in {"budget", "deadline", "status"}
    await _run(f"UPDATE rooms SET {field} = ? WHERE code = ?", (value, code))


# ---------- участники ----------
async def add_participant(room: str, user_id: int, username: str | None, name: str, wishlist: str):
    await _run(
        """INSERT INTO participants(room, user_id, username, name, wishlist)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(room, user_id) DO UPDATE SET
               username = excluded.username, name = excluded.name, wishlist = excluded.wishlist""",
        (room, user_id, username, name, wishlist),
    )


async def remove_participant(room: str, user_id: int) -> None:
    await _run("DELETE FROM participants WHERE room = ? AND user_id = ?", (room, user_id))


async def superadmin_remove_participant(room: str, user_id: int) -> str:
    async with aiosqlite.connect(DB_PATH) as conn:
        await conn.execute("BEGIN IMMEDIATE")
        async with conn.execute("SELECT status FROM rooms WHERE code = ?", (room,)) as cur:
            room_row = await cur.fetchone()
        if not room_row:
            await conn.rollback()
            return "room_not_found"
        if room_row[0] == "drawn":
            await conn.rollback()
            return "drawn"
        async with conn.execute(
            "SELECT 1 FROM participants WHERE room = ? AND user_id = ?",
            (room, user_id),
        ) as cur:
            participant = await cur.fetchone()
        if not participant:
            await conn.rollback()
            return "participant_not_found"
        await conn.execute("DELETE FROM participants WHERE room = ? AND user_id = ?", (room, user_id))
        await conn.execute("DELETE FROM pairs WHERE room = ? AND (santa_id = ? OR ward_id = ?)",
                           (room, user_id, user_id))
        await conn.execute(
            "DELETE FROM anonymous_messages WHERE room = ? AND (sender_id = ? OR recipient_id = ?)",
            (room, user_id, user_id),
        )
        await conn.execute(
            "DELETE FROM countdown_deliveries "
            "WHERE room = ? AND (santa_id = ? OR ward_id = ?)",
            (room, user_id, user_id),
        )
        await conn.commit()
        return "deleted"


async def superadmin_delete_room(room: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as conn:
        await conn.execute("BEGIN IMMEDIATE")
        async with conn.execute("SELECT is_default FROM rooms WHERE code = ?", (room,)) as cur:
            room_row = await cur.fetchone()
        if not room_row:
            await conn.rollback()
            return False
        if room_row[0]:
            await conn.execute(
                "INSERT OR IGNORE INTO deleted_default_rooms(code) VALUES (?)",
                (room,),
            )
        await conn.execute("DELETE FROM participants WHERE room = ?", (room,))
        await conn.execute("DELETE FROM pairs WHERE room = ?", (room,))
        await conn.execute("DELETE FROM anonymous_messages WHERE room = ?", (room,))
        await conn.execute("DELETE FROM countdown_deliveries WHERE room = ?", (room,))
        await conn.execute("DELETE FROM room_admins WHERE room = ?", (room,))
        await conn.execute("DELETE FROM rooms WHERE code = ?", (room,))
        await conn.commit()
    ROOMS.pop(room, None)
    return True


async def get_participant(room: str, user_id: int):
    return await _one("SELECT * FROM participants WHERE room = ? AND user_id = ?", (room, user_id))


async def list_participants(room: str):
    return await _all("SELECT * FROM participants WHERE room = ? ORDER BY joined_at, user_id", (room,))


async def count_participants(room: str) -> int:
    row = await _one("SELECT COUNT(*) AS c FROM participants WHERE room = ?", (room,))
    return row["c"]


async def set_wishlist(room: str, user_id: int, wishlist: str) -> None:
    await _run("UPDATE participants SET wishlist = ? WHERE room = ? AND user_id = ?", (wishlist, room, user_id))


# ---------- жеребьёвка ----------
async def save_pairs(room: str, pairs: list[tuple[int, int]]) -> None:
    async with aiosqlite.connect(DB_PATH) as conn:
        await conn.execute("DELETE FROM pairs WHERE room = ?", (room,))
        await conn.executemany(
            "INSERT INTO pairs(room, santa_id, ward_id) VALUES (?, ?, ?)",
            [(room, s, w) for s, w in pairs],
        )
        await conn.execute("UPDATE rooms SET status = 'drawn' WHERE code = ?", (room,))
        await conn.commit()


async def get_ward_id(room: str, santa_id: int) -> int | None:
    row = await _one("SELECT ward_id FROM pairs WHERE room = ? AND santa_id = ?", (room, santa_id))
    return row["ward_id"] if row else None


async def get_santa_id(room: str, ward_id: int) -> int | None:
    row = await _one("SELECT santa_id FROM pairs WHERE room = ? AND ward_id = ?", (room, ward_id))
    return row["santa_id"] if row else None


async def get_task_progress(room: str, santa_id: int):
    return await _one(
        "SELECT prepared, given FROM pairs WHERE room = ? AND santa_id = ?",
        (room, santa_id),
    )


async def list_drawn_pairs():
    return await _all(
        """SELECT pairs.room, pairs.santa_id, pairs.ward_id
           FROM pairs
           JOIN rooms ON rooms.code = pairs.room
           WHERE rooms.status = 'drawn'
           ORDER BY pairs.room, pairs.santa_id"""
    )


async def has_countdown_delivery(
    room: str,
    santa_id: int,
    ward_id: int,
    event_key: str,
) -> bool:
    row = await _one(
        """SELECT 1 FROM countdown_deliveries
           WHERE room = ? AND santa_id = ? AND ward_id = ? AND event_key = ?""",
        (room, santa_id, ward_id, event_key),
    )
    return row is not None


async def mark_countdown_delivery(
    room: str,
    santa_id: int,
    ward_id: int,
    event_key: str,
) -> None:
    await _run(
        """INSERT OR IGNORE INTO countdown_deliveries(room, santa_id, ward_id, event_key)
           VALUES (?, ?, ?, ?)""",
        (room, santa_id, ward_id, event_key),
    )


async def start_test_countdown(pairs: list[tuple[str, int, int]]) -> None:
    async with aiosqlite.connect(DB_PATH) as conn:
        await conn.execute("BEGIN IMMEDIATE")
        await conn.execute("DELETE FROM test_countdown")
        await conn.executemany(
            """INSERT INTO test_countdown(room, santa_id, ward_id)
               VALUES (?, ?, ?)""",
            pairs,
        )
        await conn.commit()


async def is_test_wish_pending(santa_id: int) -> bool:
    row = await _one(
        """SELECT 1 FROM test_countdown
           WHERE santa_id = ? AND wish IS NULL
           LIMIT 1""",
        (santa_id,),
    )
    return row is not None


async def save_test_wish(santa_id: int, wish: str) -> tuple[list, int, bool]:
    async with aiosqlite.connect(DB_PATH) as conn:
        conn.row_factory = aiosqlite.Row
        await conn.execute("BEGIN IMMEDIATE")
        async with conn.execute(
            """UPDATE test_countdown SET wish = ?
               WHERE santa_id = ? AND wish IS NULL""",
            (wish, santa_id),
        ) as cur:
            submitted = cur.rowcount > 0
        async with conn.execute(
            """SELECT COUNT(DISTINCT santa_id) FROM test_countdown
               WHERE wish IS NULL""",
        ) as cur:
            remaining = (await cur.fetchone())[0]
        complete_rows = []
        if submitted and remaining == 0:
            async with conn.execute(
                """SELECT room, santa_id, ward_id, wish
                   FROM test_countdown
                   WHERE sent = 0
                   ORDER BY room, santa_id"""
            ) as cur:
                complete_rows = await cur.fetchall()
            await conn.execute(
                "UPDATE test_countdown SET sent = 1 WHERE sent = 0",
            )
        await conn.commit()
        return complete_rows, remaining, submitted


async def mark_task_progress(room: str, santa_id: int, stage: str) -> bool:
    if stage == "prepared":
        query = "UPDATE pairs SET prepared = 1 WHERE room = ? AND santa_id = ? AND prepared = 0"
    elif stage == "given":
        query = (
            "UPDATE pairs SET given = 1 "
            "WHERE room = ? AND santa_id = ? AND prepared = 1 AND given = 0"
        )
    else:
        raise ValueError(f"Unknown task progress stage: {stage}")

    async with aiosqlite.connect(DB_PATH) as conn:
        async with conn.execute(query, (room, santa_id)) as cur:
            updated = cur.rowcount > 0
        await conn.commit()
        return updated


async def unmark_task_progress(room: str, santa_id: int, stage: str) -> None:
    if stage != "prepared":
        raise ValueError(f"Cannot undo task progress stage: {stage}")
    await _run(
        "UPDATE pairs SET prepared = 0 WHERE room = ? AND santa_id = ? AND prepared = 1 AND given = 0",
        (room, santa_id),
    )


async def save_anonymous_message(
    room: str,
    sender_id: int,
    recipient_id: int,
    text: str,
) -> None:
    await _run(
        """INSERT INTO anonymous_messages(room, sender_id, recipient_id, text)
           VALUES (?, ?, ?, ?)""",
        (room, sender_id, recipient_id, text),
    )


async def reset_room(room: str) -> None:
    async with aiosqlite.connect(DB_PATH) as conn:
        await conn.execute("DELETE FROM pairs WHERE room = ?", (room,))
        await conn.execute("UPDATE rooms SET status = 'open' WHERE code = ?", (room,))
        await conn.commit()
