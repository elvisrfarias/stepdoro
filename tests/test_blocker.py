import json
import signal
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from stepdoro.blocker import Blocker, matches, runs, scan
from stepdoro.bridge import Bridge


class BlockerTest(unittest.TestCase):
    def test_matches(self):
        uid = "-0b1f2c3d-1111-2222-3333-444455556666.scope"
        for app, unit, expected in (
                ("steam_steam", "snap.steam.steam" + uid, True),
                ("steam", "snap.steam.steam" + uid, False),
                ("firefox_firefox", "snap.steam.steam" + uid, False),
                ("org.gnome.Evolution-alarm-notify",
                 r"app-gnome-org.gnome.Evolution\x2dalarm\x2dnotify-3149.scope", True),
                ("org.gnome.Evolution", r"app-gnome-org.gnome.Evolution\x2dalarm-3149.scope", False),
                ("com.spotify.Client", "app-flatpak-com.spotify.Client-99.scope", True),
                ("org.gnome.Calculator", "dbus-:1.2-org.gnome.Calculator@0.service", True),
                ("org.gnome.Shell", "org.gnome.Shell@wayland.service", False)):
            self.assertEqual(matches(app, unit), expected, unit)

    def test_app_without_own_unit(self):
        with tempfile.TemporaryDirectory() as folder:
            pid = Path(folder) / "42"
            pid.mkdir()
            (pid / "cgroup").write_text("0::/user.slice/session.slice/dbus.service\n")
            (pid / "cmdline").write_bytes(b"/opt/x/relogio\0--gapplication-service\0")
            programs = {"org.x.Relogio": "/opt/x/relogio"}
            for window, expected in ((True, {"org.x.Relogio": [42]}), (False, {})):
                self.assertEqual(scan(list(programs), Path(folder), programs,
                                      lambda _a, w=window: w), expected)

    def test_runs(self):
        for argv, expected in ((["/opt/x/app"], True), (["/usr/bin/python3", "/opt/x/app"], True),
                               (["/opt/x/app.bin", "a"], True), (["/bin/cat", "/opt/x/app"], False),
                               (["python3"], False), ([], False)):
            self.assertEqual(runs(argv, "/opt/x/app"), expected, argv)

    def test_warns_waits_then_asks_to_close(self):
        now, warned, killed, running = [0], [], [], {"jogo": [7]}
        b = Blocker(["jogo"], lambda *a: warned.append(a), lambda ids: running,
                    lambda *a: killed.append(a), lambda: now[0])
        b.poll()
        now[0] = 4
        b.poll()
        self.assertEqual((warned, killed), ([("jogo", True)], []))
        self.assertTrue(b.more_time("jogo"))
        self.assertFalse(b.more_time("jogo"))
        now[0] = 63
        b.poll()
        self.assertEqual(killed, [])
        now[0] = 64
        b.poll()
        self.assertEqual(killed, [(7, signal.SIGTERM)])
        running.clear()
        b.poll()
        running["jogo"] = [8]
        b.poll()
        self.assertEqual(warned[-1], ("jogo", False))
        self.assertEqual(len(killed), 1)

    def test_bridge(self):
        bridge = Bridge(lambda: {"focus": True, "seconds": 5}, port=0)
        self.addCleanup(bridge.stop)
        url = f"http://127.0.0.1:{bridge.server.server_port}/status"
        with urllib.request.urlopen(url) as r:
            self.assertEqual(json.load(r), {"focus": True, "seconds": 5})
            self.assertIsNone(r.headers["Access-Control-Allow-Origin"])
        with self.assertRaises(urllib.error.HTTPError):
            urllib.request.urlopen(urllib.request.Request(url, headers={"Host": "mau.example"}))


if __name__ == "__main__":
    unittest.main()
