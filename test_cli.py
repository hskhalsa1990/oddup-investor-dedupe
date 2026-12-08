import csv, os, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))

class CliTests(unittest.TestCase):
    def test_outputs_go_where_asked(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "in.csv")
            with open(src, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f); w.writerow(["id", "name", "type"])
                w.writerow(["1", "Zendesk", "crunchbase"]); w.writerow(["2", "Zendesk ", "manual"])
                w.writerow(["3", "Unitus Seed Fund", "x"]); w.writerow(["4", "Unitus Equity", "x"])
            out, rep, rev, html = (os.path.join(d, n) for n in ("c.csv", "r.md", "rv.csv", "h.html"))
            subprocess.run([sys.executable, os.path.join(HERE, "dedupe.py"), src, "-o", out, "--report", rep,
                            "--review", rev, "--html", html, "--rules", ""], check=True, cwd=d,
                           stdout=subprocess.DEVNULL)
            for p in (out, rep, rev, html):
                self.assertTrue(os.path.exists(p), p)
            self.assertFalse(os.path.exists(os.path.join(d, "report.html")))
            with open(out, encoding="utf-8") as f: rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 4)
            self.assertEqual(sum(r["cluster_size"] == "2" for r in rows), 2)

class CliInputTests(unittest.TestCase):
    def test_missing_id_column_gives_clear_error(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "bad.csv")
            with open(src, "w", encoding="utf-8") as f: f.write("name\nWarburg Pincus\n")
            r = subprocess.run([sys.executable, os.path.join(HERE, "dedupe.py"), src, "-o", os.path.join(d, "o.csv")],
                               capture_output=True, text=True, cwd=d)
            self.assertNotEqual(0, r.returncode)
            self.assertIn("'id' and 'name'", r.stderr)
            self.assertNotIn("Traceback", r.stderr)

if __name__ == "__main__":
    unittest.main()


class JsonSummaryTests(unittest.TestCase):
    def test_summary_counts_and_largest_group(self):
        import dedupe, json, tempfile
        rows = [{"id": "1", "name": "Warburg Pincus LLC", "type": ""},
                {"id": "2", "name": "Warburg Pincus", "type": ""},
                {"id": "3", "name": "Zendesk", "type": ""}]
        res = dedupe.run(rows, dedupe.THR_DEFAULT, (set(), []))
        s = dedupe.summary_dict(rows, res, [], top=5)
        self.assertEqual(3, s["input_rows"])
        self.assertEqual(2, s["unique_investors"])
        self.assertEqual(1, s["merged_names"])
        self.assertEqual(2, s["largest_group"])
        self.assertEqual(1, len(s["largest_groups"]))
        self.assertEqual(2, len(s["largest_groups"][0]["members"]))

    def test_cli_writes_valid_json(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "in.csv")
            with open(src, "w", encoding="utf-8", newline="") as f:
                f.write("id,name\n1,Warburg Pincus LLC\n2,Warburg Pincus\n3,Zendesk\n")
            out = os.path.join(d, "s.json")
            subprocess.run([sys.executable, os.path.join(HERE, "dedupe.py"), src, "-o", os.path.join(d, "o.csv"),
                            "--report", os.path.join(d, "r.md"), "--review", os.path.join(d, "rv.csv"),
                            "--html", os.path.join(d, "h.html"), "--json-summary", out],
                           check=True, cwd=d, stdout=subprocess.DEVNULL)
            with open(out, encoding="utf-8") as f: data = json.load(f)
            self.assertEqual(2, data["unique_investors"])


class ExtraColumnsTests(unittest.TestCase):
    def _run(self, extra_args):
        import csv as _csv
        d = tempfile.mkdtemp()
        src = os.path.join(d, "in.csv")
        with open(src, "w", encoding="utf-8", newline="") as f:
            f.write("id,name,country,source\n1,Warburg Pincus LLC,US,crunchbase\n2,Warburg Pincus,US,manual\n3,Zendesk,UK,x\n")
        out = os.path.join(d, "o.csv")
        subprocess.run([sys.executable, os.path.join(HERE, "dedupe.py"), src, "-o", out,
                        "--report", os.path.join(d, "r.md"), "--review", os.path.join(d, "rv.csv"),
                        "--html", os.path.join(d, "h.html")] + extra_args, check=True, cwd=d, stdout=subprocess.DEVNULL)
        with open(out, encoding="utf-8") as f:
            return list(_csv.DictReader(f))

    def test_extra_columns_are_kept_by_default(self):
        rows = self._run([])
        self.assertEqual("UK", next(r for r in rows if r["id"] == "3")["country"])
        self.assertEqual("crunchbase", next(r for r in rows if r["id"] == "1")["source"])

    def test_no_extra_columns_flag_drops_them(self):
        rows = self._run(["--no-extra-columns"])
        self.assertNotIn("country", rows[0])


class PlaceholderAndExplainTests(unittest.TestCase):
    def test_placeholders_are_not_merged_with_each_other(self):
        import dedupe
        self.assertTrue(dedupe.is_placeholder("N/A"))
        self.assertTrue(dedupe.is_placeholder("  Unknown. "))
        self.assertFalse(dedupe.is_placeholder("Warburg Pincus"))

    def test_cli_keeps_placeholder_rows_separate(self):
        import csv as _csv
        d = tempfile.mkdtemp()
        src = os.path.join(d, "in.csv")
        with open(src, "w", encoding="utf-8", newline="") as f:
            f.write("id,name\n1,N/A\n2,N/A\n3,Warburg Pincus LLC\n4,Warburg Pincus\n")
        out = os.path.join(d, "o.csv")
        subprocess.run([sys.executable, os.path.join(HERE, "dedupe.py"), src, "-o", out,
                        "--report", os.path.join(d, "r.md"), "--review", os.path.join(d, "rv.csv"),
                        "--html", os.path.join(d, "h.html")], check=True, cwd=d, stdout=subprocess.DEVNULL)
        with open(out, encoding="utf-8") as f: rows = {r["id"]: r for r in _csv.DictReader(f)}
        self.assertEqual("1", rows["1"]["cluster_size"])
        self.assertEqual("1", rows["2"]["cluster_size"])
        self.assertNotEqual(rows["1"]["cluster_id"], rows["2"]["cluster_id"])
        self.assertEqual(rows["3"]["cluster_id"], rows["4"]["cluster_id"])

    def test_explain_reports_the_decision(self):
        import explain_match
        text, m = explain_match.explain("Warburg Pincus LLC", "Warburg Pincus")
        self.assertIsNotNone(m)
        self.assertIn("same investor", text)
        text2, m2 = explain_match.explain("Unitus Seed Fund", "Unitus Equity")
        self.assertIsNone(m2)
        self.assertIn("NOT the same", text2)


class CompareAndExportTests(unittest.TestCase):
    def test_compare_finds_new_merge_and_split(self):
        import compare_runs as cr
        before = [{"id": "1", "name": "A", "cluster_id": "1"}, {"id": "2", "name": "B", "cluster_id": "2"},
                  {"id": "3", "name": "C", "cluster_id": "3"}]
        after = [{"id": "1", "name": "A", "cluster_id": "1"}, {"id": "2", "name": "B", "cluster_id": "1"},
                 {"id": "3", "name": "C", "cluster_id": "3"}]
        merged, split = cr.compare(before, after)
        # both names of the new pair report the change
        self.assertEqual({"A", "B"}, {m[0] for m in merged})
        self.assertEqual([], split)
        merged2, split2 = cr.compare(after, before)
        self.assertEqual({"A", "B"}, {s[0] for s in split2})

    def test_store_export_writes_rows(self):
        import store, csv as _csv
        d = tempfile.mkdtemp()
        db = os.path.join(d, "t.db"); src = os.path.join(d, "in.csv"); out = os.path.join(d, "x.csv")
        with open(src, "w", encoding="utf-8", newline="") as f:
            f.write("id,name,type\n1,Warburg Pincus LLC,x\n2,Warburg Pincus,x\n")
        subprocess.run([sys.executable, os.path.join(HERE, "store.py"), "--db", db, "import", src],
                       check=True, cwd=d, stdout=subprocess.DEVNULL)
        subprocess.run([sys.executable, os.path.join(HERE, "store.py"), "--db", db, "export", out],
                       check=True, cwd=d, stdout=subprocess.DEVNULL)
        with open(out, encoding="utf-8-sig") as f: rows = list(_csv.DictReader(f))
        self.assertEqual(2, len(rows))
        self.assertEqual(1, len({r["cluster_id"] for r in rows}))
