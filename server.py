#!/usr/bin/env python3
"""
Minimal zero-dependency sync server for CosmeticsMod 5.3.
Run anywhere with:  python3 server.py
Supports Railway / Render / VPS / local LAN (reads PORT env var, default 8787).
"""
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

TTL_SECONDS = 120.0
STORE = {}  # uuid -> (wing, cloak, color, updated_at)
LOCK = threading.Lock()


def prune():
    now = time.time()
    dead = [k for k, v in STORE.items() if now - v[3] > TTL_SECONDS]
    for k in dead:
        STORE.pop(k, None)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return  # quiet

    def _send(self, code, body, ctype="text/plain; charset=utf-8"):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            self._send(200, "ok")
            return
        if parsed.path == "/api/players":
            qs = parse_qs(parsed.query)
            raw = qs.get("uuids", [""])[0]
            lines = []
            with LOCK:
                prune()
                for uid in raw.split(","):
                    uid = uid.strip()
                    if not uid:
                        continue
                    rec = STORE.get(uid)
                    if rec:
                        lines.append(f"{uid}|{rec[0]}|{rec[1]}|{rec[2]}")
            self._send(200, "\n".join(lines))
            return
        self._send(404, "not found")

    def do_POST(self):
        if self.path != "/api/update":
            self._send(404, "not found")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            uid = str(payload.get("uuid", "")).strip()
            if not uid or len(uid) > 64:
                self._send(400, "bad uuid")
                return
            wing = str(payload.get("wing", "")).strip()[:64]
            cloak = str(payload.get("cloak", "")).strip()[:64]
            color = str(payload.get("color", "BLACK")).strip()[:32]
            with LOCK:
                if not wing and not cloak:
                    STORE.pop(uid, None)
                else:
                    STORE[uid] = (wing, cloak, color, time.time())
            self._send(200, "ok")
        except Exception:
            self._send(400, "bad json")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8787"))
    print(f"CosmeticsMod sync server listening on http://0.0.0.0:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
