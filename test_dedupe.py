import dedupe
import unittest
from dedupe import Key, same, run

T = 0.90
def m(a, b): return same(Key(a), Key(b), T)

class Tests(unittest.TestCase):
    def test_bare_name_is_not_merged_with_company_but_goes_to_review(self):
        # policy: a corporate arm or subsidiary can share the name of its parent, so a person decides
        self.assertFalse(m("Benchmark", "Benchmark Capital"))
        rows = [{"id": "1", "name": "Benchmark"}, {"id": "2", "name": "Benchmark Capital"}]
        self.assertEqual(["same name, one without a company word"], [x[5] for x in dedupe.near_misses(rows, thr=0.90)])
    def test_speed_prefilters_never_hide_a_match(self):
        # the cheap bounds used before the edit-distance check must never rule out a real match
        import dedupe, random
        rnd = random.Random(3)
        for _ in range(3000):
            x = "".join(rnd.choice("abcd ") for _ in range(rnd.randint(1, 10)))
            y = "".join(rnd.choice("abcd ") for _ in range(rnd.randint(1, 10)))
            r = dedupe._lev_ratio_py(x, y)
            self.assertLessEqual(r, min(len(x), len(y)) / max(len(x), len(y)) + 1e-9)
            self.assertLessEqual(r, dedupe._shared(x, y) / max(len(x), len(y)) + 1e-9)
    def test_other_languages_suffixes_and_generic_words(self):
        self.assertTrue(m("Яндекс Капитал ООО", "Яндекс Капитал"))
        self.assertTrue(m("Тинькофф Инвестиции", "Тинькофф Инвестиции ООО"))
        self.assertFalse(m("Яндекс Капитал", "Сбер Капитал"))
        self.assertTrue(m("ソフトバンク ベンチャーズ", "ソフトバンク ベンチャーズ"))
        self.assertFalse(m("ソフトバンク ベンチャーズ", "ソフトバンク ファンド"))
    def test_non_latin_names_are_not_empty(self):
        # regression: the old tokenizer dropped every non-ASCII letter, so these never matched
        self.assertTrue(Key("Яндекс Капитал").core)
        self.assertTrue(m("Яндекс Капитал", "Яндекс Капитал LLC"))
        self.assertFalse(m("Яндекс Капитал", "Сбер Капитал"))
        self.assertTrue(m("टाटा कैपिटल", "टाटा कैपिटल"))
        self.assertTrue(m("Café Ventures", "Cafe Ventures"))
    def test_merges(self):
        self.assertTrue(m("Warburg Pincus LLC", "Warburg Pincus (华平投资)"))
        self.assertTrue(m("The University of Melbourne", "University of Melbourne"))
        self.assertTrue(m("Startstrike Ventures", "Starstrike Ventures"))
        self.assertTrue(m("John S. Hendricks", "John Hendricks"))
    def test_keeps_separate(self):
        self.assertFalse(m("Matrix Partners China", "Matrix Partners India"))
        self.assertFalse(m("Legend Holdings", "Legend Capital"))
        self.assertFalse(m("Global Founders Capital", "Founders Fund"))
        self.assertFalse(m("Tian Tang Gui Gu", "Tian Gu"))
        self.assertFalse(m("Sunil Kumar", "Sunil Sharma"))
    def test_cjk_alias(self):
        self.assertTrue(m("Foo Capital (红杉资本)", "Sequoia Partners (红杉资本)"))
    def test_acronym(self):
        self.assertFalse(m("TA Ventures", "TA Associates"))
        from dedupe import acro
        self.assertTrue(acro(Key("KKR"), Key("Kohlberg Kravis Roberts")))
        self.assertFalse(m("KKR", "Kohlberg Kravis Roberts"))   # not auto-merged by default
    def test_rules(self):
        rows = [{"id": "1", "name": "YC", "type": "x"}, {"id": "2", "name": "Y Combinator", "type": "x"}]
        self.assertEqual(run(rows, T, (set(), [("yc", "y combinator")]))[1]["cluster_size"], 2)
        rows = [{"id": "1", "name": "Zendesk", "type": "x"}, {"id": "2", "name": "Zendesk ", "type": "x"}]
        self.assertEqual(run(rows, T, ({frozenset(("zendesk", "zendesk"))}, []))[0]["cluster_size"], 1)
    def test_confidence(self):
        rows = [{"id": "1", "name": "Startstrike Ventures", "type": "x"}, {"id": "2", "name": "Starstrike Ventures", "type": "x"}]
        r = run(rows, T)
        self.assertTrue(0.9 <= r[0]["confidence"] < 1 and r[1]["reason"])
    def test_cluster_output(self):
        rows = [{"id": "1", "name": "Zendesk", "type": "crunchbase"}, {"id": "2", "name": " Zendesk", "type": "manualEntry"}]
        res = run(rows, T)
        self.assertEqual(res[1]["root"], "Zendesk")
        self.assertEqual(res[0]["cluster_size"], 2)

if __name__ == "__main__":
    unittest.main()
