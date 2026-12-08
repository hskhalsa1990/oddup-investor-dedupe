"""Checks the extended Power BI measures and queries against the sample.

Like test_powerbi.py, this recomputes each definition in Python. It does not run DAX or M.
"""
import csv, json, os, re, unittest
from test_powerbi import load_investors, kpis, PB

EXPECTED = os.path.join(PB, "expected_kpis_extended.json")


def extended(rows):
    k = kpis(rows)
    multi = [r for r in rows if r["cluster_size"] > 1]
    groups = k["Groups With Duplicates"]
    conf = lambda r: r["confidence"]
    rate = k["Duplicate Rate"]
    cshare = k["Confident Merge Share"]
    if rate is None:
        health = "No data"
    elif rate > 0.05 and cshare >= 0.9:
        health = "Review: many duplicates, mostly sure"
    elif rate > 0.05:
        health = "Review: many duplicates, unsure"
    elif cshare < 0.9:
        health = "Check: few duplicates, unsure"
    else:
        health = "Good"
    by_type = {}
    for r in rows:
        by_type[r["type"]] = by_type.get(r["type"], 0) + 1
    order = sorted(by_type, key=lambda t: -by_type[t])
    return {
        "Groups Count": groups,
        "Avg Duplicate Group Size": round(len(multi) / groups, 4) if groups else None,
        "Singleton Investors": k["Distinct Investors"] - groups,
        "High Confidence Merges": sum(1 for r in multi if conf(r) is not None and conf(r) >= 0.95),
        "Medium Confidence Merges": sum(1 for r in multi if conf(r) is not None and 0.9 <= conf(r) < 0.95),
        "Low Confidence Merges": sum(1 for r in multi if conf(r) is not None and conf(r) < 0.9),
        "Largest Group Share": round(k["Largest Group Size"] / k["Total Names"], 4),
        "Merged Names Share Of Groups": round(k["Names Merged"] / len(multi), 4) if multi else None,
        "Merge Health": health,
        "Duplicate Rate Label": f'{rate * 100:.1f}%',
        "Distinct Reasons": len({r["reason"] for r in rows}),
        "Type Rank Of First Type": order.index(rows[0]["type"]) + 1,
    }


class ExtendedTests(unittest.TestCase):
    def test_extended_values_match_expected(self):
        with open(EXPECTED, encoding="utf-8") as f:
            expected = json.load(f)
        self.assertEqual(expected, extended(load_investors()))

    def test_every_extended_measure_is_defined_in_dax(self):
        with open(os.path.join(PB, "oddup_measures_extended.dax"), encoding="utf-8") as f:
            dax = f.read()
        for name in ["Groups Count", "Avg Duplicate Group Size", "Singleton Investors",
                     "High Confidence Merges", "Medium Confidence Merges", "Low Confidence Merges",
                     "Largest Group Share", "Merged Names Share Of Groups", "Merge Health",
                     "Selected Group Members", "Duplicate Rate Label", "Distinct Reasons",
                     "Type Rank By Names", "Type Rank By Duplicates"]:
            self.assertRegex(dax, rf"(?m)^{re.escape(name)} =", name)
        code = re.sub(r"//[^\n]*", "", dax)
        self.assertEqual(code.count("("), code.count(")"))

    def test_m_queries_use_valid_group_references(self):
        with open(os.path.join(PB, "oddup_queries_extended.pq"), encoding="utf-8") as f:
            m = f.read()
        code = re.sub(r"//[^\n]*", "", m)
        self.assertNotIn("??", code)                 # not an M operator
        self.assertNotRegex(code, r"each List\.\w+\(\[")  # aggregates must use _[column]
        for q in ("GroupSummary", "InvestorsWithBand", "TypeCounts"):
            self.assertIn(q, m)
        self.assertEqual(code.count("("), code.count(")"))


if __name__ == "__main__":
    unittest.main()
