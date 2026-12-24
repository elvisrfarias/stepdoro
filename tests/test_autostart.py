import os
import tempfile
import unittest
from unittest.mock import patch

from stepdoro import autostart


class AutostartTest(unittest.TestCase):
    def test_on_and_off(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(
                os.environ, XDG_DATA_HOME=f"{tmp}/data", XDG_CONFIG_HOME=f"{tmp}/config"):
            self.assertFalse(autostart.available())
            menu, auto = autostart.paths()
            menu.parent.mkdir(parents=True)
            menu.write_text("[Desktop Entry]\n")
            self.assertTrue(autostart.available())
            self.assertFalse(autostart.enabled())
            autostart.set_enabled(True)
            self.assertTrue(autostart.enabled())
            self.assertEqual(auto.read_text(), menu.read_text())
            autostart.set_enabled(False)
            autostart.set_enabled(False)  # desligar de novo não dá erro
            self.assertFalse(autostart.enabled())


if __name__ == "__main__":
    unittest.main()
