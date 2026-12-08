"""Check that the browser matcher (oddup.html) gives the same answers as dedupe.py.

Needs Node.js; skipped if it is not installed.
"""
import json, os, re, shutil, subprocess, tempfile, unittest
import dedupe

HERE = os.path.dirname(os.path.abspath(__file__))
PAIRS = [
    ("Warburg Pincus LLC", "Warburg Pincus (华平投资)"),
    ("Warburg Pincus", "Warburg Pincus LLC"),
    ("The University of Melbourne", "University of Melbourne"),
    ("Startstrike Ventures", "Starstrike Ventures"),
    ("John S. Hendricks", "John Hendricks"),
    ("Matrix Partners China", "Matrix Partners India"),
    ("Legend Holdings", "Legend Capital"),
    ("Global Founders Capital", "Founders Fund"),
    ("Tian Tang Gui Gu", "Tian Gu"),
    ("Sunil Kumar", "Sunil Sharma"),
    ("Foo Capital (红杉资本)", "Sequoia Partners (红杉资本)"),
    ("Unitus Seed Fund", "Unitus Equity"),
    ("Sequoia Vietnam", "Sequoia Thailand"),
    ("Alpha Ventures", "Alpha Ventures Ltd"),
    ("Kohlberg Kravis Roberts", "KKR"),
    ("Shenwan Hongyuan", "Shenwan Hongyuan Capital"),
    ("Tekne Capital Management LLC", "Tekne Capital"),
    ("Яндекс Капитал", "Яндекс Капитал LLC"),
    ("Яндекс Капитал", "Сбер Капитал"),
    ("ソフトバンク・ビジョン・ファンド", "ソフトバンク ビジョン ファンド"),
    ("टाटा कैपिटल", "टाटा कैपिटल"),
    ("टाटा कैपिटल", "बिरला कैपिटल"),
    ("Kakao 벤처스", "Kakao Ventures"),
    ("Café Ventures", "Cafe Ventures"),
    ("Тинькофф Инвестиции ООО", "Тинькофф Инвестиции"),
    ("Тинькофф Инвестиции", "Тинькофф Капитал"),
    ("Kakao 벤처스", "Kakao 파트너스"),
    ("Sprout Capital Group", "Sprout Capital"),
]


def python_answers():
    out = []
    for a, b in PAIRS:
        m = dedupe.match(dedupe.Key(a), dedupe.Key(b), dedupe.THR_DEFAULT)
        out.append(m is not None)
    return out


def js_answers():
    with open(os.path.join(HERE, "oddup.html"), encoding="utf-8") as f: html = f.read()
    script = re.search(r"<script>(.*?)</script>", html, re.S).group(1)
    runner = r"""
const vm = require('vm');
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const pairs = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const stub = { getElementById: () => ({ addEventListener(){}, style:{}, classList:{add(){},remove(){},toggle(){}} }),
               querySelectorAll: () => [], addEventListener(){} };
const ctx = { document: stub, localStorage: { getItem: () => null, setItem(){} }, console, JSON, Math, Set, Map,
              Array, String, Number, RegExp, Object, Error, setTimeout(){}, window: {} };
vm.createContext(ctx);
vm.runInContext(src + '\n;globalThis.__match = (a,b) => match(Key(a), Key(b)) !== null;', ctx);
console.log(JSON.stringify(pairs.map(([a, b]) => ctx.__match(a, b))));
"""
    d = tempfile.mkdtemp()
    try:
        js, pj, rj = (os.path.join(d, n) for n in ("script.js", "pairs.json", "run.js"))
        for path, text in ((js, script), (pj, json.dumps(PAIRS, ensure_ascii=False)), (rj, runner)):
            with open(path, "w", encoding="utf-8") as f: f.write(text)
        res = subprocess.run(["node", rj, js, pj], capture_output=True, text=True, check=True)
        return json.loads(res.stdout)
    finally:
        shutil.rmtree(d, ignore_errors=True)


@unittest.skipUnless(shutil.which("node"), "Node.js not installed")
class ParityTests(unittest.TestCase):
    def test_browser_matches_python(self):
        py, js = python_answers(), js_answers()
        diffs = [(PAIRS[i], "python=" + str(py[i]), "js=" + str(js[i])) for i in range(len(PAIRS)) if py[i] != js[i]]
        self.assertEqual([], diffs)


if __name__ == "__main__":
    unittest.main()
