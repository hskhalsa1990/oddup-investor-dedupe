"""Browser test: opens oddup.html from disk in Chromium and runs the main flows.

Needs Playwright with Chromium installed (`pip install playwright && playwright install chromium`).
Skipped if they are not available.
"""
import io, json, os, pathlib, tempfile, threading, unittest
import store

HERE = pathlib.Path(__file__).resolve().parent
PAGE = (HERE / "oddup.html").as_uri()

try:
    from playwright.sync_api import sync_playwright
    HAVE_PW = True
except ImportError:
    HAVE_PW = False


def launch(p):
    try:
        return p.chromium.launch()
    except Exception as e:  # browser binary not installed
        raise unittest.SkipTest(f"Chromium not available: {str(e)[:120]}")


@unittest.skipUnless(HAVE_PW, "Playwright not installed")
class BrowserTests(unittest.TestCase):
    def test_demo_loads_and_groups_render(self):
        with sync_playwright() as p:
            b = launch(p); pg = b.new_page()
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(PAGE)
            pg.click("#demo")
            pg.wait_for_function("document.getElementById('stats').innerHTML.trim().length > 0", timeout=20000)
            pg.click("button[data-t='gr']")
            pg.wait_for_selector("#list", state="attached")
            self.assertEqual([], errors)
            b.close()

    def test_csv_upload_renders_groups(self):
        d = tempfile.mkdtemp()
        csv_path = os.path.join(d, "investors.csv")
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            f.write("id,name,type\n1,Warburg Pincus,x\n2,Warburg Pincus LLC,x\n3,Zendesk,x\n")
        with sync_playwright() as p:
            b = launch(p); pg = b.new_page()
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(PAGE)
            pg.set_input_files("#file", csv_path)
            pg.wait_for_function("document.getElementById('stats').innerHTML.trim().length > 0", timeout=20000)
            pg.click("button[data-t='gr']")
            pg.wait_for_selector("#list", state="attached")
            self.assertEqual([], errors)
            self.assertIn("Warburg Pincus", pg.inner_text("#list"))
            # the list shows only groups with more than one name; the stats count everything
            stats = pg.inner_text("#stats")
            self.assertIn("3\nਕੁੱਲ ਨਾਂ", stats)
            self.assertIn("2\nਵੱਖਰੇ ਨਿਵੇਸ਼ਕ", stats)
            b.close()

    def test_review_merge_decision_changes_groups(self):
        d = tempfile.mkdtemp()
        csv_path = os.path.join(d, "investors.csv")
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            f.write("id,name,type\n1,Unitus Seed Fund,x\n2,Unitus Equity,x\n3,Zendesk,x\n")
        with sync_playwright() as p:
            b = launch(p); pg = b.new_page()
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(PAGE)
            pg.set_input_files("#file", csv_path)
            pg.wait_for_function("document.getElementById('stats').innerHTML.trim().length > 0", timeout=20000)
            pg.click("button[data-t='rv']")
            pg.wait_for_selector("#m", timeout=10000)
            pg.click("#m")                       # decide: merge the first pair shown
            self.assertEqual([], errors)
            pg.click("button[data-t='gr']")
            stats = lambda: pg.inner_text("#stats")
            for _ in range(50):
                if "2\nਵੱਖਰੇ ਨਿਵੇਸ਼ਕ" in stats(): break
                pg.wait_for_timeout(100)
            self.assertIn("2\nਵੱਖਰੇ ਨਿਵੇਸ਼ਕ", stats())
            self.assertIn("1\nਮਿਲਾਏ ਗਏ", stats())
            b.close()

    def test_keep_separate_then_undo(self):
        d = tempfile.mkdtemp()
        csv_path = os.path.join(d, "investors.csv")
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            f.write("id,name,type\n1,Unitus Seed Fund,x\n2,Unitus Equity,x\n")
        with sync_playwright() as p:
            b = launch(p); pg = b.new_page()
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(PAGE)
            pg.set_input_files("#file", csv_path)
            pg.wait_for_function("document.getElementById('stats').innerHTML.trim().length > 0", timeout=20000)
            pg.click("button[data-t='rv']")
            pg.wait_for_selector("#k", timeout=10000)
            pg.click("#k")                              # keep the two apart
            pg.wait_for_selector("#un2", timeout=5000)  # all pairs checked now
            self.assertIn("1 ਫ਼ੈਸਲੇ ਸੇਵ", pg.inner_text("#rvbox"))
            pg.click("#un2")                            # undo the decision
            pg.wait_for_selector("#k", timeout=5000)    # the pair is back in the queue
            self.assertIn("Unitus Equity", pg.inner_text("#rvbox"))
            self.assertEqual([], errors)
            b.close()

    def test_remove_name_from_group(self):
        d = tempfile.mkdtemp()
        csv_path = os.path.join(d, "investors.csv")
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            f.write("id,name,type\n1,Warburg Pincus LLC,crunchbase\n2,Warburg Pincus (华平投资),x\n3,Warburg Pincus,x\n4,Zendesk,x\n")
        with sync_playwright() as p:
            b = launch(p); pg = b.new_page()
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(PAGE)
            pg.set_input_files("#file", csv_path)
            pg.wait_for_function("document.getElementById('stats').innerHTML.trim().length > 0", timeout=20000)
            pg.click("button[data-t='gr']")
            pg.wait_for_selector("#list button[data-x]", timeout=5000)
            pg.locator("#list button[data-x]").first.click()   # remove the Chinese-alias name
            pg.wait_for_timeout(300)
            self.assertNotIn("华平投资", pg.inner_text("#list"))
            stats = pg.inner_text("#stats")
            self.assertIn("3\nਵੱਖਰੇ ਨਿਵੇਸ਼ਕ", stats)   # it is now its own investor
            self.assertIn("1\nਮਿਲਾਏ ਗਏ", stats)
            self.assertEqual([], errors)
            b.close()

    def test_csv_download_has_header_and_rows(self):
        d = tempfile.mkdtemp()
        csv_path = os.path.join(d, "investors.csv")
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            f.write("id,name,type\n1,Warburg Pincus LLC,x\n2,Warburg Pincus,x\n3,Zendesk,x\n")
        with sync_playwright() as p:
            b = launch(p); pg = b.new_page(accept_downloads=True)
            pg.goto(PAGE)
            pg.set_input_files("#file", csv_path)
            pg.wait_for_function("document.getElementById('stats').innerHTML.trim().length > 0", timeout=20000)
            pg.click("button[data-t='gr']")
            with pg.expect_download() as info:
                pg.click("#cdl")
            dl = info.value
            self.assertEqual("oddup_result.csv", dl.suggested_filename)
            text = pathlib.Path(dl.path()).read_bytes().decode("utf-8-sig")
            lines = [l for l in text.splitlines() if l.strip()]
            self.assertGreaterEqual(len(lines), 4)          # header + 3 rows
            self.assertIn("Warburg Pincus LLC", text)
            b.close()

    def test_decisions_round_trip_through_file(self):
        d = tempfile.mkdtemp()
        csv_path = os.path.join(d, "investors.csv")
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            f.write("id,name,type\n1,Unitus Seed Fund,x\n2,Unitus Equity,x\n3,Zendesk,x\n")
        with sync_playwright() as p:
            b = launch(p)
            # 1. decide and download the decisions file
            pg = b.new_page(accept_downloads=True); pg.goto(PAGE)
            pg.set_input_files("#file", csv_path)
            pg.wait_for_function("document.getElementById('stats').innerHTML.trim().length > 0", timeout=20000)
            pg.click("button[data-t='rv']"); pg.wait_for_selector("#m", timeout=10000)
            pg.click("#m"); pg.wait_for_timeout(300)
            pg.click("button[data-t='ru']")          # decisions live in the rules tab
            with pg.expect_download() as info:
                pg.click("#ddl")
            decisions = pathlib.Path(info.value.path()).read_text(encoding="utf-8")
            self.assertEqual("oddup_decisions.json", info.value.suggested_filename)
            self.assertEqual({"1|2": "merge"}, json.loads(decisions))   # the merge decision is in the file
            pg.close()
            # 2. fresh page, same CSV, load the decisions file: the merge comes back
            pg2 = b.new_page(); errs = []
            pg2.on("pageerror", lambda e: errs.append(str(e)))
            pg2.goto(PAGE)
            pg2.set_input_files("#file", csv_path)
            pg2.wait_for_function("document.getElementById('stats').innerHTML.trim().length > 0", timeout=20000)
            dfile = os.path.join(d, "decisions.json")
            with open(dfile, "w", encoding="utf-8") as f: f.write(decisions)
            pg2.set_input_files("#dfile", dfile)
            pg2.wait_for_timeout(800)
            pg2.click("button[data-t='gr']")
            self.assertIn("1\nਮਿਲਾਏ ਗਏ", pg2.inner_text("#stats"))
            self.assertEqual([], errs)
            b.close()

    def test_merged_summary_download(self):
        d = tempfile.mkdtemp()
        csv_path = os.path.join(d, "investors.csv")
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            f.write('id,name,type\n1,Warburg Pincus LLC,x\n2,"Warburg Pincus, Inc",x\n3,Warburg Pincus,x\n4,Zendesk,x\n')
        with sync_playwright() as p:
            b = launch(p); pg = b.new_page(accept_downloads=True)
            pg.goto(PAGE)
            pg.set_input_files("#file", csv_path)
            pg.wait_for_function("document.getElementById('stats').innerHTML.trim().length > 0", timeout=20000)
            pg.click("button[data-t='gr']")
            with pg.expect_download() as info:
                pg.click("#sumdl")
            self.assertEqual("oddup_merged_summary.csv", info.value.suggested_filename)
            text = pathlib.Path(info.value.path()).read_bytes().decode("utf-8-sig")
            lines = [l for l in text.split("\r\n") if l]
            self.assertEqual("group_id,canonical_name,members_count,members,confidence", lines[0])
            self.assertEqual(2, len(lines))                      # one merged group only
            import csv, io
            row = next(csv.reader(io.StringIO(lines[1])))       # parse properly, commas and quotes included
            self.assertEqual("3", row[2])                        # three members
            self.assertEqual({"Warburg Pincus LLC", "Warburg Pincus, Inc", "Warburg Pincus"}, set(row[3].split(" | ")))
            b.close()

    def test_decisions_csv_download(self):
        d = tempfile.mkdtemp()
        csv_path = os.path.join(d, "investors.csv")
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            f.write("id,name,type\n1,Unitus Seed Fund,x\n2,Unitus Equity,x\n3,Zendesk,x\n")
        with sync_playwright() as p:
            b = launch(p); pg = b.new_page(accept_downloads=True)
            pg.goto(PAGE)
            pg.set_input_files("#file", csv_path)
            pg.wait_for_function("document.getElementById('stats').innerHTML.trim().length > 0", timeout=20000)
            pg.click("button[data-t='rv']"); pg.wait_for_selector("#m", timeout=10000)
            pg.click("#m"); pg.wait_for_timeout(300)
            pg.click("button[data-t='ru']")
            with pg.expect_download() as info:
                pg.click("#ddcsv")
            self.assertEqual("oddup_decisions.csv", info.value.suggested_filename)
            import csv
            text = pathlib.Path(info.value.path()).read_bytes().decode("utf-8-sig")
            rows = list(csv.DictReader(io.StringIO(text)))
            self.assertEqual([{"id_a": "1", "id_b": "2", "decision": "merge"}], rows)
            b.close()

    def test_decisions_csv_round_trip(self):
        d = tempfile.mkdtemp()
        csv_path = os.path.join(d, "investors.csv")
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            f.write("id,name,type\n1,Unitus Seed Fund,x\n2,Unitus Equity,x\n3,Zendesk,x\n")
        with sync_playwright() as p:
            b = launch(p)
            pg = b.new_page(accept_downloads=True); pg.goto(PAGE)
            pg.set_input_files("#file", csv_path)
            pg.wait_for_function("document.getElementById('stats').innerHTML.trim().length > 0", timeout=20000)
            pg.click("button[data-t='rv']"); pg.wait_for_selector("#m", timeout=10000)
            pg.click("#m"); pg.wait_for_timeout(300)
            pg.click("button[data-t='ru']")
            with pg.expect_download() as info:
                pg.click("#ddcsv")
            decisions_csv = pathlib.Path(info.value.path()).read_bytes()
            pg.close()
            # reload with the same CSV, then load the decisions CSV back
            pg2 = b.new_page(); errs = []
            pg2.on("pageerror", lambda e: errs.append(str(e)))
            pg2.goto(PAGE)
            pg2.set_input_files("#file", csv_path)
            pg2.wait_for_function("document.getElementById('stats').innerHTML.trim().length > 0", timeout=20000)
            dfile = os.path.join(d, "decisions.csv")
            with open(dfile, "wb") as f: f.write(decisions_csv)
            pg2.set_input_files("#dfile", dfile)
            pg2.wait_for_timeout(800)
            pg2.click("button[data-t='gr']")
            self.assertIn("1\nਮਿਲਾਏ ਗਏ", pg2.inner_text("#stats"))
            self.assertEqual([], errs)
            b.close()

    def test_decisions_csv_swapped_columns_still_apply(self):
        d = tempfile.mkdtemp()
        csv_path = os.path.join(d, "investors.csv")
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            f.write("id,name,type\n1,Unitus Seed Fund,x\n2,Unitus Equity,x\n3,Zendesk,x\n")
        # a spreadsheet user swapped the id columns on the merge row
        dfile = os.path.join(d, "decisions.csv")
        with open(dfile, "w", encoding="utf-8", newline="") as f:
            f.write("id_a,id_b,decision\n2,1,merge\n")
        with sync_playwright() as p:
            b = launch(p); pg = b.new_page(); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(PAGE)
            pg.set_input_files("#file", csv_path)
            pg.wait_for_function("document.getElementById('stats').innerHTML.trim().length > 0", timeout=20000)
            pg.set_input_files("#dfile", dfile)
            pg.wait_for_timeout(800)
            pg.click("button[data-t='gr']")
            self.assertIn("1\nਮਿਲਾਏ ਗਏ", pg.inner_text("#stats"))
            self.assertEqual([], errs)
            b.close()

    def test_server_lookup_from_page(self):
        d = tempfile.mkdtemp()
        srv = store.serve(os.path.join(d, "t.db"), 0, frozenset(), None, origin="null")
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_port}"
        try:
            import urllib.request
            body = json.dumps([{"id": "1", "name": "Warburg Pincus"},
                               {"id": "2", "name": "Warburg Pincus LLC"}]).encode()
            urllib.request.urlopen(urllib.request.Request(base + "/add", data=body, method="POST")).read()
            with sync_playwright() as p:
                b = launch(p); pg = b.new_page()
                pg.goto(PAGE)
                pg.click("button[data-t='gr']")
                pg.fill("#surl", base)
                pg.fill("#q", "Warburg Pincus LLC")
                pg.click("#sgo")
                pg.wait_for_function("document.getElementById('sout').textContent.includes('ਦਾ ਗਰੁੱਪ')", timeout=10000)
                self.assertEqual(2, pg.locator("#sout li").count())
                self.assertIn("Warburg Pincus LLC", pg.inner_text("#sout"))
                b.close()
        finally:
            srv.shutdown(); srv.server_close()


if __name__ == "__main__":
    unittest.main()
