import json, os, tempfile, threading, unittest, urllib.request, urllib.error
import store

def start(token, origin=None):
    d = tempfile.mkdtemp(); db = os.path.join(d, "t.db")
    srv = store.serve(db, 0, frozenset(), token, origin)
    srv.timeout = 5
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_port}"

def call(url, method="GET", body=None, token=None):
    req = urllib.request.Request(url, method=method, data=body)
    if token: req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req) as r: return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        with e: return e.code, json.loads(e.read())

class ApiTests(unittest.TestCase):
    def test_token_required(self):
        srv, base = start("s3cret")
        try:
            self.assertEqual(call(base + "/lookup?name=x")[0], 401)
            self.assertEqual(call(base + "/lookup?name=x", token="wrong")[0], 401)
            self.assertEqual(call(base + "/lookup?name=x", token="s3cret")[0], 200)
        finally: srv.shutdown(); srv.server_close()
    def test_no_token_open_for_local_use(self):
        srv, base = start(None)
        try: self.assertEqual(call(base + "/lookup?name=x")[0], 200)
        finally: srv.shutdown(); srv.server_close()
    def test_body_limit(self):
        old = store.MAX_BODY; store.MAX_BODY = 100
        srv, base = start("t")
        try:
            big = b"[" + b" " * 200 + b"]"
            self.assertEqual(call(base + "/add", "POST", big, token="t")[0], 413)
        finally: srv.shutdown(); srv.server_close(); store.MAX_BODY = old
    def test_add_then_lookup(self):
        srv, base = start("t")
        try:
            body = json.dumps([{"id": "1", "name": "Warburg Pincus"}, {"id": "2", "name": "Warburg Pincus LLC"}]).encode()
            self.assertEqual(call(base + "/add", "POST", body, token="t")[0], 200)
            code, res = call(base + "/lookup?name=Warburg%20Pincus%20LLC", token="t")
            self.assertTrue(res["found"]); self.assertEqual(len(res["members"]), 2)
        finally: srv.shutdown(); srv.server_close()

class CorsTests(unittest.TestCase):
    def test_cors_only_for_named_origin(self):
        srv, base = start(None, origin="null")
        try:
            req = urllib.request.Request(base + "/lookup?name=x", headers={"Origin": "null"})
            with urllib.request.urlopen(req) as r:
                self.assertEqual(r.headers["Access-Control-Allow-Origin"], "null")
            pre = urllib.request.Request(base + "/add", method="OPTIONS")
            with urllib.request.urlopen(pre) as r:
                self.assertEqual(r.status, 204)
                self.assertIn("Authorization", r.headers["Access-Control-Allow-Headers"])
        finally: srv.shutdown(); srv.server_close()
    def test_no_cors_without_origin(self):
        srv, base = start(None)
        try:
            with urllib.request.urlopen(base + "/lookup?name=x") as r:
                self.assertIsNone(r.headers.get("Access-Control-Allow-Origin"))
        finally: srv.shutdown(); srv.server_close()

if __name__ == "__main__":
    unittest.main()


class RateLimitTests(unittest.TestCase):
    def test_limiter_blocks_after_limit_and_resets_after_window(self):
        clock = [0.0]
        lim = store.RateLimiter(3, window=60, clock=lambda: clock[0])
        self.assertEqual([True, True, True, False], [lim.allow("a") for _ in range(4)])
        self.assertTrue(lim.allow("b"))            # other clients are not affected
        clock[0] = 61.0
        self.assertTrue(lim.allow("a"))            # new window

    def test_http_returns_429_when_over_limit(self):
        d = tempfile.mkdtemp()
        srv = store.serve(os.path.join(d, "t.db"), 0, frozenset(), None, None, rate_limit=2)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_port}"
        try:
            self.assertEqual(200, call(base + "/lookup?name=x")[0])
            self.assertEqual(200, call(base + "/lookup?name=x")[0])
            self.assertEqual(429, call(base + "/lookup?name=x")[0])
        finally:
            srv.shutdown(); srv.server_close()
