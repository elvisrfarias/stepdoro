import unittest
from datetime import date

from stepdoro.days import describe, first_day, level


class DaysTest(unittest.TestCase):
    def test_levels(self):
        self.assertEqual([level(*v) for v in (
            (0, 0), (5, 0), (899, 0), (900, 0), (2700, 0), (5400, 0),  # folga
            (0, 180), (60, 180), (3600, 180), (7200, 180), (10799, 180), (10800, 180))],
            [0, 1, 1, 2, 3, 4, 0, 1, 2, 3, 3, 4])

    def test_first_day_is_sunday(self):
        self.assertEqual(first_day(date(2026, 12, 24), 1), date(2026, 12, 20))
        self.assertEqual(first_day(date(2026, 12, 20), 1), date(2026, 12, 20))
        self.assertEqual(first_day(date(2026, 12, 19), 2), date(2026, 12, 6))

    def test_describe(self):
        day = date(2026, 12, 24)
        self.assertEqual(describe(day, 0, 0, {}), "Quinta, 24 de dez\nSem registro")
        stats = {"focus": 3900, "full": 2, "partial": 1, "rest": 600, "paused": 30}
        self.assertEqual(describe(day, 3900, 60, stats).split("\n")[1:], [
            "Foco líquido: 1 h 05 min", "Meta: 1 h (batida)",
            "Pomodoros completos: 2 (+ 1 interrompido)",
            "Descanso: 10 min", "Foco pausado: menos de 1 min"])
        self.assertEqual(describe(day, 3000, 180, {}).split("\n")[1:], [
            "Foco líquido: 50 min", "Meta: 3 h",
            "Pomodoros e descanso não eram registrados"])
        self.assertIn("40 min de foco sem registro",
                      describe(day, 3000, 0, {"focus": 600, "full": 1}))


if __name__ == "__main__":
    unittest.main()
