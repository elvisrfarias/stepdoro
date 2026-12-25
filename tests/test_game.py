import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from stepdoro import game
from stepdoro.core import Store

MONDAY = date(2026, 12, 7)


class GameTest(unittest.TestCase):
    def state(self, minutes, goals=(60,) * 7, pending=0):
        """minutes: foco de cada dia a partir de segunda; o último é hoje."""
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder) / "d.json")
        store.settings["goals"] = list(goals)
        store.log = {(MONDAY + timedelta(days=i)).isoformat(): m * 60
                     for i, m in enumerate(minutes) if m}
        return game.summary(store, MONDAY + timedelta(days=len(minutes) - 1))

    def test_empty(self):
        s = self.state([0])
        self.assertEqual((s["xp"], s["level"], s["streak"], s["shields"]), (0, 1, 0, 1))

    def test_points_and_levels(self):
        s = self.state([60])  # 60 min + 20 por começar + 50 pela meta
        self.assertEqual((s["xp"], s["level"], s["streak"]), (130, 2, 1))
        self.assertEqual([game.level_floor(n) for n in (1, 2, 3, 4)], [0, 100, 300, 600])

    def test_starting_needs_two_minutes(self):
        self.assertEqual([self.state([m])["xp"] for m in (1, 2)], [1, 22])

    def test_today_does_not_break_streak(self):
        self.assertEqual(self.state([60, 60, 10])["streak"], 2)

    def test_day_off_does_not_break_streak(self):
        s = self.state([60, 0, 60], goals=(60, 0, 60, 60, 60, 60, 60))
        self.assertEqual((s["streak"], s["shields"]), (2, 1))

    def test_shield_covers_one_missed_day(self):
        s = self.state([60, 0, 60])
        self.assertEqual((s["streak"], s["shields"]), (2, 0))
        s = self.state([60, 0, 0, 60])
        self.assertEqual((s["streak"], s["best"]), (1, 1))
        self.assertEqual(self.state([60] * 5)["shields"], 2)
        self.assertEqual(self.state([60] * 15)["shields"], 2)  # no máximo dois

    def test_milestone(self):
        self.assertEqual(game.milestone(20, 50, 100), "Metade da meta! 💪")
        self.assertEqual(game.milestone(80, 100, 100), "Meta do dia batida! 🎉")
        for args in ((50, 60, 100), (100, 130, 100), (0, 30, 0)):
            self.assertIsNone(game.milestone(*args))

    def test_rewards(self):
        lines = game.rewards(self.state([60, 60, 30]), self.state([60, 60, 60]))
        self.assertIn("🔥 3 metas seguidas", lines)
        self.assertIn("🏆 Conquista: Embalou", lines)
        same = self.state([60])
        self.assertEqual(game.rewards(same, same), [])

    def test_blocks_left(self):
        self.assertEqual(game.headline("Marco", True), "Marco")
        self.assertIn(game.headline(None, True), game.PRAISE)
        for last in game.PRAISE * 5:
            self.assertNotEqual(game.headline(None, True, last), last)
        self.assertEqual(game.headline(None, False), "Bloco encerrado 👍")
        self.assertEqual(game.blocks_left(100, 25), "Faltam 4 blocos de 25 min")
        self.assertEqual(game.blocks_left(10, 25), "Falta 1 bloco de 25 min")


if __name__ == "__main__":
    unittest.main()
