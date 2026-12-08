import sqlite3, unittest
import store, dedupe

def db(rows):
    c = store.connect(":memory:")
    for r in rows: store.add_one(c, r)
    return c

class T(unittest.TestCase):
    def test_join_and_new(self):
        c = db([{"id": "1", "name": "Warburg Pincus"}])
        self.assertEqual(store.add_one(c, {"id": "2", "name": "Warburg Pincus LLC"})[0], "joined")
        self.assertEqual(store.add_one(c, {"id": "3", "name": "Brand New Fund"})[0], "new")
        self.assertEqual(store.add_one(c, {"id": "3", "name": "x"})[0], "exists")
    def test_old_groups_untouched(self):
        c = db([{"id": "1", "name": "Alpha Beta"}, {"id": "2", "name": "Zeta Omega"}])
        before = c.execute("SELECT id,cluster_id FROM investors ORDER BY id").fetchall()
        store.add_one(c, {"id": "3", "name": "Alpha Beta Inc"})
        after = c.execute("SELECT id,cluster_id FROM investors WHERE id IN ('1','2') ORDER BY id").fetchall()
        self.assertEqual(before, after)
    def test_chinese_alias_across_first_letters(self):
        c = db([{"id": "1", "name": "Sequoia Partners (红杉资本)"}])
        self.assertEqual(store.add_one(c, {"id": "2", "name": "Hongshan Fund (红杉资本)"})[0], "joined")
    def test_website_across_first_letters(self):
        c = db([{"id": "1", "name": "Alpha One", "website": "https://www.alpha.com/x"}])
        self.assertEqual(store.add_one(c, {"id": "2", "name": "Zed Two", "website": "alpha.com"})[0], "joined")
    def test_acronym_off_then_on(self):
        c = db([{"id": "1", "name": "Kohlberg Kravis Roberts"}])
        self.assertFalse(store.lookup(c, "KKR")["found"])
        dedupe.ACRONYM_AUTO = True
        try: self.assertTrue(store.lookup(c, "KKR")["found"])
        finally: dedupe.ACRONYM_AUTO = False
    def test_never_rule(self):
        c = db([{"id": "1", "name": "Legend Capital"}])
        self.assertEqual(store.add_one(db([{"id": "1", "name": "Legend Capital"}]), {"id": "2", "name": "Legend Capital Partners"})[0], "joined")
        never = {frozenset(("legend capital", "legend capital partners"))}
        self.assertEqual(store.add_one(c, {"id": "2", "name": "Legend Capital Partners"}, never)[0], "new")

if __name__ == "__main__":
    unittest.main()
