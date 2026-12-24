import tempfile
import unittest
from datetime import date
from pathlib import Path

from stepdoro.core import Store
from stepdoro.days import describe, first_day, level


class DaysTest(unittest.TestCase):
    def test_levels(self):
        self.assertEqual([level(*v) for v in (
            (0, 0), (5, 0), (0, 1), (899, 0), (900, 0), (2700, 0), (5400, 0))],
            [0, 1, 1, 1, 2, 3, 4])

    def test_first_day_is_sunday(self):
        self.assertEqual(first_day(date(2026, 12, 24), 1), date(2026, 12, 20))
        self.assertEqual(first_day(date(2026, 12, 20), 1), date(2026, 12, 20))
        self.assertEqual(first_day(date(2026, 12, 19), 2), date(2026, 12, 6))

    def test_describe(self):
        day = date(2026, 12, 24)
        self.assertEqual(describe(day, 0, 0, {}), "Quinta, 24 de dez\nSem registro")
        stats = {"focus": 3900, "full": 2, "partial": 1, "rest": 600, "paused": 30}
        self.assertEqual(describe(day, 3900, 5, stats).split("\n")[1:], [
            "Foco líquido: 1 h 05 min", "Pomodoros completos: 2 (+ 1 interrompido)",
            "Descanso: 10 min", "Foco pausado: menos de 1 min", "Itens feitos: 5"])
        self.assertEqual(describe(day, 3000, 1, {}).split("\n")[1:], [
            "Foco líquido: 50 min", "Itens feitos: 1",
            "Pomodoros e descanso não eram registrados"])
        self.assertIn("40 min de foco sem registro",
                      describe(day, 3000, 0, {"focus": 600, "full": 1}))

    def test_mark_counts_and_persists(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "d.json"
            path.write_text('{"tasks": [], "later": [], "log": {"2026-12-01": 60}}')
            store = Store(path)
            task = store.add_task("x")
            store.mark(task, True)
            store.mark(task, True)
            again = Store(path)
            self.assertEqual((list(again.done.values()), again.log), ([1], {"2026-12-01": 60}))
            store.mark(task, False)
            self.assertEqual(list(Store(path).done.values()), [0])


if __name__ == "__main__":
    unittest.main()
