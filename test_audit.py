import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from audit import analyze, interval, votes


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.rows = list(votes(Path(__file__).with_name("reviews.csv")))

    def test_swap(self):
        report = analyze(self.rows, "v2")
        self.assertEqual(report["summary"]["clips"], 2)
        self.assertEqual(report["summary"]["mean_delta"], 0)
        lamp, platform, station = report["clips"]
        self.assertEqual(platform["gsb"], {"G": 2, "S": 1, "B": 0})
        self.assertAlmostEqual(lamp["agreement"], 1 / 3)
        self.assertEqual(lamp["flags"], ["split_vote", "lower_mos"])
        self.assertIsNone(station["agreement"])
        self.assertNotIn("green", str(report))

    def test_truncated_vote_cannot_complete_a_clip(self):
        prefix = (
            "clip,rater,left,right,mos_left,mos_right,pick\n"
            "c,r1,v1,v2,3,4,R\n"
            "c,r2,v1,v2,3,4,R\n"
            'c,r3,v1,v2,3,4,"R'
        )
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "reviews.csv"
            for suffix in ("", "\n"):
                with self.subTest(suffix=suffix):
                    path.write_text(prefix + suffix, encoding="utf-8")
                    with self.assertRaises(csv.Error):
                        analyze(votes(path), "v2")

            path.write_text(prefix + '"', encoding="utf-8")
            report = analyze(votes(path), "v2")
            self.assertEqual(report["summary"]["clips"], 1)
            self.assertEqual(report["clips"][0]["gsb"]["G"], 3)

    def test_bad_rows(self):
        for row in [
            self.rows[0],
            dict(self.rows[0], rater="x", mos_left="6"),
            dict(self.rows[0], rater="x", left="v3"),
            dict(self.rows[0], rater="x", pick="?"),
        ]:
            with self.assertRaises(ValueError):
                analyze(self.rows + [row], "v2")

    def test_balanced(self):
        rows = self.rows[:3] + self.rows[3:4]
        summary = analyze(rows, "v2", 1)["summary"]
        self.assertEqual(summary["mean_delta"], -0.5)
        self.assertEqual(summary["preference"]["B"], 0.5)

    def test_sample_size(self):
        self.assertIsNone(analyze(self.rows, "v2", 4)["summary"])
        self.assertIsNone(interval([2]))
        self.assertEqual(interval([2, 2, 2]), [2, 2])
        self.assertEqual(interval([-1, 1]), [-1, 1])
