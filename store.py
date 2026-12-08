#!/usr/bin/env python3
"""SQLite store + incremental add + tiny HTTP API for Oddup investors.

  python store.py import input.csv            # build the database (same groups as dedupe.py)
  python store.py add new_names.csv           # add only new rows, old groups stay as they are
  python store.py lookup "Warburg Pincus LLC" # show the group of a name
  python store.py serve --port 8000           # GET /lookup?name=...   POST /add  (JSON list of rows)
  ODDUP_TOKEN=secret python store.py serve    # also require "Authorization: Bearer secret"
"""
import argparse, csv, json, os, sqlite3, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
import dedupe
from dedupe import Key, match, norm, load_rules, initials

THR = dedupe.THR_DEFAULT


def connect(path):
    c = sqlite3.connect(path)
    c.execute("""CREATE TABLE IF NOT EXISTS investors(id TEXT PRIMARY KEY, name TEXT, type TEXT, website TEXT,
                 founded TEXT, norm TEXT, cluster_id TEXT, confidence REAL, reason TEXT)""")
    c.execute("CREATE TABLE IF NOT EXISTS blocks(block TEXT, id TEXT)")
    c.execute("CREATE INDEX IF NOT EXISTS ix_block ON blocks(block)")
    c.execute("CREATE INDEX IF NOT EXISTS ix_cluster ON investors(cluster_id)")
    return c


def row_key(r):
    return Key(r["name"], {"website": r.get("website", ""), "founded": r.get("founded", "")})


def block_keys(k):
    """Same candidate keys as dedupe.run(): prefix, acronym, Chinese alias, website."""
    out = set()
    if k.core:
        out.add(k.core[0][:4])
        if len(k.core) >= 2: out.add("i:" + initials(k.core))
        if len(k.core) == 1 and 3 <= len(k.text) <= 5: out.add("i:" + k.text)
    out |= {"c:" + x for x in k.cjk}
    if k.site: out.add("s:" + k.site)
    return out


def candidates(c, k):
    bks = list(block_keys(k))
    if not bks: return []
    q = ",".join("?" * len(bks))
    return c.execute(f"SELECT DISTINCT i.id,i.cluster_id,i.name,i.website,i.founded FROM investors i "
                     f"JOIN blocks b ON b.id=i.id WHERE b.block IN ({q})", bks).fetchall()


def best_match(c, k, n, never):
    best = None
    for _, cid, name, site, yr in candidates(c, k):
        if frozenset((n, norm(name))) in never: continue
        m = match(k, row_key({"name": name, "website": site, "founded": yr}), THR)
        if m and (best is None or m[0] > best[0]): best = (m[0], m[1], cid)
    return best


def add_one(c, r, never=frozenset()):
    """Join the best-matching existing group, or start a new one. Existing groups are never merged/split."""
    if c.execute("SELECT 1 FROM investors WHERE id=?", (r["id"],)).fetchone():
        return "exists", None
    k = row_key(r); n = norm(r["name"])
    best = best_match(c, k, n, never)
    cid, conf, why = (best[2], best[0], best[1]) if best else (r["id"], None, None)
    c.execute("INSERT INTO investors VALUES(?,?,?,?,?,?,?,?,?)", (r["id"], r["name"], r.get("type", ""),
              r.get("website", ""), r.get("founded", ""), n, cid, conf, why))
    c.executemany("INSERT INTO blocks VALUES(?,?)", [(b, r["id"]) for b in block_keys(k)])
    return ("joined" if best else "new"), cid


def lookup(c, name, never=frozenset()):
    best = best_match(c, row_key({"name": name}), norm(name), never)
    if not best: return {"name": name, "found": False, "members": []}
    mem = [{"id": i, "name": n, "type": t} for i, n, t in c.execute("SELECT id,name,type FROM investors WHERE cluster_id=?", (best[2],))]
    return {"name": name, "found": True, "cluster_id": best[2], "confidence": best[0], "reason": best[1], "members": mem}


def ingest(c, rows, never):
    stat = {"new": 0, "joined": 0, "exists": 0}
    for r in rows:
        s, _ = add_one(c, r, never); stat[s] += 1
    c.commit()
    return stat


MAX_BODY = 10 * 1024 * 1024   # refuse POST bodies above 10 MB


def bulk_import(c, rows, rules, thr=THR):
    """Full import: uses the same run() as dedupe.py, so the groups match a one-shot run exactly.
    Replaces the whole table; use 'add' later for new names only."""
    res = dedupe.run(rows, thr, rules)
    c.execute("DELETE FROM investors"); c.execute("DELETE FROM blocks")
    by_id = {r["id"]: r for r in rows}
    stat = {"new": 0, "joined": 0, "exists": 0}
    for out in res:
        r = by_id[out["id"]]
        k = row_key(r); n = norm(r["name"])
        conf = float(out["confidence"]) if out["confidence"] != "" else None
        why = out["reason"] or None
        c.execute("INSERT OR REPLACE INTO investors VALUES(?,?,?,?,?,?,?,?,?)",
                  (r["id"], r["name"], r.get("type", ""), r.get("website", ""), r.get("founded", ""),
                   n, out["cluster_id"], conf, why))
        c.executemany("INSERT INTO blocks VALUES(?,?)", [(b, r["id"]) for b in block_keys(k)])
        stat["joined" if out["cluster_size"] > 1 and out["root"] else "new"] += 1
    c.commit()
    return stat


class RateLimiter:
    """Fixed-window limit: at most `limit` requests per client per `window` seconds."""

    def __init__(self, limit, window=60.0, clock=None):
        import time
        self.limit, self.window = limit, window
        self.clock = clock or time.monotonic
        self.hits = {}

    def allow(self, client):
        now = self.clock()
        start, count = self.hits.get(client, (now, 0))
        if now - start >= self.window:
            start, count = now, 0
        count += 1
        self.hits[client] = (start, count)
        return count <= self.limit


def serve(db, port, never, token=None, origin=None, rate_limit=120):
    limiter = RateLimiter(rate_limit) if rate_limit else None
    class H(BaseHTTPRequestHandler):
        def end_headers(self):
            # CORS only for the one origin the owner names (e.g. "null" for a file opened from disk)
            if origin:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Vary", "Origin")
            super().end_headers()

        def do_OPTIONS(self):
            self.send_response(204 if origin else 404); self.send_header("Content-Length", "0"); self.end_headers()

        def _rate_ok(self):
            if limiter is None: return True
            return limiter.allow(self.client_address[0])

        def _authorized(self):
            """If a token is set, every request must send 'Authorization: Bearer <token>'."""
            if not token: return True
            import hmac
            got = self.headers.get("Authorization", "")
            return hmac.compare_digest(got, f"Bearer {token}")

        def _send(self, code, obj):
            b = json.dumps(obj, ensure_ascii=False).encode(); self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8"); self.send_header("Content-Length", str(len(b)))
            self.end_headers(); self.wfile.write(b)
        def do_GET(self):
            if not self._rate_ok(): return self._send(429, {"error": "too many requests, slow down"})
            if not self._authorized(): return self._send(401, {"error": "missing or wrong token"})
            u = urlparse(self.path)
            if u.path != "/lookup" or "name" not in parse_qs(u.query): return self._send(400, {"error": "use /lookup?name=..."})
            self._send(200, lookup(connect(db), parse_qs(u.query)["name"][0], never))
        def do_POST(self):
            if not self._rate_ok(): return self._send(429, {"error": "too many requests, slow down"})
            if not self._authorized(): return self._send(401, {"error": "missing or wrong token"})
            if self.path != "/add": return self._send(404, {"error": "use POST /add"})
            try:
                n = int(self.headers.get("Content-Length", 0))
                if n > MAX_BODY: return self._send(413, {"error": "body too large (max 10 MB)"})
                rows = json.loads(self.rfile.read(n))
                assert isinstance(rows, list) and all("id" in r and "name" in r for r in rows)
            except Exception:
                return self._send(400, {"error": "send a JSON list like [{\"id\":\"1\",\"name\":\"...\"}]"})
            self._send(200, ingest(connect(db), rows, never))
    srv = HTTPServer(("127.0.0.1", port), H)
    print(f"API on http://127.0.0.1:{port}  (GET /lookup?name=...  POST /add)"
          + ("  token required" if token else "  no token (local use only)"))
    return srv


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["import", "add", "lookup", "serve", "export"])
    ap.add_argument("arg", nargs="?", help="input CSV for import/add, output file for export"); ap.add_argument("--db", default="oddup.db")
    ap.add_argument("--port", type=int, default=8000); ap.add_argument("--rules", default="rules.json"); ap.add_argument("--acronyms", action="store_true")
    ap.add_argument("--token", help="require 'Authorization: Bearer TOKEN' (or set ODDUP_TOKEN)")
    ap.add_argument("--rate", type=int, default=120, help="max requests per minute per client IP (0 = no limit)")
    ap.add_argument("--origin", help="allow browser pages from this origin, e.g. 'null' for oddup.html opened from disk")
    a = ap.parse_args(); rules = load_rules(a.rules); never = rules[0]; dedupe.ACRONYM_AUTO = a.acronyms; c = connect(a.db)
    if a.cmd == "import":
        with open(a.arg, encoding="utf-8") as f: rows = list(csv.DictReader(f))
        print(bulk_import(c, rows, rules))
    elif a.cmd == "export":
        out = a.arg or "oddup_export.csv"
        rows = c.execute("SELECT id, name, type, website, founded, cluster_id, confidence, reason FROM investors ORDER BY cluster_id, name").fetchall()
        with open(out, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["id", "name", "type", "website", "founded", "cluster_id", "confidence", "reason"])
            w.writerows(rows)
        print(f"{len(rows)} rows -> {out}")
    elif a.cmd == "add":
        with open(a.arg, encoding="utf-8") as f: rows = list(csv.DictReader(f))
        print(ingest(c, rows, never))
    elif a.cmd == "lookup":
        print(json.dumps(lookup(c, a.arg, never), ensure_ascii=False, indent=2))
    else:
        token = a.token or os.environ.get("ODDUP_TOKEN") or None
        serve(a.db, a.port, never, token, a.origin, a.rate).serve_forever()


if __name__ == "__main__":
    main()
