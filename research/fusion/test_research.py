"""Offline checks for event timing, missingness, and validation isolation."""

import unittest

from features import events, text_features
from train import FREEZE, FULL, pd, splits


def item(time, title="公司发布经营公告", score=1.0):
    return dict(time=time, title=title, score=score, event="经营业绩", strength=1.0, half=24)


class ResearchTests(unittest.TestCase):
    def test_cutoff_and_weekend(self):
        rows = [
            item("2026-12-11 15:00:00"),
            item("2026-12-18 15:00:00", "周五收盘"),
            item("2026-12-18 15:00:01", "周五盘后"),
            item("2026-12-20 15:00:00", "周日公告"),
        ]
        self.assertEqual([r["title"] for r in events(rows, "2026-12-18")], ["周五收盘"])
        monday = events(rows, "2026-12-21")
        self.assertEqual(monday[0]["weight"], 0.5)
        self.assertEqual(len(monday), 3)

    def test_syndication_and_missingness(self):
        rows = [item("2026-12-15 17:00:00"), item("2026-12-15 18:00:00", "快讯：公司发布经营公告")]
        reports = events(rows, "2026-12-16")
        self.assertEqual([r["time"] for r in reports], ["2026-12-15 17:00:00"])
        mixed = text_features([reports[0], dict(reports[0], score=-1)])
        self.assertEqual((mixed["sent"], mixed["conflict"], mixed["missing"]), (0, 1, 0))
        self.assertEqual(text_features([])["missing"], 1)

    def test_walk_forward(self):
        df = pd.read_csv(FREEZE / "panel.csv.gz", dtype={"code": str})
        seen = set()
        self.assertTrue(set(FULL).isdisjoint({"day", "target", "ret", "label", "code"}))
        for train, test in splits(df):
            self.assertLess(train.target.max(), test.day.min())
            self.assertTrue(seen.isdisjoint(test.day))
            self.assertTrue(test.groupby("day").code.nunique().eq(27).all())
            seen.update(test.day)
        self.assertEqual(len(seen), 45)


if __name__ == "__main__":
    unittest.main()
