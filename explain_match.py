#!/usr/bin/env python3
"""Explain why two investor names do or do not match.

    python explain_match.py "Warburg Pincus LLC" "Warburg Pincus (华平投资)"

Prints the parts each name was split into (core words, generic words, countries, organisation or
person) and the decision, so a reviewer can see which rule decided the pair.
"""
import sys
import dedupe


def explain(a, b, thr=dedupe.THR_DEFAULT):
    ka, kb = dedupe.Key(a), dedupe.Key(b)
    m = dedupe.match(ka, kb, thr)
    lines = []
    for label, k, raw in (("A", ka, a), ("B", kb, b)):
        lines.append(f"{label}: {raw!r}")
        lines.append(f"   core words    : {list(k.core)}")
        lines.append(f"   generic words : {sorted(k.generic)}")
        lines.append(f"   countries     : {sorted(k.geo)}")
        lines.append(f"   company word  : {'yes' if k.org else 'no (matched as a person name)'}")
    if m is None:
        lines.append("decision: NOT the same investor")
    else:
        conf, why = m
        lines.append(f"decision: same investor (confidence {conf}, {why})")
    return "\n".join(lines), m


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print(__doc__); return 2
    text, _ = explain(argv[0], argv[1])
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
