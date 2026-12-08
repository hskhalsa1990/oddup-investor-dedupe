#!/usr/bin/env python3
"""Oddup Investors v2 - group duplicate / variant investor names.

Offline, stdlib only. No API key, no network calls.
Usage: python dedupe.py input.csv -o cleaned.csv [--threshold 0.90] [--report report.md]
"""
import sys
import argparse, csv, re, unicodedata
from collections import defaultdict, Counter
from difflib import SequenceMatcher
from countryinfo import LIST_OF_COUNTRIES

def _lev_ratio_py(a, b):
    """1 - edit_distance / max_len. Same formula as the web app (oddup.html lev())."""
    m, n = len(a), len(b)
    if m == 0 and n == 0: return 1.0
    p = list(range(n + 1))
    for i in range(1, m + 1):
        c = [i] + [0] * n
        for j in range(1, n + 1):
            c[j] = min(p[j] + 1, c[j - 1] + 1, p[j - 1] + (a[i - 1] != b[j - 1]))
        p = c
    return 1 - p[n] / max(m, n)


try:                                            # fast path for big files: pip install rapidfuzz
    from rapidfuzz.distance import Levenshtein as _L
    def ratio(a, b): return _L.normalized_similarity(a, b)   # same metric as the pure-Python fallback
except ImportError:                             # stdlib fallback
    ratio = _lev_ratio_py

LEGAL = {"inc", "ltd", "llc", "llp", "lp", "pte", "pvt", "private", "limited", "corp",
         "corporation", "co", "company", "gmbh", "ag", "sa", "bv", "plc", "the", "and", "of",
         # legal suffixes in other languages (ambiguous ones like "as", "ab", "sl" are left out)
         "ооо", "оао", "зао", "sarl", "sas", "srl", "spa", "sdn", "bhd", "pty", "nv", "oy", "kk"}
GENERIC = {"capital", "ventures", "venture", "vc", "fund", "funds", "partners", "group",
           "holdings", "holding", "investment", "investments", "investors", "management",
           "asset", "assets", "angel", "angels", "network", "labs", "lab", "global",
           "international", "equity", "growth", "seed", "accelerator", "incubator",
           "advisors", "advisory", "financial", "securities", "trust", "enterprises",
           # the same generic words in other languages (matched as whole words)
           "капитал", "инвестиции", "фонд", "венчурс", "kapital", "beteiligungen", "beteiligung",
           "inversiones", "fondo", "investimentos", "fundo", "キャピタル", "ベンチャーズ", "ファンド",
           "パートナーズ", "캐피탈", "벤처스", "파트너스", "인베스트먼트", "कैपिटल", "वेंचर्स", "फंड"}
WEAK = {"partners", "group", "management", "ventures", "venture", "capital", "investment", "investments", "vc", "fund", "funds", "holdings", "holding"}
ORG_WORDS = GENERIC | {"university", "bank", "foundation", "insurance", "media", "sports",
                       "music", "pharmaceutical", "tank", "mobile", "startups", "technology"}
GEO = {c["name"].lower() for c in LIST_OF_COUNTRIES} | {c["continent"].lower() for c in LIST_OF_COUNTRIES} | {
    "beijing", "shanghai", "shenzhen", "hangzhou", "guangzhou", "suzhou", "zhuhai", "nanjing",
    "hong", "kong", "singapore", "india", "china", "asia", "europe", "america", "silicon", "valley"}


def ascii_fold(s):
    """Decompose, then drop accent marks only after Latin letters (é -> e).
    Marks in other scripts (Hindi vowel signs, Japanese dakuten) are kept, so those names stay whole."""
    out = []
    for ch in unicodedata.normalize("NFKD", s):
        if unicodedata.category(ch) == "Mn" and out and ord(out[-1]) < 0x250:
            continue
        out.append(ch)
    return "".join(out)


def primary_segment(name):
    """Drop bracketed alt names (e.g. Chinese) and keep the first of 'A / B'."""
    name = re.sub(r"[\(\[（].*?[\)\]）]", " ", name)
    return name.split("/")[0]


def tokens(name):
    s = ascii_fold(primary_segment(name)).lower().replace("&", " and ")
    s = "".join(ch if unicodedata.category(ch)[0] in "LNM" or ch.isspace() else " " for ch in s.replace(".", ""))
    return [t for t in s.split() if t not in LEGAL]


def is_org(toks):
    return any(t in ORG_WORDS or t in GEO for t in toks)


_C = "\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af"
CJK = re.compile(f"[{_C}][{_C}\\-·]+")      # whole alias; a hyphenated compound stays one alias
THR_DEFAULT = 0.90                           # used by the CLI and the web app
ACRONYM_AUTO = False                          # off: acronym pairs go to review_pairs.csv (too many false hits)


def norm(name):
    return " ".join(tokens(name))


class Key:
    __slots__ = ("core", "geo", "generic", "org", "text", "cjk", "alltok", "site", "year")

    def __init__(self, name, row=None):
        row = row or {}
        site = (row.get("website") or row.get("url") or "").lower().strip()
        self.site = re.sub(r"^(https?://)?(www\.)?|/.*$", "", site) or None
        self.year = (row.get("founded") or row.get("founded_year") or row.get("year") or "").strip() or None
        # Chinese/Japanese/Korean names (usually in brackets) are kept as aliases, not thrown away
        # aliases come from brackets only: "Sequoia (红杉资本)". Un-bracketed katakana/kanji is part of the name.
        bracketed = " ".join(re.findall(r"[\(\[（][^\)\]）]*[\)\]）]", name))
        self.cjk = {c for c in CJK.findall(bracketed) if len(c) >= 3}
        t = tokens(name)
        self.alltok = t
        self.org = is_org(t)
        if not self.org:                       # person: ignore middle initials
            t = [x for x in t if len(x) > 1] or t
        self.geo = frozenset(x for x in t if x in GEO)
        self.generic = frozenset(x for x in t if x in GENERIC)
        self.core = tuple(x for x in t if x not in GEO and x not in GENERIC) or tuple(t)
        self.text = " ".join(self.core)


def initials(toks):
    return "".join(x[0] for x in toks)


def acro(a, b):
    """True if one name looks like the initials of the other ("KKR" / "Kohlberg Kravis Roberts")."""
    for x, y in ((a, b), (b, a)):
        if len(x.core) == 1 and 3 <= len(x.text) <= 5 and len(y.core) >= 2 \
                and x.text not in y.alltok and x.text == initials(y.core):
            return True
    return False


def _shared(x, y):
    """Number of characters two strings have in common (multiset intersection)."""
    cx, cy = {}, {}
    for ch in x: cx[ch] = cx.get(ch, 0) + 1
    n = 0
    for ch in y:
        if cx.get(ch, 0) > 0:
            cx[ch] -= 1; n += 1
    return n


def match(a, b, thr):
    """Return (confidence 0-1, reason) if a and b are the same investor, else None."""
    if a.cjk & b.cjk:
        return 0.97, "ਇੱਕੋ ਚੀਨੀ/ਏਸ਼ੀਆਈ ਨਾਂ"
    if a.site and a.site == b.site:
        return 0.98, "ਇੱਕੋ ਵੈੱਬਸਾਈਟ"
    if a.year and b.year and a.year != b.year:     # different founding year: different company
        return None
    if a.geo != b.geo:
        return None
    # acronym: "IDG" vs "I D G Capital", "YC" vs "Y Combinator"
    if ACRONYM_AUTO and acro(a, b):
        return 0.80, "ਸੰਖੇਪ ਨਾਂ (ਪਹਿਲੇ ਅੱਖਰ)"
    if a.org != b.org:
        return None
    if a.generic != b.generic:                  # "Legend Holdings" != "Legend Capital"
        diff = a.generic ^ b.generic
        sub = a.generic <= b.generic or b.generic <= a.generic
        if not (sub and diff <= WEAK):
            return None
    if a.core == b.core:
        return (1.0, "ਇੱਕੋ ਮੁੱਖ ਨਾਂ") if a.generic == b.generic else (0.93, "ਇੱਕੋ ਮੁੱਖ ਨਾਂ, ਵਾਧੂ ਸ਼ਬਦ ਵੱਖਰਾ")
    if not a.org:                               # persons: first+last must match
        if a.core[0] == b.core[0] and a.core[-1] == b.core[-1] and 1 < len(a.core) <= 3 and 1 < len(b.core) <= 3:
            return 0.9, "ਵਿਚਕਾਰਲਾ ਸ਼ਬਦ/ਅੱਖਰ ਵੱਖਰਾ"
        return None
    if len(a.text) < 6 or len(b.text) < 6:
        return None
    if set(a.core) == set(b.core):
        return 0.95, "ਸ਼ਬਦਾਂ ਦਾ ਕ੍ਰਮ ਵੱਖਰਾ"
    la, lb = len(a.text), len(b.text)
    if min(la, lb) / max(la, lb) < thr:          # edit similarity can't exceed min/max length: skip the costly check
        return None
    # edit distance is at least (longer length - shared characters), so similarity <= shared / longer
    if _shared(a.text, b.text) / max(la, lb) < thr:
        return None
    r = ratio(a.text, b.text)
    return (round(r, 2), "ਸਪੈਲਿੰਗ ਦੀ ਗਲਤੀ") if r >= thr else None


def same(a, b, thr):
    return match(a, b, thr) is not None


class UnionFind:
    def __init__(self, n): self.p = list(range(n))
    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]; x = self.p[x]
        return x
    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb: self.p[max(ra, rb)] = min(ra, rb)


def load_rules(path):
    import json, os
    if not path or not os.path.exists(path):
        return set(), []
    d = json.load(open(path, encoding="utf-8"))
    never = {frozenset((norm(x), norm(y))) for x, y in d.get("never_merge", [])}
    always = [(norm(x), norm(y)) for x, y in d.get("always_merge", [])]
    return never, always


def run(rows, thr, rules=None):
    never, always = rules or (set(), [])
    keys = [Key(r["name"], r) for r in rows]
    names = [norm(r["name"]) for r in rows]
    blocks = defaultdict(list)
    for i, k in enumerate(keys):
        if k.core: blocks[(k.core[0][:4])].append(i)
        if len(k.core) >= 2: blocks["i:" + initials(k.core)].append(i)          # acronym candidates
        if len(k.core) == 1 and 3 <= len(k.text) <= 5: blocks["i:" + k.text].append(i)
        for c in k.cjk: blocks["c:" + c].append(i)                              # shared Chinese alias
        if k.site: blocks["s:" + k.site].append(i)                              # shared website
    for k, ix in list(blocks.items()):           # split huge blocks so million-row files stay fast
        if len(ix) > 2000:
            del blocks[k]
            for i in ix: blocks[(k, keys[i].core[0][:7])].append(i)
    uf = UnionFind(len(rows))
    edges = []                                   # (i, j, confidence, reason)
    for idx in blocks.values():
        for x, i in enumerate(idx):
            for j in idx[x + 1:]:
                if frozenset((names[i], names[j])) in never:
                    continue
                m = match(keys[i], keys[j], thr)
                if m:
                    uf.union(i, j); edges.append((i, j, m[0], m[1]))
    where = defaultdict(list)
    for i, n in enumerate(names): where[n].append(i)
    for x, y in always:                         # rules file: always merge
        for i in where.get(x, []):
            for j in where.get(y, []):
                uf.union(i, j); edges.append((i, j, 1.0, "ਤੁਹਾਡਾ ਨਿਯਮ (rules.json)"))
    groups = defaultdict(list)
    for i in range(len(rows)):
        groups[uf.find(i)].append(i)
    why = {}                                     # strongest reason per member
    for i, j, c, r in edges:
        for m in (i, j):
            if m not in why or c > why[m][0]: why[m] = (c, r)
    cmin = {}
    for i, j, c, r in edges:
        root = uf.find(i); cmin[root] = min(cmin.get(root, 1.0), c)
    out = []
    for root, members in groups.items():
        best = min(members, key=lambda i: (rows[i].get("type") != "crunchbase", len(rows[i]["name"]), i))
        for i in members:
            multi = len(members) > 1
            out.append({"id": rows[i]["id"], "name": rows[i]["name"], "type": rows[i].get("type", ""),
                        "root": "" if i == best else rows[best]["name"],
                        "cluster_id": rows[best]["id"], "cluster_size": len(members),
                        "kind": "organization" if keys[i].org else "person",
                        "confidence": cmin.get(root, "") if multi else "",
                        "reason": ("ਮੁੱਖ ਨਾਂ" if i == best else why.get(i, ("", ""))[1]) if multi else ""})
    order = {r["id"]: n for n, r in enumerate(rows)}
    return sorted(out, key=lambda r: order[r["id"]])


def near_misses(rows, lo=0.80, thr=THR_DEFAULT):
    """Pairs that were NOT merged but look similar (typos, acronyms): for manual review."""
    keys = [Key(r["name"], r) for r in rows]
    blocks = defaultdict(list)
    for i, k in enumerate(keys):
        if k.core: blocks[k.core[0][:3]].append(i)
        if len(k.core) >= 2: blocks["i:" + initials(k.core)].append(i)
        if len(k.core) == 1 and 3 <= len(k.text) <= 5: blocks["i:" + k.text].append(i)
    out, seen = [], set()
    for idx in blocks.values():
        for x, i in enumerate(idx):
            for j in idx[x + 1:]:
                if (i, j) in seen: continue
                seen.add((i, j)); a, b = keys[i], keys[j]
                if match(a, b, thr): continue
                if acro(a, b):
                    out.append((0.8, rows[i]["id"], rows[i]["name"], rows[j]["id"], rows[j]["name"], "acronym")); continue
                if a.core == b.core and a.geo == b.geo and a.org != b.org:
                    # "Benchmark" vs "Benchmark Capital": same name, but only one is written as a company. Not merged
                    # (it may be a corporate arm or a different firm), so a person must decide.
                    out.append((0.85, rows[i]["id"], rows[i]["name"], rows[j]["id"], rows[j]["name"], "same name, one without a company word")); continue
                if a.org == b.org and a.geo == b.geo and len(a.text) >= 6 and len(b.text) >= 6:
                    r = ratio(a.text, b.text)
                    if r >= lo:
                        out.append((round(r, 3), rows[i]["id"], rows[i]["name"], rows[j]["id"], rows[j]["name"], "similar"))
    return sorted(out, reverse=True)


def bars(title, items):
    items = [(k, v) for k, v in items if v]
    top = max([v for _, v in items] or [1])
    rows = "".join(f'<div class="r"><span>{k}</span><i style="width:{100*v/top:.0f}%"></i><b>{v}</b></div>' for k, v in items)
    return f"<h2>{title}</h2>{rows or '<p>ਕੋਈ ਡੇਟਾ ਨਹੀਂ</p>'}"


def html_report(res, rows, path):  # path: where to write the HTML report
    from html import escape as e
    by = defaultdict(list)
    for r in res: by[r["cluster_id"]].append(r)
    multi = [m for m in by.values() if len(m) > 1]
    reasons = Counter(r["reason"] for r in res if r["reason"] and r["root"])
    kinds = Counter(m[0]["kind"] for m in multi)
    srcs = Counter(r["type"] or "?" for m in multi for r in m if r["root"])
    geos = Counter(g for m in multi for g in Key(m[0]["name"]).geo)
    sizes = sorted(multi, key=len, reverse=True)[:10]
    conf = Counter("0.95-1" if float(m[0]["confidence"] or 0) >= .95 else "0.85-0.95" if float(m[0]["confidence"] or 0) >= .85 else "<0.85" for m in multi)
    body = (bars("ਮਿਲਾਨ ਦੇ ਕਾਰਨ", [(e(k), v) for k, v in reasons.most_common()]) + bars("ਭਰੋਸੇ ਦਾ ਪੱਧਰ (ਗਰੁੱਪ)", list(conf.items()))
            + bars("ਡੁਪਲੀਕੇਟ: ਵਿਅਕਤੀ ਬਨਾਮ ਸੰਸਥਾ", list(kinds.items())) + bars("ਡੁਪਲੀਕੇਟ ਕਿਸ ਸਰੋਤ ਤੋਂ", srcs.most_common(6))
            + bars("ਡੁਪਲੀਕੇਟ: ਦੇਸ਼/ਸ਼ਹਿਰ ਵਾਲੇ ਨਾਂ", geos.most_common(10)) + bars("ਸਭ ਤੋਂ ਵੱਡੇ ਗਰੁੱਪ", [(e(m[0]["name"].strip()), len(m)) for m in sizes]))
    open(path, "w", encoding="utf-8").write(f"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Dedup report</title><style>body{{font:16px system-ui;max-width:720px;margin:auto;padding:16px;color:#14213d}}
.r{{display:grid;grid-template-columns:200px 1fr 40px;gap:8px;align-items:center;margin:3px 0}}.r i{{height:10px;background:#3a4fd7;border-radius:3px}}
.r span{{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}b{{text-align:right}}</style>
<h1>{len(rows)} ਨਾਂ, {len(by)} ਵੱਖਰੇ ਨਿਵੇਸ਼ਕ</h1>{body}""")


PLACEHOLDERS = {"n/a", "na", "none", "null", "unknown", "individual", "private", "-", "--", "tbd", "test", "?"}


def is_placeholder(name):
    """True for empty names and common stand-ins that are not investor names."""
    t = (name or "").strip().lower().strip(".")
    return t == "" or t in PLACEHOLDERS


def summary_dict(rows, res, review_pairs, top=20):
    """Counts and the largest groups, in a form scripts and dashboards can read."""
    by = defaultdict(list); size = {}
    for r in res:
        by[r["cluster_id"]].append(r["name"]); size[r["cluster_id"]] = int(r["cluster_size"])
    multi = sorted((c for c in size if size[c] > 1), key=lambda c: (-size[c], c))
    groups = []
    for c in multi[:top]:
        best = next((r["name"] for r in res if r["cluster_id"] == c and r["root"] == ""), by[c][0])
        confs = [float(r["confidence"]) for r in res if r["cluster_id"] == c and r["confidence"] not in ("", None)]
        groups.append({"canonical_name": best.strip(), "members": [n.strip() for n in by[c]],
                       "size": size[c], "confidence": round(min(confs), 4) if confs else None})
    return {
        "input_rows": len(rows),
        "unique_investors": len(size),
        "merged_names": len(rows) - len(size),
        "groups_with_duplicates": len(multi),
        "largest_group": max(size.values()) if size else 0,
        "review_pairs": len(review_pairs),
        "largest_groups": groups,
    }


def write_json_summary(path, rows, res, review_pairs, top=20):
    import json
    with open(path, "w", encoding="utf-8") as f:
        json.dump(summary_dict(rows, res, review_pairs, top), f, ensure_ascii=False, indent=2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input"); ap.add_argument("-o", "--output", default="cleaned.csv")
    ap.add_argument("--threshold", type=float, default=THR_DEFAULT)
    ap.add_argument("--report", default="report.md")
    ap.add_argument("--acronyms", action="store_true", help="merge acronym pairs automatically (risky: SMC, SSI, RRE...)")
    ap.add_argument("--rules", default="rules.json", help="JSON with always_merge / never_merge pairs")
    ap.add_argument("--review", default="review_pairs.csv", help="where to write borderline pairs")
    ap.add_argument("--html", default="report.html", help="where to write the HTML report")
    ap.add_argument("--json-summary", help="write run statistics and the largest groups as JSON")
    ap.add_argument("--keep-placeholders", action="store_true", help="treat placeholder names like any other name")
    ap.add_argument("--no-extra-columns", action="store_true", help="write only the standard output columns")
    ap.add_argument("--top", type=int, default=20, help="how many largest groups to list in --json-summary")
    a = ap.parse_args()
    global ACRONYM_AUTO
    ACRONYM_AUTO = a.acronyms
    with open(a.input, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    missing = [c for c in ("id", "name") if rows and c not in rows[0]]
    if missing or not rows:
        sys.exit(f"error: input CSV needs the columns 'id' and 'name' (found: {list(rows[0]) if rows else 'no rows'})")
    # placeholders ("N/A", "Unknown", "Individual"...) are not investors: each row stays on its own
    ph_rows = [r for r in rows if is_placeholder(r.get("name", ""))] if not a.keep_placeholders else []
    real_rows = [r for r in rows if r not in ph_rows] if ph_rows else rows
    res = run(real_rows, a.threshold, load_rules(a.rules)) if real_rows else []
    for r in ph_rows:
        res.append({"id": r["id"], "name": r["name"], "type": r.get("type", ""), "root": "",
                    "cluster_id": r["id"], "cluster_size": 1, "kind": "placeholder", "confidence": "",
                    "reason": "placeholder name, not merged"})
    if ph_rows:
        print(f"{len(ph_rows)} placeholder names kept as separate rows (use --keep-placeholders to merge them)")
    # keep the input's other columns (source, date, country...) so results join back to the original file
    base = list(res[0])
    extra = [c for c in (rows[0].keys() if rows else []) if c not in base]
    by_id = {r["id"]: r for r in rows}
    if extra and not a.no_extra_columns:
        for out in res:
            src = by_id.get(out["id"], {})
            for c in extra: out[c] = src.get(c, "")
    fields = base + ([] if a.no_extra_columns else extra)
    with open(a.output, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(res)
    nm = near_misses(rows, thr=a.threshold)
    with open(a.review, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["similarity", "id_a", "name_a", "id_b", "name_b", "why"]); w.writerows(nm)
    sizes = Counter(r["cluster_id"] for r in res)
    multi = {c: n for c, n in sizes.items() if n > 1}
    with open(a.report, "w", encoding="utf-8") as f:
        f.write(f"# Dedup report\n\n- Input rows: {len(rows)}\n- Unique investors: {len(sizes)}\n"
                f"- Duplicates merged: {len(rows) - len(sizes)}\n- Clusters with >1 name: {len(multi)}\n\n## Largest clusters\n\n")
        by = defaultdict(list)
        for r in res: by[r["cluster_id"]].append(r["name"])
        for c, n in sorted(multi.items(), key=lambda x: -x[1])[:30]:
            f.write(f"- ({n}) " + " | ".join(by[c]) + "\n")
    html_report(res, rows, a.html)
    print(f"{len(nm)} borderline pairs -> {a.review}")
    print(f"{len(rows)} rows -> {len(sizes)} unique investors ({len(rows)-len(sizes)} merged). See {a.report}")
    if a.json_summary:
        write_json_summary(a.json_summary, rows, res, nm, a.top)
        print(f"summary -> {a.json_summary}")


if __name__ == "__main__":
    main()
