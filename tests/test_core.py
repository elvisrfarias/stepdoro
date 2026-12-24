import tempfile
import unittest
from pathlib import Path

from stepdoro.core import DEFAULTS, SOUNDS, Store, Timer, clean_settings, parse_presets


class CoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "d.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_persistence_and_next_step(self):
        s = Store(self.path)
        t = s.add_task(" Relatório ")
        s.add_step(t, "um")["done"] = True
        s.add_step(t, "dois")
        s.save()
        again = Store(self.path)
        self.assertEqual(again.tasks[0]["title"], "Relatório")
        self.assertEqual(again.next_step(again.tasks[0])["title"], "dois")
        self.assertIsNone(s.add_task("  "))

    def test_later_becomes_task(self):
        s = Store(self.path)
        s.add_later("pagar conta")
        s.later_to_task(0)
        again = Store(self.path)
        self.assertEqual((again.later, again.tasks[0]["title"]), ([], "pagar conta"))

    def test_corrupt_file_is_kept(self):
        self.path.write_text("{oops")
        self.assertEqual(Store(self.path).tasks, [])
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
        bad = {"palette": "x", "break": 0, "minutes": "9", "presets": [0], "sound": 1}
        self.assertEqual(clean_settings(bad), DEFAULTS)
        self.assertEqual(parse_presets("25, 5 10"), [5, 10, 25])
        for text in ("", "a", "0", "181", "1 2 3 4 5 6 7 8 9", "-5"):
            self.assertIsNone(parse_presets(text))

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
            {"focus": 1800, "paused": 30, "full": 1, "partial": 1, "rest": 290}])


if __name__ == "__main__":
    unittest.main()
