from __future__ import annotations

import asyncio
import unittest
from datetime import datetime
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

from scheduler import (
    run_test_countdown_remaining,
    run_test_countdown_start,
    send_due_countdown_messages,
)


class FakeBot:
    def __init__(self):
        self.calls = []

    async def send_message(self, user_id: int, text: str):
        self.calls.append((user_id, text))


class CountdownSchedulerTests(unittest.TestCase):
    def test_due_events_are_sent_to_every_drawn_ward(self):
        bot = FakeBot()
        pair = {"room": "test_room", "santa_id": 1, "ward_id": 2}
        now = datetime(2027, 1, 1, tzinfo=ZoneInfo("Asia/Krasnoyarsk"))

        with (
            patch("scheduler.local_now", return_value=now),
            patch("scheduler.db.list_drawn_pairs", new=AsyncMock(return_value=[pair])),
            patch("scheduler.db.has_countdown_delivery", new=AsyncMock(return_value=False)),
            patch("scheduler.db.mark_countdown_delivery", new=AsyncMock()) as mark,
            patch(
                "scheduler.texts.countdown_message",
                side_effect=lambda code, label, wish: f"{label}|{wish}",
            ),
        ):
            sent = asyncio.run(send_due_countdown_messages(bot))

        self.assertEqual(sent, 8)
        self.assertEqual([call[0] for call in bot.calls], [2] * 8)
        self.assertEqual(mark.await_count, 8)


class CountdownTestModeTests(unittest.TestCase):
    def test_start_sends_14_day_message_then_prompts(self):
        bot = FakeBot()
        with patch("scheduler.asyncio.sleep", new=AsyncMock()) as sleep:
            asyncio.run(run_test_countdown_start(bot, [123, 456]))

        self.assertEqual(len(bot.calls), 4)
        self.assertIn("14 дней", bot.calls[0][1])
        self.assertIn("14 дней", bot.calls[1][1])
        self.assertIn("одна неделя", bot.calls[2][1])
        self.assertIn("одна неделя", bot.calls[3][1])
        sleep.assert_awaited_once()

    def test_remaining_sends_custom_wish_at_new_year(self):
        bot = FakeBot()
        with patch("scheduler.asyncio.sleep", new=AsyncMock()) as sleep:
            pairs = [
                {
                    "room": "test_room",
                    "santa_id": 1,
                    "ward_id": 123,
                    "wish": "Мой тест",
                },
                {
                    "room": "test_room",
                    "santa_id": 2,
                    "ward_id": 456,
                    "wish": "Второй тест",
                },
            ]
            asyncio.run(run_test_countdown_remaining(bot, pairs))

        self.assertEqual(len(bot.calls), 14)
        self.assertIn("одна неделя", bot.calls[0][1])
        self.assertIn("5 дней", bot.calls[2][1])
        self.assertIn("Мой тест", bot.calls[-2][1])
        self.assertIn("Второй тест", bot.calls[-1][1])
        self.assertIn("С Новым годом!", bot.calls[-1][1])
        self.assertEqual(sleep.await_count, 7)


if __name__ == "__main__":
    unittest.main()
