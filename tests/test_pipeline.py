from pathlib import Path
import tempfile
import unittest

from pipeline import analyze, at, build, generate


class PipelineTest(unittest.TestCase):
    def test_known_fixture(self):
        parcels = [("A", "Cape Town", at(-60), at(-20)), ("B", "Cape Town", at(-45), at(-10)),
                   ("C", "Durban", at(-8), at(1)), ("D", "Durban", at(-7), at(-1)),
                   ("E", "Durban", at(-10), at(-4)), ("F", "Durban", at(2), at(3))]
        scans = [("A", "Cape Town", "delivered", at(-25), 1),
                 ("A", "Cape Town", "arrived", at(-50), 2),
                 ("A", "Cape Town", "arrived", at(-50), 3),
                 ("A", "Cape Town", "departed", at(-30), 4),
                 ("B", "Cape Town", "dispatched", at(-45), 5),
                 ("B", "Cape Town", "arrived", at(-40), 6),
                 ("B", "Cape Town", "delivered", at(1), 7),
                 ("C", "Durban", "departed", at(-2), 8),
                 ("D", "Durban", "delivered", at(0), 9),
                 ("E", "Durban", "delivered", at(-4), 10)]
        report = analyze(parcels, scans)
        a,b,c,d,e = report["parcels"]
        self.assertEqual(a["status"], "Delivered on time")
        self.assertEqual(a["dwell_hours"], 20)
        self.assertEqual(a["last_event"], "delivered")
        self.assertEqual(b["status"], "Overdue")
        self.assertIsNone(b["dwell_hours"])
        self.assertEqual(b["observed_open_dwell_hours"], 40)
        self.assertEqual(c["status"], "Open within SLA")
        self.assertEqual(c["scan_gap"], 1)
        self.assertEqual(d["status"], "Delivered late")
        self.assertEqual(e["status"], "Delivered on time")
        self.assertEqual(report["quality"], dict(raw_scan_rows=10, duplicate_rows_removed=1,
            excluded_rows=1, late_order_rows=2, parcels_with_scan_gaps=3))
        self.assertEqual(report["hubs"][0]["complete_dwell_pairs"], 1)
        self.assertEqual(report["hubs"][0]["average_closed_dwell_hours"], 20)

    def test_inconsistent_timestamp_is_flagged(self):
        parcels = [("X", "Durban", at(-10), at(-4))]
        scans = [("X", "Durban", "departed", at(-9), 1), ("X", "Durban", "arrived", at(-7), 2)]
        x = analyze(parcels, scans)["parcels"][0]
        self.assertEqual(x["scan_gap"], 1)
        self.assertIsNone(x["dwell_hours"])

    def test_repeatable_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b = Path(tmp)/"a",Path(tmp)/"b"
            build(a, seed=17, count=21)
            build(b, seed=17, count=21)
            self.assertEqual(sorted(p.name for p in a.iterdir()),
                             ["index.html","parcel_metrics.csv","raw_scans.csv","snapshot.json"])
            for p in a.iterdir():
                self.assertEqual(p.read_bytes(), (b/p.name).read_bytes())

    def test_dataset_contains_deliberate_edge_cases(self):
        report = analyze(*generate())
        for key in ("duplicate_rows_removed", "late_order_rows", "parcels_with_scan_gaps"):
            self.assertGreater(report["quality"][key], 0)
        self.assertEqual(len(report["parcels"]), 160)
        self.assertGreater(sum(h["overdue"] for h in report["hubs"]), 0)

    def test_snapshot_requires_utc(self):
        with self.assertRaises(ValueError):
            analyze([], [], "2026-12-08T12:00:00+02:00")


if __name__ == "__main__":
    unittest.main()
