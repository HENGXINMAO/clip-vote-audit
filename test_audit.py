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

    def test_order_distinguishes_identical_candidate_scores(self):
        left = dict(self.rows[1], mos_left="4", mos_right="3", pick="L")
        right = dict(left, left="v1", right="v2", mos_left="3", mos_right="4", pick="R")
        fixed = [dict(left, rater=str(i)) for i in range(4)]
        balanced = [dict(row, rater=str(i)) for i, row in enumerate([left, right] * 2)]
        self.assertEqual(analyze(fixed, "v2"), analyze(balanced, "v2"))
        fixed_report = analyze(fixed, "v2", check_order=True)
        balanced_report = analyze(balanced, "v2", check_order=True)
        self.assertEqual(fixed_report["one_sided_clips"], ["platform"])
        self.assertEqual(balanced_report["one_sided_clips"], [])
        self.assertEqual(fixed_report["summary"], balanced_report["summary"])
        self.assertEqual(fixed_report["clips"][0]["candidate_side"]["R"]["G"], 0)
        self.assertEqual(balanced_report["clips"][0]["candidate_side"]["R"]["G"], 2)
        self.assertNotIn("candidate_side", analyze(fixed, "v2")["clips"][0])

    def test_order_counts_ties_and_respects_minimum(self):
        report = analyze(iter(self.rows), "v2", check_order=True)
        self.assertEqual(report["one_sided_clips"], [])
        lamp, platform, station = report["clips"]
        self.assertEqual(platform["candidate_side"]["R"], {"G": 1, "S": 1, "B": 0})
        self.assertEqual(lamp["candidate_side"]["L"], {"G": 1, "S": 0, "B": 1})
        self.assertEqual(station["candidate_side"]["L"]["G"], 1)
        self.assertEqual(station["flags"], ["under_reviewed"])
        self.assertNotIn("green", str(report))
        reverse = analyze(self.rows, "v1", minimum=1, check_order=True)
        self.assertEqual(reverse["one_sided_clips"], ["station"])
        self.assertEqual(
            reverse["clips"][1]["candidate_side"]["L"], {"G": 0, "S": 1, "B": 1}
        )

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
