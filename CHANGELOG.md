# Changelog

## v1 and the start of v2

- Offline and stdlib-only: no probablepeople API calls, and the hard-coded API key is removed (rotate it - it was public).
- Rule-based instead of ~300 hand-maintained name lists: names are split into core / generic words (Capital, Fund...) / geography.
- Geography must match (Sequoia China != Sequoia India); generic type words must match (Legend Holdings != Legend Capital).
- Typos caught via similarity threshold; word-order variants and bracketed Chinese aliases handled.
- Fast: blocking by name prefix instead of "last 25 investors" window, so no order-dependence.
- Union-find clustering; canonical name prefers crunchbase source, then shortest name.
- Output adds cluster_id, cluster_size, kind (person/organization) plus a markdown report.

## v2.1
- `review_pairs.csv`: borderline pairs that were NOT merged (same core name, different type word, e.g. "Unitus Seed Fund" vs "Unitus Equity"). Check these by hand.
- `test_dedupe.py`: run `python -m unittest` to verify merge / keep-separate rules.

## v2.2
- `confidence` (0-1, lowest link in the group) and `reason` columns explain every merge.
- Acronyms: "KKR" = "Kohlberg Kravis Roberts" (confidence 0.8). Short ones like "YC" go in rules.json.
- CJK names in brackets are kept as aliases: two rows sharing the same Chinese name merge (0.97).
- `rules.json`: `always_merge` / `never_merge` pairs, no code changes. Use `--rules path`.

## v2.3
- **Speed:** `pip install rapidfuzz` and it is used automatically (stdlib fallback otherwise). Huge name blocks are split further, so million-row files stay workable.
- **Add new names:** `python store.py import input.csv` once, later `python store.py add new.csv`. A new name joins the best-matching existing group or starts a new one; old groups are never merged or split. (An incremental load can differ slightly from a one-shot `dedupe.py` run: 5,010 vs 5,016 groups on the sample.)
- **SQLite + API:** `python store.py lookup "Name"`; `python store.py serve --port 8000` then `GET /lookup?name=...` and `POST /add` with a JSON list of `{id, name, ...}`. Binds to 127.0.0.1 only, no login: do not expose it publicly.
- **Charts:** `dedupe.py` now writes `report.html` (reasons, confidence, person vs organization, source, country/city, biggest groups).
- **Extra data:** optional CSV columns `website` and `founded`. Same website domain merges (0.98); different founded years block a merge.

## v2.4
- Acronym pairs ("KKR" / "Kohlberg Kravis Roberts") are **not merged automatically** any more: on the sample they gave false hits (SMC, SSI, RRE). They appear in `review_pairs.csv` (column `why` = acronym). Use `--acronyms` to auto-merge, or add confirmed pairs to rules.json.
- Chinese aliases: a hyphenated bracket name stays one alias, so a mixed name no longer merges with a different firm.
- Acronym / Chinese-alias / website candidates are now also searched across different first letters.
- `store.py` now uses the same candidate search (prefix, acronym, Chinese alias, website) and honours rules.json and --acronyms. Tests: `python -m unittest` (13).
- The web page now has the same confidence/reason, Chinese alias, website/founded and rules features (Rules tab) and a reasons chart.

## v2.5
- `web/oddup.html`: the full web app as one offline file (open it in a browser; the published copy has the same code). Review tab: undo, skip, list of saved decisions with remove; groups tab: "remove from group" button; rules tab: import/export decisions.

## v2.6
- `--review PATH` and `--html PATH` choose where `review_pairs.csv` and `report.html` are written. Before, both were always written to the current folder, ignoring `-o` and `--report`.
- `test_cli.py` runs the command end to end and checks the output files. Tests: `python -m unittest` (18).

## v2.7
- `store.py serve` can require a token: set `ODDUP_TOKEN=...` (or `--token`), then every request needs `Authorization: Bearer ...`. Without a token it is open, as before, and must stay on 127.0.0.1.
- POST bodies over 10 MB are refused with 413.
- `test_api.py` tests the HTTP API: token, body limit, add and lookup. Tests: `python -m unittest` (18).

## v2.8
- `store.py import` now uses the same grouping code as `dedupe.py`, so a database built by `import` gives exactly the same groups as a one-shot run. The 5,010 vs 5,016 difference from v2.3 came from the incremental path and is only present when names are added later with `add`.
- `import` replaces the whole table. Use `add` for new names only.
- `test_import.py` checks that import matches `dedupe.run` and that add still works afterwards. Tests: `python -m unittest` (21).

## v2.9
- Tests no longer leak files or sockets: `python -W default -m unittest` runs without ResourceWarnings.
- The CLI closes its CSV input files. HTTP tests close their servers.

## v3.0
- **One similarity metric everywhere.** Before, the Python fallback used difflib's SequenceMatcher and rapidfuzz used another formula, so the same input could give different groups depending on whether rapidfuzz was installed. Both now use Levenshtein (1 - edit distance / longest length), and so does the web app.
- **Default threshold is 0.90** (was 0.92). It is set in `dedupe.THR_DEFAULT`. On the sample it adds two merges, both real typos: "Startstrike Ventures" / "Starstrike Ventures" and "China United SME Gaurantee" / "China United SME Guarantee". Pass `--threshold 0.92` to get the old behaviour.
- **Web app is synced with the Python code.** `build_web.py` copies the word lists (LEGAL, GENERIC, WEAK, ORG words, GEO countries) and the threshold from `dedupe.py` into `web/oddup.html`. Before, the web app used a short hand-picked country list and a different threshold. Run `python build_web.py` after editing `dedupe.py`.
- **`test_parity.py`** runs the browser matcher with Node.js and checks it gives the same answers as Python on 18 name pairs. It is skipped if Node is not installed.
- Tests: `python -m unittest` (22).

## v3.1: all scripts (languages)
- **Bug fixed:** the tokenizer dropped every non-ASCII letter, so names in Russian, Japanese, Hindi, Korean, Arabic and other scripts became empty and never matched. Now letters, digits and marks of every script are kept. Accents on Latin letters are still removed (Café = Cafe).
- Marks in non-Latin scripts are kept (Hindi vowel signs, Japanese dakuten), so a name like "टाटा कैपिटल" stays two words.
- The web app uses the same rule (Unicode property escapes), and `test_parity.py` checks it against Python on Russian, Japanese, Hindi and Korean pairs.
- Regression tests in `test_dedupe.py`. Tests: `python -m unittest` (23).

## v3.2: more languages, safer aliases
- **Legal suffixes** in more languages: ООО, ОАО, ЗАО, SARL, SAS, SRL, SpA, Sdn Bhd, Pty, NV, Oy, KK. Ambiguous short ones (AS, AB, SL) are left out on purpose.
- **Generic words** in Russian, German, Spanish, Portuguese, Japanese, Korean and Hindi (for example капитал, Kapital, キャピタル, 벤처스, फंड). They are matched as whole words, like "capital" and "fund".
- **Chinese/Japanese/Korean aliases come from brackets only.** Before, any katakana or kanji run counted as an alias, so two unrelated companies that shared "ソフトバンク" could merge at 0.97. The rule is now "Sequoia (红杉资本)" style only.
- Web app synced again with `build_web.py`; `test_parity.py` covers the new cases.
- Tests: `python -m unittest` (24).

## v3.3: web app can ask the server
- The "ਗਰੁੱਪ ਅਤੇ ਖੋਜ" tab has a "ਸਰਵਰ ਤੋਂ ਲੱਭੋ" box. Enter the server address and, if you set one, the token. It sends `GET /lookup` and shows the group. The token is kept only in the page's memory, not saved.
- `store.py serve --origin ORIGIN` allows the web page to call the API from the browser. Use `--origin null` when oddup.html is opened from a file (`file://`). Without `--origin`, no CORS headers are sent, as before.
- The server is still meant for your own machine. Use a token if anyone else can reach the port.
- Tests: `python -m unittest` (26). The browser box is checked for syntax only; there is no browser test yet.

## v3.4: browser tests
- `test_browser.py` opens `web/oddup.html` from disk in Chromium (Playwright) and checks two flows: the demo data loads with no JavaScript errors, and the "ਸਰਵਰ ਤੋਂ ਲੱਭੋ" box gets a group from a live `store.py` server.
- Needs `pip install playwright` and `playwright install chromium`. Without them the test is skipped, not failed.
- Tests: `python -m unittest` (28, including 2 browser tests when available).

## v3.5: CSV upload test
- `test_browser.py` also uploads a CSV file through the page's file input and checks the stats (3 names, 2 investors) and the group list.
- Tests: `python -m unittest` (29, browser tests included when Playwright and Chromium are installed).

## v3.6: review decision test
- `test_browser.py` checks the review flow: a near-duplicate pair is shown, "ਮਿਲਾਓ" is clicked, and the groups tab then shows 2 investors with 1 merged.
- Tests: `python -m unittest` (30, browser tests included when Playwright and Chromium are installed).

## v3.7: keep-separate and undo tests
- Browser tests cover "ਵੱਖਰੇ ਰੱਖੋ" (the pair stays apart and the decision is saved) and "ਪਿਛਲਾ ਫ਼ੈਸਲਾ ਵਾਪਸ ਲਓ" (the pair goes back into the queue).
- Tests: `python -m unittest` (31, browser tests included when Playwright and Chromium are installed).

## v3.8: remove-from-group test
- Browser test: the "ਇੱਥੋਂ ਹਟਾਓ" button takes a name out of its group, the name counts as its own investor again, and the stats update.
- Tests: `python -m unittest` (32, browser tests included when Playwright and Chromium are installed).

## v3.9: download the result CSV
- New "CSV ਡਾਊਨਲੋਡ ਕਰੋ" button saves `oddup_result.csv` straight to your computer. The copy button still works. Before, the page said it could not download, so you had to copy and paste a large text box.
- The file starts with a UTF-8 byte-order mark, so Excel shows Punjabi, Chinese, Japanese and other non-ASCII names correctly.
- Browser test checks the download's name, header and rows.
- Tests: `python -m unittest` (33, browser tests included when Playwright and Chromium are installed).

## v4.0: download the decisions file
- In the "ਨਿਯਮ" tab, "ਫ਼ੈਸਲੇ ਫ਼ਾਈਲ ਵਜੋਂ ਡਾਊਨਲੋਡ ਕਰੋ" saves `oddup_decisions.json`. Load that file later on the same CSV and the decisions come back. Before, the only way to keep them was to copy and paste text.
- Browser test: decide a merge, download the file, reload the page with the same CSV, load the file, and check the merge is restored.
- Tests: `python -m unittest` (34, browser tests included when Playwright and Chromium are installed).

## v4.1: merged-groups summary
- Groups tab: "ਮਿਲੇ ਗਰੁੱਪਾਂ ਦਾ ਸੰਖੇਪ (CSV)" downloads `oddup_merged_summary.csv`, one row per group with more than one name. Columns: group_id, canonical_name, members_count, members (joined with " | "), confidence.
- Unlike the on-screen list, which shows the first 100 groups, the file contains every merged group.
- Fields are CSV-quoted, so names with commas (such as "Warburg Pincus, Inc") stay in one column. The file has a UTF-8 byte-order mark for Excel.
- Browser test parses the file with Python's csv module and checks the group.
- Tests: `python -m unittest` (35, browser tests included when Playwright and Chromium are installed).

## v4.2: decisions as CSV
- Rules tab: "ਫ਼ੈਸਲੇ CSV ਵਜੋਂ ਡਾਊਨਲੋਡ ਕਰੋ" saves `oddup_decisions.csv` with columns id_a, id_b, decision. It is for spreadsheets and audits. The JSON file is still what the app loads back.
- Tests: `python -m unittest` (36, browser tests included when Playwright and Chromium are installed).

## v4.3: load decisions back from CSV
- The "ਫ਼ੈਸਲਿਆਂ ਦੀ ਫ਼ਾਈਲ" picker now accepts `.csv` as well as `.json`. Edit `oddup_decisions.csv` in a spreadsheet, load it back on the same CSV, and the merge/keep decisions apply.
- Only rows with `decision` set to `merge` or `keep` are used. A CSV without `id_a`, `id_b` and `decision` columns gets a message instead of loading.
- Fixed while adding this: the new parser was first given the name of an existing upload parser, which broke CSV upload. The new one is `parseDecisionRows`.
- Browser test: decide, download the CSV, reload, load it back, check the merge is restored.
- Tests: `python -m unittest` (37, browser tests included when Playwright and Chromium are installed).

## v4.4: order-independent decision keys
- A decision now matches its pair whichever column the two ids are in. Before, a swapped `id_a`/`id_b` in the spreadsheet silently did nothing. This applies to both CSV and JSON loading, using the same key order the app uses.
- Browser test: a merge row written as `2,1` is applied to the pair 1 and 2.
- Tests: `python -m unittest` (38, browser tests included when Playwright and Chromium are installed).

## v4.5: faster on large files
- Two exact checks now run before the edit-distance step: the length ratio, and the number of shared characters. Both only skip pairs that cannot reach the threshold, so the groups are the same as before. Checked: identical output on the sample and on a 20,000-row synthetic file, and a randomised test that the bounds never hide a match.
- Synthetic 20,000-row file: 24 s down to about 11 s. The sample (5,116 rows) takes about 0.1 s.
- The synthetic file is a worst case: its names come from a tiny vocabulary, so many rows share blocks. Real files with varied names should be faster.
- Tests: `python -m unittest` (39, browser tests included when Playwright and Chromium are installed).

## v5.0: Power BI
- `powerbi/` folder: a Power Query script for the Investors table (`oddup_investors.pq`), one for Decisions (`oddup_decisions.pq`), and DAX measures (`oddup_measures.dax`). `powerbi/README_powerbi.md` has the steps and suggested visuals.
- Measures: Total Names, Distinct Investors, Names Merged, Duplicate Rate, Groups With Duplicates, Largest Group Size, Avg Merge Confidence, Confident Merge Share, and Decisions Merge, Keep and Total.
- `powerbi/sample/oddup_result.csv` is the sample file in the app's export format. `powerbi/expected_kpis.json` holds its expected numbers (5,116 names, 5,012 investors, 104 merged).
- `test_powerbi.py` checks the measure definitions against the sample, checks that every measure is in the DAX file, and checks that the M scripts use the app's column names. It does not run Power BI or DAX.
- Not tested in Power BI Desktop. Open the report once with your own export and compare the cards with the app's stats panel.
- Tests: `python -m unittest` (43, browser tests included when Playwright and Chromium are installed).

## v5.1: more Power BI functions
- `powerbi/oddup_measures_extended.dax`: 14 more measures grouped by function type. Aggregation (Groups Count, Avg Duplicate Group Size, Singleton Investors), filter context (High, Medium and Low Confidence Merges), ratios with DIVIDE (Largest Group Share, Merged Names Share Of Groups), VAR and SWITCH (Merge Health), text (Selected Group Members with CONCATENATEX, Duplicate Rate Label with FORMAT), and ranking (Type Rank By Names, Type Rank By Duplicates with RANKX).
- `powerbi/oddup_queries_extended.pq`: three more queries. GroupSummary (Table.Group, List.Max, Text.Combine), InvestorsWithBand (Table.AddColumn with if/then/else, Text.Trim), and TypeCounts (Table.Group, Table.Sort).
- Not included: date and time intelligence (DATEADD, TOTALYTD and similar), since the data has no dates. Measures for sales or a star schema are not included either. Power BI has hundreds of functions, and these are the ones this data can use.
- `test_powerbi_extended.py` checks the new values against the sample, that every measure is in the DAX file, and that M queries use valid `_[column]` references. It does not run DAX or M.
- Tests: `python -m unittest` (46, browser tests included when Playwright and Chromium are installed).

## v6.0: GitHub project
- Repository layout: code at the root, `web/`, `powerbi/`, `diagrams/`, `.github/workflows/`.
- Added `README.md` for GitHub, `LICENSE` (MIT, copyright holder to fill in), `.gitignore`, `Makefile`, `requirements.txt` and `requirements-dev.txt`.
- CI workflow runs the full test suite on push and pull request (Python 3.12, Node 20, Chromium).
- `diagrams/3d_diagrams_dark.html`: the five dark-theme 3D plots, with a test (`test_diagrams.py`).
- Generated files (`report.html`, `report.md`, `review_pairs.csv`) are excluded through `.gitignore`.
- The CLI reports a missing `id` or `name` column with a clear message instead of a traceback.

## v6.1: five more 3D diagrams
- `diagrams/3d_diagrams_dark.html` now has ten dark-theme plots. New: Lorenz attractor (RK4 integration), DNA double helix, torus, Gaussian mixture density with projected contours, and a saddle surface with gradient-flow paths.
- `test_diagrams.py` checks all ten figures for finite values and a dark background.

## v6.2: fifteen 3D diagrams with 360° rotation
- `diagrams/3d_diagrams_dark.html` has fifteen dark-theme plots. New: Möbius strip, hyperboloid of one sheet, Fibonacci sphere, methane molecule and terrain elevation.
- Every plot has a "▶ 360° ਰੋਟੇਸ਼ਨ" button that orbits the camera, and "❚❚ ਰੋਕੋ" stops it.
- Tests check that all fifteen figures are valid, that each plot has a rotation button, and that rotation keeps a constant distance and height.

## v6.3: twenty 3D diagrams
- `diagrams/3d_diagrams_dark.html` has twenty dark-theme plots. New: trefoil knot (tube around a curve, with a moving frame), helicoid, spiral galaxy, Klein bottle, and a 3D histogram built from closed boxes.
- Every new plot has the 360° rotation button.
- `test_diagrams.py` covers all twenty figures.

## v6.4: diagram page controls
- Dark/light theme switch, remembered in the browser (defaults to the system setting).
- Rotation speed slider (0.2× to 3×) and a button to reverse the rotation direction.
- Search box to filter diagrams by title.
- Per-diagram buttons: full screen, and JSON download of the plotted x, y and z values.
- Tests: speed doubles the rotation step, and reverse flips it. Controls are checked for syntax and run in the data test.
- Not yet tested in a real browser: the light theme, search, full screen and JSON download.

## v7.0.0: packaging, evaluation and review policy
- **Packaging:** `pyproject.toml` (PEP 621) with the `oddup-dedupe` and `oddup-store` commands. Install with `pip install .`.
- **Evaluation:** `eval/gold_pairs.csv` (44 labelled pairs) and `test_evaluation.py`. On this set: precision 1.0, recall 0.68. Labels were written by the authors, so this is a regression check, not an accuracy claim.
- **Review policy:** a pair where one name has a company word and the other does not ("Benchmark" vs "Benchmark Capital") is listed for review instead of being merged. Without this, corporate arms and subsidiaries could be merged with their parent.
- **Weak words:** "capital" and "investment(s)" can now differ between otherwise identical names (the list is in `dedupe.WEAK`). This does not change the sample output.
- **CI:** `ruff check`, `mypy` and `python -m build` run in the workflow. Not run locally before this release.
- **Docs:** README has install steps, a quality and status section with known limits, and this changelog.
- Not included: an independent labelled dataset, a security review, HTTPS, user accounts and rate limits for the API. See the README "Known limits".

## v7.0.1: author metadata
- Author and copyright holder set to H.S. Khalsa in `LICENSE`, `pyproject.toml` and the README.
- Added `CITATION.cff`.

## v7.1.0: API rate limit
- `store.py serve` limits each client IP to 120 requests a minute by default (`--rate N`, 0 turns it off). Over the limit it returns HTTP 429.
- Tests: the limiter blocks after the limit and resets after the window, and the HTTP server returns 429 over the limit.
- The API still has no HTTPS and no user accounts. See README "Known limits".

## v7.2.0: evaluate your own labels
- `evaluate.py labelled.csv`: precision, recall, F1, and a list of every false merge and missed merge (optionally written to CSV with `--errors`). Works on any CSV with `name_a`, `name_b` and `same` columns.
- Tests cover the metrics, the error lists, and rejection of a CSV without labels.

## v7.3.0: JSON summary
- `dedupe.py --json-summary PATH` writes the input row count, unique investors, merged names, groups with duplicates, largest group, review pair count, and the largest groups (`--top N`, default 20) with their members and lowest confidence.
- On the sample file the summary gives 5,012 unique investors, 104 merged names and 101 groups, the same as the text report.
- Tests cover the summary counts and the CLI output.

## v7.4.0: keep the input's other columns
- The CLI output keeps every other input column (for example `source` or `country`), so results join back to the original file. `--no-extra-columns` writes only the standard columns.
- Tests cover both modes.

## v7.5.0: placeholders and match explanations
- Placeholder names ("N/A", "Unknown", "Individual", "TBD", "-", "?" and similar, or empty) are kept as separate rows. Before, two placeholder rows could merge with each other. `--keep-placeholders` restores the old behaviour.
- `explain_match.py "A" "B"` prints the core words, generic words, countries and decision for two names.
- The sample file gives the same results as before (5,012 investors, 104 merged, 171 review pairs).
- Tests cover placeholder detection, placeholder rows in the CLI, and the explain output.

## v7.6.0: compare runs and export the database
- `compare_runs.py before.csv after.csv` lists the names whose grouping changed (newly merged or newly split), so a rule or threshold change can be checked before it is adopted.
- `store.py export [FILE]` writes the stored investors and their groups to CSV.
- Tests cover the comparison in both directions and the export.


## Flat layout

- All files moved to the repository root (only `.github/workflows/` remains). `web/oddup.html` is now `oddup.html`, `diagrams/README.md` is `README_diagrams.md`, `eval/gold_pairs.csv` is `gold_pairs.csv`, `powerbi/sample/oddup_result.csv` is `oddup_result_sample.csv`. Tests and `build_web.py` use the new paths.
- README now includes the architecture diagram, result charts and a gallery of the 20 3D plots as PNG images.
