import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from stepdoro.core import DEFAULTS, SOUNDS, Store, Timer, clean_settings, parse_presets


class CoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "d.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_corrupt_file_is_kept(self):
        self.path.write_text("{oops")
        self.assertEqual(Store(self.path).log, {})
        self.assertEqual(len(list(self.path.parent.glob("*.bak"))), 1)

    def test_settings(self):
        self.path.write_text('{"tasks": [], "later": [], "log": {}}')  # formato antigo
        s = Store(self.path)
        self.assertEqual(s.settings, DEFAULTS)
        s.set("palette", "oceano")
        self.assertEqual(Store(self.path).settings["palette"], "oceano")
        old = clean_settings({"minutes": 10, "presets": [5, 10, 15, 25], "break": 7})
        self.assertEqual((old["minutes"], old["presets"][-1], old["break"]), (25, 60, 7))
        self.assertEqual(clean_settings({"minutes": 10, "version": 2})["minutes"], 10)
        self.assertEqual(clean_settings({"palette": "violeta", "version": 2})["palette"], "tomate")
        self.assertEqual(clean_settings({"palette": "violeta", "version": 3})["palette"], "violeta")
        self.assertEqual(clean_settings({"palette": "oceano"})["palette"], "oceano")
        for old, new in (("dark", "black"), ("black", "black"), ("system", "light")):
            self.assertEqual(clean_settings({"theme": old, "version": 3})["theme"], new)
        bad = {"palette": "x", "break": 0, "minutes": "9", "presets": [0], "sound": 1}
        self.assertEqual(clean_settings(bad), DEFAULTS)
        self.assertEqual(parse_presets("25, 5 10"), [5, 10, 25])
        for text in ("", "a", "0", "181", "1 2 3 4 5 6 7 8 9", "-5"):
            self.assertIsNone(parse_presets(text))

    def test_goal_by_weekday(self):
        store = Store(self.path)
        store.set("goals", [60, 120, 180, 240, 75, 300, 0])
        store = Store(self.path)
        for day, goal in ((21, 60), (22, 120), (25, 75), (26, 300), (27, 0)):  # seg a dom
            with patch("stepdoro.core.date") as fake:
                fake.today.return_value = date(2026, 12, day)
                self.assertEqual(store.goal_today(), goal)
        old = {"goal_week": 120, "goal_sat": 60, "goal_sun": 0}
        self.assertEqual(clean_settings(old)["goals"], [120] * 5 + [60, 0])
        for bad in ([1], [-1] * 7, [None] * 7, "x"):
            self.assertEqual(clean_settings({"goals": bad})["goals"], DEFAULTS["goals"])

    def test_past_days_keep_their_goal(self):
        store = Store(self.path)
        store.stats = {"2020-01-06": {"goal": 60}}
        self.assertEqual(store.goal(date(2020, 1, 6)), 60)
        self.assertEqual(store.goal(date(2020, 1, 7)), 180)
        store.log_block(60, True)
        store.set("goals", [30] * 7)
        self.assertEqual(store.goal_today(), 30)  # hoje segue o ajuste

    def test_old_file_with_tasks_is_copied(self):
        old = '{"tasks": [{"title": "x"}], "later": ["y"], "log": {"2026-12-01": 60}}'
        self.path.write_text(old)
        store = Store(self.path)
        store.save()
        self.assertEqual((store.later, store.log), (["y"], {"2026-12-01": 60}))
        self.assertNotIn("tasks", self.path.read_text())
        copy = self.path.with_name("dados-com-tarefas.json")
        self.assertEqual(copy.read_text(), old)
        self.assertEqual(Store(self.path).later, ["y"])

    def test_sounds_exist(self):
        folder = Path(__file__).parent.parent / "stepdoro"
        for name in SOUNDS:
            self.assertTrue((folder / f"{name}.wav").exists(), name)
        self.assertEqual(clean_settings({"focus_sound": "x"})["focus_sound"], "conquista")

    def test_timer_pause(self):
        now = [0]
        t = Timer(60, lambda: now[0])
        now[0] = 20
        t.toggle()
        now[0] = 500
        self.assertEqual(t.remaining, 40)
        t.toggle()
        self.assertEqual(t.paused_seconds, 480)
        now[0] = 1000
        self.assertEqual((t.remaining, t.paused_seconds), (0, 480))

    def test_day_stats(self):
        s = Store(self.path)
        s.log_block(1500.9, True, 30)
        s.log_block(300, False)
        s.log_block(0.5, False)  # menos de 1 segundo não conta
        s.log_rest(290)
        again = Store(self.path)
        self.assertEqual(list(again.log.values()), [1800])
        self.assertEqual(list(again.stats.values()), [
            {"focus": 1800, "paused": 30, "full": 1, "partial": 1, "rest": 290,
             "goal": again.goal_today()}])


if __name__ == "__main__":
    unittest.main()
