#!/usr/bin/env python3
"""Measure the name matcher on your own labelled pairs.

Input CSV needs columns: name_a, name_b, same (1 = same investor, 0 = different).
Optional columns are ignored.

    python evaluate.py labelled.csv                 # summary and error list
    python evaluate.py labelled.csv --errors out.csv   # write every false merge and missed merge
    python evaluate.py labelled.csv --threshold 0.92
"""
import argparse, csv, sys
import dedupe


def evaluate(rows, thr=dedupe.THR_DEFAULT):
    """Return (metrics dict, list of error rows). Pure function, easy to test."""
    tp = fp = fn = tn = 0
    errors = []
    for r in rows:
        gold = str(r["same"]).strip() == "1"
        m = dedupe.match(dedupe.Key(r["name_a"]), dedupe.Key(r["name_b"]), thr)
        pred = m is not None
        if pred and gold: tp += 1
        elif pred and not gold:
            fp += 1; errors.append({"type": "false_merge", "name_a": r["name_a"], "name_b": r["name_b"],
                                    "confidence": m[0], "reason": m[1]})
        elif gold and not pred:
            fn += 1; errors.append({"type": "missed_merge", "name_a": r["name_a"], "name_b": r["name_b"],
                                    "confidence": "", "reason": ""})
        else: tn += 1
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    metrics = {"pairs": tp + fp + fn + tn, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
               "precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4),
               "threshold": thr}
    return metrics, errors


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("labelled_csv")
    ap.add_argument("--threshold", type=float, default=dedupe.THR_DEFAULT)
    ap.add_argument("--errors", help="write false merges and missed merges to this CSV")
    a = ap.parse_args(argv)
    with open(a.labelled_csv, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    missing = [c for c in ("name_a", "name_b", "same") if rows and c not in rows[0]]
    if missing or not rows:
        sys.exit(f"error: the CSV needs the columns name_a, name_b and same (missing: {missing or 'all, no rows'})")
    metrics, errors = evaluate(rows, a.threshold)
    for k, v in metrics.items():
        print(f"{k:>10}: {v}")
    if errors:
        print(f"\n{len(errors)} errors:")
        for e in errors[:50]:
            print(f"  {e['type']:<13} {e['name_a']!r} | {e['name_b']!r}")
        if len(errors) > 50:
            print(f"  ... {len(errors) - 50} more (use --errors)")
    if a.errors:
        with open(a.errors, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["type", "name_a", "name_b", "confidence", "reason"])
            w.writeheader(); w.writerows(errors)
        print(f"errors written to {a.errors}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
