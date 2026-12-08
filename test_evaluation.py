"""Measures precision and recall of the name matcher on gold_pairs.csv.

The pairs and their labels were written by the project authors, not by an independent
annotator, and the set is small (about 40 pairs). Treat the numbers as a regression check,
not as a measure of accuracy on real data.

Policy used for the labels: a corporate venture arm or a subsidiary is a separate investor,
so "Microsoft Ventures" is not the same as "Microsoft".
"""
import csv, os, unittest
import dedupe

HERE = os.path.dirname(os.path.abspath(__file__))
GOLD = os.path.join(HERE, "gold_pairs.csv")

# regression floors: lower these only with a reason written in CHANGELOG.md
MIN_PRECISION = 1.0      # never merge two different investors (on this set)
MIN_RECALL = 0.65        # currently 0.68; bare-name vs company pairs are sent to review, not merged


def evaluate():
    with open(GOLD, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    tp = fp = fn = tn = 0
    for r in rows:
        gold = r["same"] == "1"
        pred = dedupe.match(dedupe.Key(r["name_a"]), dedupe.Key(r["name_b"]), dedupe.THR_DEFAULT) is not None
        if pred and gold: tp += 1
        elif pred: fp += 1
        elif gold: fn += 1
        else: tn += 1
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    return {"pairs": len(rows), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": round(precision, 3), "recall": round(recall, 3)}


class EvaluationTests(unittest.TestCase):
    def test_precision_and_recall_floors(self):
        r = evaluate()
        self.assertGreaterEqual(r["precision"], MIN_PRECISION, r)
        self.assertGreaterEqual(r["recall"], MIN_RECALL, r)

    def test_gold_file_has_both_labels(self):
        with open(GOLD, encoding="utf-8", newline="") as f:
            labels = {r["same"] for r in csv.DictReader(f)}
        self.assertEqual({"0", "1"}, labels)


if __name__ == "__main__":
    print(evaluate())
    unittest.main()


class EvaluateCliTests(unittest.TestCase):
    def test_evaluate_command_matches_gold_summary(self):
        import evaluate as ev
        with open(GOLD, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        metrics, errors = ev.evaluate(rows)
        self.assertEqual(metrics["pairs"], len(rows))
        self.assertEqual(metrics["fp"], sum(1 for e in errors if e["type"] == "false_merge"))
        self.assertEqual(metrics["fn"], sum(1 for e in errors if e["type"] == "missed_merge"))
        self.assertEqual(0, ev.main([GOLD]))

    def test_rejects_csv_without_labels(self):
        import tempfile, evaluate as ev
        d = tempfile.mkdtemp(); p = os.path.join(d, "bad.csv")
        with open(p, "w", encoding="utf-8") as f: f.write("name_a,name_b\nA,B\n")
        with self.assertRaises(SystemExit):
            ev.main([p])
