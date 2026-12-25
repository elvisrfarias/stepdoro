import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from stepdoro.core import DEFAULTS, SOUNDS, Store, Timer, clean_backup, clean_settings, parse_presets


def on(day):
    """Faz de conta que hoje é este dia."""
    class Fake(date):
        @classmethod
        def today(cls):
            return date.fromisoformat(day)
    return patch("stepdoro.core.date", Fake)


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
        for name in (*SOUNDS, "rain", "brown"):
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

    def test_block_across_midnight(self):
        s = Store(self.path)
        with on("2026-12-24"):
            s.track(1199.7)
        with on("2026-12-25"):
            s.track(1300, 60)
            s.log_block(1800, True, 60)
        self.assertEqual(s.log, {"2026-12-24": 1199, "2026-12-25": 601})
        first, second = s.stats["2026-12-24"], s.stats["2026-12-25"]
        self.assertEqual((first["full"], second["full"]), (1, 0))
        self.assertEqual((first["paused"], second["paused"]), (0, 60))
        self.assertEqual((first["goal"], second["goal"]), (180, 180))

    def test_ended_just_after_midnight(self):
        s = Store(self.path)
        with on("2026-12-24"):
            s.track(1500)
        with on("2026-12-25"):
            s.log_block(1500, True)
        self.assertEqual(s.log, {"2026-12-24": 1500})
        self.assertEqual(list(s.stats), ["2026-12-24"])

    def test_interrupted_block_is_recovered_once(self):
        s = Store(self.path)
        with on("2026-12-24"):
            s.track(600, 20)
            s.save()
        with on("2026-12-26"):  # só abriu de novo dois dias depois
            again = Store(self.path)
            self.assertEqual(again.recover(), 600)
            self.assertEqual(Store(self.path).recover(), 0)
        self.assertEqual(again.log, {"2026-12-24": 600})
        self.assertEqual(again.stats["2026-12-24"]["partial"], 1)

    def test_bad_block_does_not_lose_the_rest(self):
        for bad in ('"x"', '{"ontem": [1, 2]}', '{"2026-12-24": [1]}', "null"):
            self.path.write_text('{"later": ["y"], "log": {}, "block": %s}' % bad)
            s = Store(self.path)
            self.assertEqual((s.later, s.recover()), (["y"], 0))

    def test_backup_round_trip(self):
        s = Store(self.path)
        s.log_block(1500, True)
        s.add_later("ligar")
        s.set("goals", [60] * 7)
        text = s.dump()
        other = Store(self.path.with_name("outro.json"))
        other.add_later("antes")
        copy = other.restore(clean_backup(text))
        self.assertEqual(Store(other.path).dump(), text)
        self.assertEqual(Store(copy).later, ["antes"])

    def test_bad_backups_are_refused(self):
        good = json.loads(Store(self.path).dump())
        clean_backup(json.dumps(good))
        for change in ({"log": []}, {"log": {"ontem": 1}}, {"log": {"2026-12-24": "9"}},
                       {"log": {"2026-12-24": -1}}, {"later": [1]}, {"stats": {"2026-12-24": 3}},
                       {"settings": None}):
            with self.assertRaises(ValueError, msg=change):
                clean_backup(json.dumps({**good, **change}))
        for text in ("", "[]", "{}", "{oops"):
            with self.assertRaises(ValueError):
                clean_backup(text)

    def test_remind_times(self):
        times = ["07:30", "", "19:00", "19:00", "19:00", "", ""]
        self.assertEqual(clean_settings({"remind_times": times})["remind_times"], times)
        for bad in (["19:00"], ["25:00"] * 7, [None] * 7, "19:00"):
            self.assertEqual(clean_settings({"remind_times": bad}), DEFAULTS)

    def test_hours(self):
        s = Store(self.path)
        with on("2026-12-24"), patch("stepdoro.core.time.localtime") as now:
            now.return_value.tm_hour = 9
            s.track(600)
            now.return_value.tm_hour = 10
            s.track(900.4)
            s.log_block(900.4, True)
        self.assertEqual(Store(self.path).hours, {"2026-12-24": {"9": 600, "10": 300}})
        for bad in ({"2026-12-24": {"24": 1}}, {"ontem": {"9": 1}}, []):
            with self.assertRaises(ValueError):
                clean_backup(json.dumps({**json.loads(s.dump()), "hours": bad}))

    def test_extra_minutes_are_not_a_pomodoro(self):
        s = Store(self.path)
        s.log_block(1500, True)
        s.log_block(600, True, count=False)
        day = list(s.stats.values())[0]
        self.assertEqual((day["focus"], day["full"], day["partial"]), (2100, 1, 0))

    def test_light_goal_after_some_days_away(self):
        s = Store(self.path)
        with on("2026-12-24"):
            self.assertFalse(s.away())  # primeiro uso não é volta
            s.log = {"2026-12-22": 600}
            self.assertFalse(s.away())
            s.log = {"2026-12-21": 600}
            self.assertTrue(s.away())
            self.assertEqual(s.light_goal(), 60)
            s.set_light(60)
            self.assertEqual((s.goal_today(), s.light_goal()), (60, None))
            s.set_light(None)
            self.assertEqual((s.goal_today(), s.stats), (180, {}))
            s.set_light(60)
            s.log_block(3600, True)
            self.assertFalse(s.away())
        with on("2026-12-25"):
            self.assertEqual((s.goal(date(2026, 12, 24)), s.goal_today()), (60, 180))


if __name__ == "__main__":
    unittest.main()
