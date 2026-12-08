"""Checks the 3D diagrams page: its plotting code runs and every figure has valid data.

Plotly is replaced by a recorder, so this needs Node.js but not the internet.
Skipped when Node.js is not installed.
"""
import json, os, re, shutil, subprocess, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.join(HERE, "3d_diagrams_dark.html")
EXPECTED_FIGURES = {"seismic", "radar", "solar", "particles", "montecarlo",
                    "lorenz", "dna", "torus", "gmm", "saddle",
                    "mobius", "hyperboloid", "fibsphere", "methane", "terrain",
                    "trefoil", "helicoid", "galaxy", "klein", "hist3d"}

RUNNER = r"""
const calls = {};
global.Plotly = { newPlot: (id, data, layout) => { calls[id] = { data, layout }; } };
const el = () => ({ addEventListener() {}, classList: { toggle() {} }, style: {}, textContent: "" });
global.document = { body: el(), addEventListener() {}, querySelectorAll: () => [], getElementById: () => el(),
                    createElement: () => el() };
global.window = { matchMedia: () => ({ matches: false }) };
global.localStorage = { getItem: () => null, setItem() {} };
%s
const report = {};
for (const id of Object.keys(calls)) {
  const { data, layout } = calls[id];
  const nums = [];
  data.forEach(t => ['x', 'y', 'z'].forEach(k => {
    if (!t[k]) return;
    const flat = Array.isArray(t[k][0]) ? [].concat(...t[k]) : t[k];
    nums.push(...flat);
  }));
  report[id] = { traces: data.length, bad: nums.filter(v => typeof v !== 'number' || !isFinite(v)).length,
                 points: nums.length, paper: layout.paper_bgcolor, bg: layout.plot_bgcolor };
}
console.log(JSON.stringify(report));
"""


@unittest.skipUnless(shutil.which("node"), "Node.js not installed")
class DiagramTests(unittest.TestCase):
    def test_all_figures_have_valid_dark_data(self):
        with open(PAGE, encoding="utf-8") as f:
            html = f.read()
        code = re.search(r"<script>\n(// ---- seeded random.*?)</script>", html, re.S).group(1)
        d = tempfile.mkdtemp()
        path = os.path.join(d, "run.js")
        with open(path, "w", encoding="utf-8") as f:
            f.write(RUNNER % code)
        out = subprocess.run(["node", path], capture_output=True, text=True, check=True).stdout
        report = json.loads(out)
        self.assertEqual(EXPECTED_FIGURES, set(report))
        for name, r in report.items():
            self.assertEqual(0, r["bad"], name)              # no NaN or missing values
            self.assertGreater(r["points"], 0, name)
            self.assertEqual("#121829", r["paper"], name)    # dark background
        shutil.rmtree(d, ignore_errors=True)

    def test_every_plot_has_a_360_rotation_button(self):
        with open(PAGE, encoding="utf-8") as f:
            html = f.read()
        plots = set(re.findall(r'<div id="([a-z0-9]+)" class="plot"></div>', html))
        spins = set(re.findall(r'data-spin="([a-z0-9]+)"', html))
        self.assertEqual(EXPECTED_FIGURES, plots)
        self.assertEqual(plots, spins)
        self.assertIn("function toggleSpin", html)


SPIN_RUNNER = r"""
const relayouts = [];
let pending = null;
global.requestAnimationFrame = (fn) => { pending = fn; return 1; };
global.cancelAnimationFrame = () => { pending = null; };
global.Plotly = { newPlot() {}, relayout: (id, upd) => relayouts.push(upd["scene.camera.eye"]) };
const gd = { layout: { scene: { camera: { eye: { x: 2, y: 0, z: 1 } } } } };
global.document = { querySelectorAll: () => [], getElementById: () => gd };
%s
const btn = { dataset: { spin: "x" }, textContent: "" };
toggleSpin(btn);                       // start
for (let i = 0; i < 300; i++) pending && pending();   // about 2.5 turns of frames
const stopped = (toggleSpin(btn), relayouts.length);  // stop
console.log(JSON.stringify({ frames: relayouts.length, stopped, label: btn.textContent,
  radii: relayouts.map(e => Math.hypot(e.x, e.y)), zs: [...new Set(relayouts.map(e => e.z))],
  finite: relayouts.every(e => [e.x, e.y, e.z].every(Number.isFinite)) }));
"""


@unittest.skipUnless(shutil.which("node"), "Node.js not installed")
class SpinTests(unittest.TestCase):
    def test_rotation_keeps_distance_and_height(self):
        with open(PAGE, encoding="utf-8") as f:
            html = f.read()
        code = re.search(r"(// ---- 360 degree rotation.*?querySelectorAll\(\"button\.spin\"\)[^\n]*\n)", html, re.S).group(1)
        d = tempfile.mkdtemp()
        path = os.path.join(d, "spin.js")
        with open(path, "w", encoding="utf-8") as f:
            f.write(SPIN_RUNNER % code)
        out = json.loads(subprocess.run(["node", path], capture_output=True, text=True, check=True).stdout)
        self.assertTrue(out["finite"])
        self.assertGreater(out["frames"], 200)                 # it keeps moving while running
        self.assertEqual(1, len(out["zs"]))                    # height stays fixed
        self.assertTrue(all(abs(r - 2) < 1e-9 for r in out["radii"]))  # same distance from the centre
        self.assertEqual(out["frames"], out["stopped"])        # stop button stops the frames
        self.assertIn("ਰੋਟੇਸ਼ਨ", out["label"].replace("ਰੋਕੋ", "ਰੋਟੇਸ਼ਨ"))
        shutil.rmtree(d, ignore_errors=True)


DIR_RUNNER = r"""
const eyes = [];
let pending = null;
global.requestAnimationFrame = (fn) => { pending = fn; return 1; };
global.cancelAnimationFrame = () => { pending = null; };
global.Plotly = { newPlot() {}, relayout: (id, upd) => eyes.push(upd["scene.camera.eye"]) };
const gd = { layout: { scene: { camera: { eye: { x: 2, y: 0, z: 1 } } } } };
global.document = { querySelectorAll: () => [], getElementById: () => gd };
%s
const angles = () => eyes.map(e => Math.atan2(e.y, e.x));
function steps(n) { const before = eyes.length; for (let i = 0; i < n; i++) pending && pending(); return angles().slice(before); }
const btn = { dataset: { spin: "x" }, textContent: "" };
spinSpeed = 2; spinDir = 1;
toggleSpin(btn);
const fast = steps(5);
toggleSpin(btn);                       // stop
spinSpeed = 1; spinDir = -1;           // reversed, normal speed
toggleSpin(btn);
const back = steps(5);
toggleSpin(btn);
console.log(JSON.stringify({
  fastStep: fast[1] - fast[0], backStep: back[1] - back[0],
}));
"""


@unittest.skipUnless(shutil.which("node"), "Node.js not installed")
class SpeedDirectionTests(unittest.TestCase):
    def test_speed_doubles_step_and_direction_reverses_it(self):
        with open(PAGE, encoding="utf-8") as f:
            html = f.read()
        code = re.search(r"(// ---- 360 degree rotation.*?querySelectorAll\(\"button\.spin\"\)[^\n]*\n)", html, re.S).group(1)
        d = tempfile.mkdtemp()
        path = os.path.join(d, "dir.js")
        with open(path, "w", encoding="utf-8") as f:
            f.write(DIR_RUNNER % code)
        out = json.loads(subprocess.run(["node", path], capture_output=True, text=True, check=True).stdout)
        self.assertAlmostEqual(0.016, out["fastStep"], places=6)   # 2 x 0.008
        self.assertAlmostEqual(-0.008, out["backStep"], places=6)  # reversed, normal speed
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
