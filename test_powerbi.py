"""Checks the Power BI package against the sample result file.

It does not run Power BI or DAX. It recomputes each measure's definition in Python from
oddup_result_sample.csv and checks the numbers against expected_kpis.json.
It also checks that the DAX file defines every measure and that the M script reads the
columns the app writes.
"""
import csv, json, os, re, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PB = HERE
SAMPLE = os.path.join(PB, "oddup_result_sample.csv")
EXPECTED = os.path.join(PB, "expected_kpis.json")


def load_investors():
    with open(SAMPLE, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["cluster_size"] = int(r["cluster_size"])
        r["confidence"] = float(r["confidence"]) if r["confidence"] != "" else None
    return rows


def kpis(rows):
    """Same definitions as oddup_measures.dax."""
    total = len(rows)
    distinct = len({r["cluster_id"] for r in rows})
    merged = total - distinct
    multi = [r for r in rows if r["cluster_size"] > 1]
    conf = [r["confidence"] for r in multi if r["confidence"] is not None]
    return {
        "Total Names": total,
        "Distinct Investors": distinct,
        "Names Merged": merged,
        "Duplicate Rate": round(merged / total, 4) if total else None,
        "Groups With Duplicates": len({r["cluster_id"] for r in multi}),
        "Largest Group Size": max(r["cluster_size"] for r in rows),
        "Avg Merge Confidence": round(sum(conf) / len(conf), 4) if conf else None,
        "Confident Merge Share": round(sum(1 for r in multi if r["confidence"] is not None and r["confidence"] >= 0.9) / len(multi), 4) if multi else None,
    }


class PowerBiTests(unittest.TestCase):
    def test_kpis_match_expected(self):
        if not os.path.exists(EXPECTED):
            self.skipTest("expected_kpis.json not generated yet")
        with open(EXPECTED, encoding="utf-8") as f:
            expected = json.load(f)
        self.assertEqual(expected, kpis(load_investors()))

    def test_sample_numbers_are_the_known_ones(self):
        k = kpis(load_investors())
        self.assertEqual(5116, k["Total Names"])
        self.assertEqual(5012, k["Distinct Investors"])   # matches the app's grouping on this sample
        self.assertEqual(104, k["Names Merged"])

    def test_dax_defines_every_measure_and_parentheses_balance(self):
        with open(os.path.join(PB, "oddup_measures.dax"), encoding="utf-8") as f:
            dax = f.read()
        for name in kpis(load_investors()):
            self.assertIn(name, dax)
        for name in ("Decisions Merge", "Decisions Keep", "Decisions Total"):
            self.assertIn(name, dax)
        code = re.sub(r"//[^\n]*", "", dax)
        self.assertEqual(code.count("("), code.count(")"))

    def test_m_script_uses_the_columns_the_app_writes(self):
        with open(SAMPLE, encoding="utf-8-sig", newline="") as f:
            header = next(csv.reader(f))
        with open(os.path.join(PB, "oddup_investors.pq"), encoding="utf-8") as f:
            m = f.read()
        for col in header:
            self.assertIn(f'"{col}"', m, col)
        with open(os.path.join(PB, "oddup_decisions.pq"), encoding="utf-8") as f:
            d = f.read()
        for col in ("id_a", "id_b", "decision"):
            self.assertIn(f'"{col}"', d)


if __name__ == "__main__":
    unittest.main()
