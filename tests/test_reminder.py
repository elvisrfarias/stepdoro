import os
import subprocess
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from stepdoro import reminder
from stepdoro.core import Store

THURSDAY = datetime(2026, 12, 24, 19, 0, 1)


class ReminderTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / "d.json")
        self.store.settings["remind"] = True

    def test_due(self):
        due = lambda *when: reminder.due(self.store, datetime(2026, 12, 24, *when))
        self.assertEqual([due(18, 59), due(19, 0), due(20, 0), due(20, 1)],
                         [False, True, True, False])
        self.store.log["2026-12-24"] = 179 * 60
        self.assertTrue(due(19, 0))
        self.store.log["2026-12-24"] = 180 * 60
        self.assertFalse(due(19, 0))

    def test_not_due(self):
        for key, value in (("remind", False), ("remind_times", [""] * 7), ("goals", [0] * 7)):
            with patch.dict(self.store.settings, {key: value}):
                self.assertFalse(reminder.due(self.store, THURSDAY))
        self.assertTrue(reminder.due(self.store, THURSDAY))

    def test_units(self):
        files = reminder.units(["07:30", "", "", "", "", "", "19:00"], "/tmp/100% meu")
        timer, service = files[f"{reminder.NAME}.timer"], files[f"{reminder.NAME}.service"]
        self.assertIn("OnCalendar=Mon *-*-* 07:30:00\nOnCalendar=Sun *-*-* 19:00:00\n", timer)
        self.assertEqual(timer.count("OnCalendar"), 2)
        self.assertIn("WorkingDirectory=/tmp/100%% meu\n", service)

    def test_apply(self):
        with (patch.dict(os.environ, XDG_CONFIG_HOME=self.tmp.name),
              patch("stepdoro.reminder.systemctl") as ctl):
            timer = reminder.folder() / f"{reminder.NAME}.timer"
            reminder.apply(self.store.settings)
            self.assertTrue(timer.exists())
            ctl.reset_mock()
            reminder.apply(self.store.settings)  # nada mudou: não chama o systemd
            ctl.assert_not_called()
            self.store.settings["remind"] = False
            reminder.apply(self.store.settings)
            self.assertEqual(list(reminder.folder().iterdir()), [])
            self.store.settings["remind"] = True
            ctl.side_effect = subprocess.CalledProcessError(1, "systemctl")
            with self.assertRaises(subprocess.SubprocessError):
                reminder.apply(self.store.settings)
            self.assertFalse(timer.exists())


if __name__ == "__main__":
    unittest.main()
