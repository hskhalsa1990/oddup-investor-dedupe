# Power BI report for Oddup

This folder connects Power BI Desktop to the files Oddup exports.

## What you need
- Power BI Desktop (free).
- From Oddup: `oddup_result.csv` (Groups tab, "CSV ਡਾਊਨਲੋਡ ਕਰੋ") and, optionally, `oddup_decisions.csv` (Rules tab, "ਫ਼ੈਸਲੇ CSV ਵਜੋਂ ਡਾਊਨਲੋਡ ਕਰੋ").
- `oddup_result_sample.csv` is included for trying the report.

## Steps
1. **Parameters.** Home > Transform data > Manage parameters > New parameter. Create two text parameters: `ResultPath` (full path to `oddup_result.csv`) and `DecisionsPath` (full path to `oddup_decisions.csv`).
2. **Investors table.** Home > Transform data > New source > Blank query. Open Advanced Editor, paste the contents of `oddup_investors.pq`, and rename the query to `Investors`.
3. **Decisions table.** Repeat step 2 with `oddup_decisions.pq`, named `Decisions`. Skip this if you have no decisions file.
4. **Measures.** Close and apply. In the Modeling tab, create new measures and paste each measure from `oddup_measures.dax`. You can paste the whole file one block at a time.
5. **Visuals** (suggested):
   - Cards: Total Names, Distinct Investors, Names Merged, Duplicate Rate.
   - Card: Largest Group Size, Groups With Duplicates.
   - Gauge or card: Confident Merge Share (confidence 0.9 or higher).
   - Histogram or column chart: `confidence` on the x-axis, count of names on the y-axis, filtered to `cluster_size` greater than 1.
   - Table: `name`, `cluster_size`, `confidence`, `reason`, with a filter on `cluster_size` greater than 1 and sorted by `cluster_size`. These are the merged groups.
   - Cards on Decisions: Decisions Merge, Decisions Keep.

## Notes
- The app writes the file with a byte-order mark and UTF-8. The M script sets encoding 65001 (UTF-8), so Punjabi, Chinese and Japanese names load correctly.
- `root` is blank for each group's main name and holds that name on the other members, as in the app.
- `confidence` is blank for names that are not in a group. Averages and shares ignore blanks.
- Refresh after each new export: Home > Refresh. Change the path parameters if the files move.
- The measure definitions are the same as the app's stats panel. `test_powerbi.py` checks the numbers against the sample. It does not run DAX, so open the report and compare the cards with the app's stats panel once with your own file.
