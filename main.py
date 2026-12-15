from __future__ import annotations

import asyncio
import copy
import logging
import os
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand

import db
from config import BOT_TOKEN, DB_PATH
from handlers_admin import router as admin_router
from handlers_user import router as user_router
from scheduler import run_countdown_scheduler


class ReadableFormatter(logging.Formatter):
    COLORS = {
        logging.DEBUG: "\033[36m",
        logging.INFO: "\033[32m",
        logging.WARNING: "\033[33m",
        logging.ERROR: "\033[31m",
        logging.CRITICAL: "\033[1;31m",
    }

    def __init__(self) -> None:
        super().__init__(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        self.use_colors = sys.stderr.isatty()

    def format(self, record: logging.LogRecord) -> str:
        if not self.use_colors:
            return super().format(record)
        colored_record = copy.copy(record)
        color = self.COLORS.get(record.levelno, "")
        if color:
            colored_record.levelname = f"{color}{record.levelname:<8}\033[0m"
        return super().format(colored_record)


async def main() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(ReadableFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[handler])
    if not BOT_TOKEN:
        raise SystemExit("Не задан BOT_TOKEN. Укажи его в переменных окружения (или в .env).")

    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    await db.init_db()

    bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(admin_router)   # админка раньше, fallback пользователя — в самом конце
    dp.include_router(user_router)

    await bot.set_my_commands([
        BotCommand(command="start", description="🎅 Главное меню"),
        BotCommand(command="menu", description="🎄 Выбрать часть"),
        BotCommand(command="admin", description="⚙️ Управление (организаторы)"),
        BotCommand(command="cancel", description="✖️ Отменить действие"),
        BotCommand(command="help", description="❓ Помощь"),
        BotCommand(command="test_wishes", description="🧪 Тест пожеланий"),
    ])
    await bot.delete_webhook(drop_pending_updates=True)
    countdown_task = asyncio.create_task(run_countdown_scheduler(bot))
    try:
        await dp.start_polling(bot)
    finally:
        countdown_task.cancel()
        await asyncio.gather(countdown_task, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(main())
