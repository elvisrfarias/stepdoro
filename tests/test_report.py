import tempfile
import unittest
from datetime import date
from pathlib import Path

from stepdoro import report
from stepdoro.core import Store

D = date


class ReportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(Path(tmp.name) / "d.json")

    def test_buckets(self):
        self.assertEqual(report.buckets(D(2026, 12, 1), D(2026, 12, 14), "week"), [
            (D(2026, 12, 1), D(2026, 12, 5)), (D(2026, 12, 6), D(2026, 12, 12)),
            (D(2026, 12, 13), D(2026, 12, 14))])
        self.assertEqual(report.buckets(D(2026, 12, 30), D(2027, 1, 2), "month"), [
            (D(2026, 12, 30), D(2026, 12, 31)), (D(2027, 1, 1), D(2027, 1, 2))])
        self.assertEqual(len(report.buckets(D(2026, 12, 1), D(2026, 12, 14), "day")), 14)

    def test_units(self):
        self.assertEqual(report.units(D(2026, 12, 1), D(2026, 12, 31)), ["day", "week", "month"])
        self.assertEqual(report.units(D(2026, 1, 1), D(2026, 12, 31)), ["week", "month"])
        self.assertEqual(report.units(D(2020, 1, 1), D(2026, 12, 31)), ["month"])

    def test_total_includes_edges_and_old_focus(self):
        self.store.log = {"2026-11-30": 999, "2026-12-01": 600, "2026-12-05": 1200,
                          "2026-12-06": 999}
        self.store.stats = {"2026-12-05": {"focus": 1200, "full": 1, "rest": 300},
                            "2026-12-06": {"rest": 999}}
        t = report.total(self.store, D(2026, 12, 1), D(2026, 12, 5))
        self.assertEqual([t[k] for k in ("focus", "rest", "full", "unknown", "active", "days")],
                         [1800, 300, 1, 600, 2, 5])

    def test_extremes_ignore_unfinished_weeks(self):
        def parts(*values):
            weeks = report.buckets(D(2026, 11, 29), D(2026, 12, 22), "week")
            return [(a, b, {"focus": v}) for (a, b), v in zip(weeks, values, strict=True)]
        today = D(2026, 12, 22)
        first = D(2026, 11, 1)
        self.assertEqual(report.extremes(parts(50, 90, 20, 1), "week", first, today), (1, 2))
        # começou a usar no meio da primeira semana: ela não conta como a pior
        self.assertEqual(
            report.extremes(parts(5, 90, 20, 1), "week", D(2026, 12, 2), today), (1, 2))
        self.assertEqual(report.extremes(parts(0, 0, 0, 0), "week", first, today), (None, None))

    def test_previous(self):
        for period, expected in (
                ((D(2026, 12, 1), D(2026, 12, 24)), (D(2026, 11, 1), D(2026, 11, 24))),
                ((D(2026, 11, 1), D(2026, 11, 30)), (D(2026, 10, 1), D(2026, 10, 31))),
                ((D(2026, 3, 1), D(2026, 3, 30)), (D(2026, 2, 1), D(2026, 2, 28))),
                ((D(2026, 12, 20), D(2026, 12, 24)), (D(2026, 12, 13), D(2026, 12, 17))),
                ((D(2026, 12, 5), D(2026, 12, 14)), (D(2026, 11, 25), D(2026, 12, 4)))):
            self.assertEqual(report.previous(*period), expected)


if __name__ == "__main__":
    unittest.main()
