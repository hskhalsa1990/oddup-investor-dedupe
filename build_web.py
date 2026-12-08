#!/usr/bin/env python3
"""Copy the matching word lists and threshold from dedupe.py into oddup.html.

Run after changing dedupe.py:  python build_web.py
Then `python -m unittest test_parity` checks the browser matcher against Python.
"""
import json, os, re
import dedupe

HERE = os.path.dirname(os.path.abspath(__file__))
HTML = os.path.join(HERE, "oddup.html")


def js_set(name, items):
    return f"const {name}=new Set({json.dumps(sorted(items), ensure_ascii=False)});"


def build(path=HTML):
    s = open(path, encoding="utf-8").read()
    repl = {
        "LEGAL": js_set("LEGAL", dedupe.LEGAL),
        "GENERIC": js_set("GENERIC", dedupe.GENERIC),
        "WEAK": js_set("WEAK", dedupe.WEAK),
        "ORGW": js_set("ORGW", dedupe.ORG_WORDS),
        "GEO": js_set("GEO", dedupe.GEO),
    }
    for name, line in repl.items():
        s, n = re.subn(rf"^const {name}=new Set\(.*\);$", line.replace("\\", "\\\\"), s, count=1, flags=re.M)
        assert n == 1, f"could not find {name} in {path}"
    s, n = re.subn(r"^const THR=[0-9.]+;$", f"const THR={dedupe.THR_DEFAULT};", s, count=1, flags=re.M)
    assert n == 1, "could not find THR"
    open(path, "w", encoding="utf-8").write(s)


if __name__ == "__main__":
    build()
    print("oddup.html updated from dedupe.py")
