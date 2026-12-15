from __future__ import annotations

import asyncio
import logging

import aiosqlite
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

import db
import texts
from countdown import countdown_event_templates, due_events, local_now, next_event


logger = logging.getLogger(__name__)
TEST_INTERVAL_SECONDS = 5


async def send_due_countdown_messages(bot: Bot) -> int:
    now = local_now()
    events = due_events(now)
    if not events:
        return 0

    pairs = await db.list_drawn_pairs()
    sent = 0
    for event in events:
        for pair in pairs:
            room = pair["room"]
            santa_id = pair["santa_id"]
            ward_id = pair["ward_id"]
            if await db.has_countdown_delivery(room, santa_id, ward_id, event.key):
                continue
            try:
                await bot.send_message(
                    ward_id,
                    texts.countdown_message(room, event.label, event.wish),
                )
            except TelegramAPIError:
                logger.exception(
                    "Could not send countdown event %s for room %s to user %s",
                    event.key,
                    room,
                    ward_id,
                )
                continue
            await db.mark_countdown_delivery(room, santa_id, ward_id, event.key)
            sent += 1
    return sent


async def run_countdown_scheduler(bot: Bot) -> None:
    while True:
        try:
            await send_due_countdown_messages(bot)
        except aiosqlite.Error:
            logger.exception("Could not read or update countdown deliveries")
        now = local_now()
        delay = max(1.0, (next_event(now).scheduled_at - now).total_seconds())
        await asyncio.sleep(delay)


async def run_test_countdown_start(bot: Bot, recipient_ids: list[int]) -> None:
    events = countdown_event_templates()
    _, label, wish = events[0]
    for recipient_id in recipient_ids:
        try:
            await bot.send_message(
                recipient_id,
                texts.countdown_message("test", label, wish),
            )
        except TelegramAPIError:
            logger.exception("Could not send test countdown to user %s", recipient_id)
    await asyncio.sleep(TEST_INTERVAL_SECONDS)
    for recipient_id in recipient_ids:
        try:
            await bot.send_message(recipient_id, texts.test_countdown_prompt())
        except TelegramAPIError:
            logger.exception("Could not prompt test countdown user %s", recipient_id)


async def run_test_countdown_remaining(
    bot: Bot,
    pairs: list,
) -> None:
    events = countdown_event_templates()
    _, label, default_wish = events[1]
    for pair in pairs:
        try:
            await bot.send_message(
                pair["ward_id"],
                texts.countdown_message("test", label, default_wish),
            )
        except TelegramAPIError:
            logger.exception(
                "Could not send test weekly countdown for room %s to user %s",
                pair["room"],
                pair["ward_id"],
            )
    await asyncio.sleep(TEST_INTERVAL_SECONDS)
    for index, (_, label, default_wish) in enumerate(events[2:], start=2):
        is_new_year = index == len(events) - 1
        for pair in pairs:
            try:
                await bot.send_message(
                    pair["ward_id"],
                    texts.countdown_message(
                        "test",
                        label,
                        pair["wish"] if is_new_year else default_wish,
                    ),
                )
            except TelegramAPIError:
                logger.exception(
                    "Could not send test countdown event for room %s to user %s",
                    pair["room"],
                    pair["ward_id"],
                )
        await asyncio.sleep(TEST_INTERVAL_SECONDS)
