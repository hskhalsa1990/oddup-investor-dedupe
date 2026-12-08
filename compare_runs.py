#!/usr/bin/env python3
"""Compare two result files and list the names whose grouping changed.

Use it before adopting a rule or threshold change:

    python dedupe.py input.csv -o before.csv          # the current rules
    python dedupe.py input.csv -o after.csv           # after your change
    python compare_runs.py before.csv after.csv

A name is "newly merged" if it now shares a group with names it did not share with before,
and "newly split" if it left a group it used to be in. Both files need id, name and cluster_id.
"""
import argparse, csv, sys
from collections import defaultdict


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for c in ("id", "name", "cluster_id"):
        if rows and c not in rows[0]:
            raise SystemExit(f"error: {path} needs the column '{c}'")
    return rows


def groups(rows):
    """id -> frozenset of ids in the same group."""
    by = defaultdict(set)
    for r in rows: by[r["cluster_id"]].add(r["id"])
    return {r["id"]: frozenset(by[r["cluster_id"]]) for r in rows}


def compare(before_rows, after_rows):
    """Return (newly_merged, newly_split) as lists of (name, before_group_names, after_group_names)."""
    gb, ga = groups(before_rows), groups(after_rows)
    name = {r["id"]: r["name"] for r in after_rows + before_rows}
    merged, split = [], []
    for i in ga:
        if i not in gb: continue
        before, after = gb[i], ga[i]
        if after - before:
            merged.append((name[i], sorted(name[j] for j in before), sorted(name[j] for j in after)))
        elif before - after:
            split.append((name[i], sorted(name[j] for j in before), sorted(name[j] for j in after)))
    return merged, split


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("before"); ap.add_argument("after")
    ap.add_argument("--show", type=int, default=20, help="how many changes to print")
    a = ap.parse_args(argv)
    merged, split = compare(load(a.before), load(a.after))
    print(f"newly merged names: {len(merged)}   newly split names: {len(split)}")
    for label, items in (("MERGED", merged), ("SPLIT", split)):
        for n, b, af in items[:a.show]:
            print(f"  {label:<6} {n!r}: before {b} -> after {af}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
