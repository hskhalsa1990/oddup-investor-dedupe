# Oddup: investor name de-duplication

Oddup groups duplicate and variant investor names, such as "Warburg Pincus LLC", "Warburg Pincus (华平投资)" and "Warburg Pincus". It runs offline, with no API keys, and it works for names in many scripts (Latin, Cyrillic, CJK, Japanese, Korean, Hindi and others).

It has four parts that share the same matching rules:

- **`dedupe.py`**: command-line tool. Reads a CSV, writes the cleaned CSV, a Markdown report, an HTML report and a list of borderline pairs for review.
- **`store.py`**: keeps a SQLite database of names. Import once, then add new names. It can also serve a small HTTP API.
- **`oddup.html`**: a single-file web app that works offline in the browser. Upload a CSV, review pairs, download results and decisions.
- **Power BI files** (`oddup_*.pq`, `oddup_*.dax`, `README_powerbi.md`): Power Query, DAX measures and a guide for a Power BI report on the results.

The 3D diagrams page (`3d_diagrams_dark.html`) is separate. See `README_diagrams.md`.

Add `--json-summary summary.json` to get the counts and the largest groups as JSON, for scripts and dashboards.

Placeholder names ("N/A", "Unknown", "Individual", "TBD" and similar) are kept as separate rows and never merged with each other. Use `--keep-placeholders` to treat them like any other name.

To see why two names match or don't:

```bash
python explain_match.py "Warburg Pincus LLC" "Warburg Pincus"
```

Before you change a rule or the threshold, compare the old and new results to see which names would move:

```bash
python dedupe.py input.csv -o before.csv
# change rules.json or --threshold, then
python dedupe.py input.csv -o after.csv
python compare_runs.py before.csv after.csv
```

To export the stored database: `python store.py --db oddup.db export stored.csv`.

## Diagrams and charts

### Architecture

![Oddup architecture](diagram_architecture.png)

### Results on the bundled sample (`cleaned.csv`: 5,116 names, 5,012 distinct investors, 104 names merged)

| | |
|---|---|
| ![KPIs](chart_kpis.png) | ![Group sizes](chart_group_sizes.png) |
| ![Confidence](chart_confidence.png) | ![Source types](chart_source_types.png) |

### Evaluation on the labelled set (`gold_pairs.csv`, 44 pairs)

![Evaluation](chart_evaluation.png)

Precision 1.00, recall 0.68. The labels were written by the authors, so this is a regression check, not a measure of accuracy on your data.

### 3D gallery

Static previews of the 20 plots in `3d_diagrams_dark.html`. Open that file in a browser for the interactive versions (drag, zoom, 360-degree rotation). The previews are redrawn with matplotlib, so they are close to, but not pixel-identical with, the Plotly page.

| | | |
|---|---|---|
| ![Seismic Wave](3d_seismic.png) | ![Radar Data](3d_radar.png) | ![Solar System](3d_solar.png) |
| ![Particle Simulation](3d_particles.png) | ![Monte Carlo](3d_montecarlo.png) | ![Lorenz Attractor](3d_lorenz.png) |
| ![DNA Double Helix](3d_dna.png) | ![Torus](3d_torus.png) | ![Gaussian Mixture](3d_gmm.png) |
| ![Saddle Surface](3d_saddle.png) | ![Mobius Strip](3d_mobius.png) | ![Hyperboloid](3d_hyperboloid.png) |
| ![Fibonacci Sphere](3d_fibsphere.png) | ![Methane Molecule](3d_methane.png) | ![Terrain](3d_terrain.png) |
| ![Trefoil Knot](3d_trefoil.png) | ![Helicoid](3d_helicoid.png) | ![Spiral Galaxy](3d_galaxy.png) |
| ![Klein Bottle](3d_klein.png) | ![3D Histogram](3d_hist3d.png) |  |

## Install

```bash
pip install .            # installs the oddup-dedupe and oddup-store commands
pip install ".[fast]"    # adds rapidfuzz for large files
pip install -e ".[dev]"  # development: tests, lint, type check
```

## Quick start

```bash
oddup-dedupe input.csv -o out.csv --report report.md
```

Input needs an `id` column and a `name` column. The output adds `cluster_id`, `cluster_size`, `confidence` and `reason`. Other input columns (such as `source` or `country`) are kept, so results join back to the original file. Use `--no-extra-columns` to drop them.

Optional: `pip install -r requirements.txt` for `rapidfuzz`, which speeds up large files.

## How matching works

- Names are split into core words, generic words (Capital, Fund, Ventures...) and legal suffixes (LLC, GmbH, ООО...). Legal suffixes are ignored.
- Geography must match. "Sequoia China" and "Sequoia India" stay apart.
- Generic words must match. "Legend Holdings" and "Legend Capital" stay apart.
- Similarity is Levenshtein-based, with threshold 0.90 by default (`--threshold`).
- Bracketed Chinese, Japanese or Korean aliases ("Sequoia (红杉资本)") count as the same name.
- `rules.json` lists pairs that are always or never merged. No code changes needed.
- Every merge has a confidence and a reason.

## Tests

```bash
make test          # everything
make test-fast     # without the browser tests
```

Browser tests need `playwright install chromium`. The parity test needs Node.js. Both are skipped if their tools are missing. The CI workflow in `.github/workflows/tests.yml` (the only folder, because GitHub Actions requires it) runs everything.

## Layout

The project is flat: all files are in the root. The only folder is `.github/workflows/`, which GitHub requires for CI.

| File | What it is |
|---|---|
| `dedupe.py` | matching and CLI |
| `store.py` | SQLite store and HTTP API |
| `countryinfo.py` | country names used for the geography rule |
| `oddup.html` | web app (single file, offline) |
| `build_web.py` | copies word lists and threshold from `dedupe.py` into the web app |
| `explain_match.py`, `compare_runs.py`, `evaluate.py` | helper tools |
| `rules.json` | always-merge and never-merge rules |
| `cleaned.csv` | sample output for trying the tools |
| `gold_pairs.csv` | labelled pairs for the evaluation |
| `oddup_result_sample.csv`, `expected_kpis*.json` | Power BI sample data and expected numbers |
| `oddup_*.pq`, `oddup_*.dax`, `README_powerbi.md` | Power BI files |
| `3d_diagrams_dark.html`, `README_diagrams.md` | interactive 3D diagrams page |
| `3d_*.png`, `chart_*.png`, `diagram_*.png` | images used in this README |
| `test_*.py` | tests |
| `CHANGELOG.md` | version history |

## Notes

- The HTTP API is meant for your own machine. Set `ODDUP_TOKEN` before you expose it, and only use `--origin` for the page you trust.
- The Power BI report has not been opened in Power BI Desktop by the authors. `powerbi/README_powerbi.md` explains how to check it.
- The sample `cleaned.csv` comes from a public investor dataset. Check its licence before you redistribute it.

## Quality and status

- **Measure your own data:** `python evaluate.py labelled.csv --errors errors.csv` prints precision, recall, F1 and each false merge or missed merge. The input needs `name_a`, `name_b` and `same` (1 or 0) columns.
- **Accuracy:** on the labelled set in `eval/gold_pairs.csv` (44 pairs), precision is 1.0 and recall is 0.68. The labels were written by the authors, not an independent annotator, so this is a regression check. It is not a measure of accuracy on your data. Run `python test_evaluation.py` to see the numbers.
- **Policy:** corporate venture arms and subsidiaries are treated as separate investors. "Microsoft Ventures" is not merged with "Microsoft". Pairs where one name has a company word and the other does not, such as "Benchmark" and "Benchmark Capital", go to the review list (`--review`) instead of being merged.
- **Tests:** 54 unit, integration and browser tests, plus a Node-based check of the 3D diagrams page.
- **Lint and types:** `ruff` and `mypy` are configured in `pyproject.toml` and run in CI. They were not run on the author's machine before this release, so the first CI run may report issues.
- **Known limits:**
  - Power BI report and 3D diagram page are not yet checked in Power BI Desktop or in a real browser by the authors.
  - The HTTP API has a single shared token and no user accounts. It has a per-client rate limit (`--rate`, default 120 requests a minute) but no HTTPS. Run it on your own machine or behind a reverse proxy with TLS.
  - The web app keeps the whole file in browser memory, so very large files may be slow.
  - No formal security review has been done.

## License and author

Copyright (c) 2026 H.S. Khalsa. Released under the MIT License. See `LICENSE`. To cite, see `CITATION.cff`.
