from __future__ import annotations

import asyncio
import os
import tempfile
import unittest

import db


class CountdownDatabaseTests(unittest.TestCase):
    def test_delivery_is_saved_and_drawn_pairs_are_listed(self):
        with tempfile.TemporaryDirectory() as directory:
            old_db_path = db.DB_PATH
            db.DB_PATH = os.path.join(directory, "test.db")
            try:
                asyncio.run(db.init_db())
                asyncio.run(
                    db.create_room(
                        "test_room",
                        "Test",
                        "🎄",
                        "500",
                        "soon",
                        "",
                        1,
                    )
                )
                asyncio.run(db.add_participant("test_room", 1, None, "Santa", ""))
                asyncio.run(db.add_participant("test_room", 2, None, "Ward", ""))
                asyncio.run(db.save_pairs("test_room", [(1, 2)]))
                asyncio.run(
                    db.mark_countdown_delivery(
                        "test_room",
                        1,
                        2,
                        "2027:1-hour",
                    )
                )

                self.assertTrue(
                    asyncio.run(
                        db.has_countdown_delivery(
                            "test_room",
                            1,
                            2,
                            "2027:1-hour",
                        )
                    )
                )
                pairs = asyncio.run(db.list_drawn_pairs())
                self.assertEqual(pairs[0]["ward_id"], 2)

                asyncio.run(
                    db.start_test_countdown([
                        ("test_room", 1, 2),
                        ("test_room", 3, 4),
                    ])
                )
                rows, remaining, submitted = asyncio.run(
                    db.save_test_wish(1, "Wish for ward 2")
                )
                self.assertTrue(submitted)
                self.assertEqual(remaining, 1)
                self.assertEqual(rows, [])

                rows, remaining, submitted = asyncio.run(
                    db.save_test_wish(3, "Wish for ward 4")
                )
                self.assertTrue(submitted)
                self.assertEqual(remaining, 0)
                self.assertEqual(
                    [(row["santa_id"], row["ward_id"], row["wish"]) for row in rows],
                    [
                        (1, 2, "Wish for ward 2"),
                        (3, 4, "Wish for ward 4"),
                    ],
                )

                rows, remaining, submitted = asyncio.run(
                    db.save_test_wish(3, "Duplicate")
                )
                self.assertFalse(submitted)
                self.assertEqual(remaining, 0)
                self.assertEqual(rows, [])
            finally:
                db.DB_PATH = old_db_path


if __name__ == "__main__":
    unittest.main()
