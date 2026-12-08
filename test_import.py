import csv, os, sqlite3, tempfile, unittest
import dedupe, store

ROWS = [{"id": str(i), "name": n, "type": t} for i, (n, t) in enumerate([
    ("Warburg Pincus LLC", "crunchbase"), ("Warburg Pincus (华平投资)", "x"), ("Warburg Pincus", "x"),
    ("Startstrike Ventures", "x"), ("Starstrike Ventures", "x"),
    ("Unitus Seed Fund", "x"), ("Unitus Equity", "x"), ("Zendesk", "x"), ("Zendesk ", "x"),
    ("Matrix Partners China", "x"), ("Matrix Partners India", "x")], 1)]

class ImportTests(unittest.TestCase):
    def test_import_matches_dedupe_run(self):
        expected = {r["id"]: r["cluster_id"] for r in dedupe.run(ROWS, dedupe.THR_DEFAULT, (set(), []))}
        c = store.connect(":memory:")
        store.bulk_import(c, ROWS, (set(), []))
        got = dict(c.execute("SELECT id, cluster_id FROM investors").fetchall())
        self.assertEqual(expected, got)
    def test_import_replaces_old_data(self):
        c = store.connect(":memory:")
        store.bulk_import(c, ROWS, (set(), []))
        store.bulk_import(c, ROWS[:2], (set(), []))
        self.assertEqual(c.execute("SELECT COUNT(*) FROM investors").fetchone()[0], 2)
    def test_import_then_add(self):
        c = store.connect(":memory:")
        store.bulk_import(c, ROWS, (set(), []))
        self.assertEqual(store.add_one(c, {"id": "99", "name": "Warburg Pincus Inc"})[0], "joined")
        self.assertEqual(store.add_one(c, {"id": "100", "name": "Brand New Fund"})[0], "new")

if __name__ == "__main__":
    unittest.main()
