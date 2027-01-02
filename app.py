#!/usr/bin/env python3
"""UnitBox web server — Python standard library only.

Serves the UnitBox single-page app and its JSON API. Designed to run
on Marcus's Raspberry Pi 3 behind `tailscale serve` (which provides
the HTTPS), so it speaks plain HTTP on a local port.

    python3 app.py [--port 8321] [--host 0.0.0.0]

State (converter_state.json) lives beside this file, in the same
schema the desktop editions use — drop an existing state file in
next to app.py and pins/history/presets carry over unchanged.
"""

import argparse
import json
import mimetypes
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))

import webrun  # noqa: E402

APP_DIR = Path(__file__).resolve().parent
STATIC_DIR = APP_DIR / "static"

STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/sw.js": ("sw.js", "text/javascript; charset=utf-8"),
    "/manifest.webmanifest": ("manifest.webmanifest",
                              "application/manifest+json"),
    "/icon-192.png": ("icon-192.png", "image/png"),
    "/icon-512.png": ("icon-512.png", "image/png"),
    "/apple-touch-icon.png": ("apple-touch-icon.png", "image/png"),
    "/favicon.png": ("icon-192.png", "image/png"),
    "/vendor/echarts.min.js": ("vendor/echarts.min.js",
                               "text/javascript; charset=utf-8"),
    "/vendor/lucide.min.js": ("vendor/lucide.min.js",
                              "text/javascript; charset=utf-8"),
    "/fonts/fonts.css": ("fonts/fonts.css", "text/css; charset=utf-8"),
    "/fonts/space-grotesk.woff2": ("fonts/space-grotesk.woff2",
                                   "font/woff2"),
    "/fonts/jetbrains-mono.woff2": ("fonts/jetbrains-mono.woff2",
                                    "font/woff2"),
}


class Handler(BaseHTTPRequestHandler):
    server_version = "UnitBoxWeb/1.0"
    protocol_version = "HTTP/1.1"

    # -- plumbing ------------------------------------------------------
    def log_message(self, *args):  # keep the journal quiet
        pass

    def _send(self, code, body, content_type, extra=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, code, payload):
        # _json_safe turns non-finite floats into strings, so the
        # strict dump below can never emit the non-standard
        # Infinity/NaN tokens that browser JSON.parse rejects.
        try:
            text = json.dumps(webrun._json_safe(payload),
                              allow_nan=False)
        except (ValueError, TypeError):
            text = json.dumps(webrun._json_safe(payload), default=str)
        self._send(code, text, "application/json")

    def _read_json(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except (TypeError, ValueError):
            length = 0
        if length <= 0:
            return {}
        if length > 1_000_000:
            # Never read an oversized body — and close the connection
            # so the unread bytes cannot desync the next request on
            # this keep-alive connection.
            self.close_connection = True
            return {}
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            return {}

    # -- routes ----------------------------------------------------------
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if path in STATIC_FILES:
            name, content_type = STATIC_FILES[path]
            file_path = STATIC_DIR / name
            try:
                body = file_path.read_bytes()
            except OSError:
                return self._json(404, {"error": "missing static file"})
            extra = {}
            if name in ("index.html", "sw.js"):
                extra["Cache-Control"] = "no-cache"
            return self._send(200, body, content_type, extra)
        if path == "/api/meta":
            return self._json(200, webrun.meta())
        if path == "/api/tool":
            query = parse_qs(parsed.query)
            mode = (query.get("mode") or [""])[0]
            item = (query.get("item") or [""])[0]
            if mode not in webrun.MODE_ITEMS or \
                    item not in webrun.MODE_ITEMS[mode]:
                return self._json(404, {"error": "no such tool"})
            return self._json(200, webrun.tool_spec(mode, item))
        if path == "/api/history":
            with webrun.STATE.lock:
                history = list(reversed(webrun.STATE.history))
            return self._json(200, {"history": history})
        if path == "/api/state":
            with webrun.STATE.lock:
                state = {
                    "pins": list(webrun.STATE.pins),
                    "places": webrun.STATE.places,
                    "fmt_mode": webrun.STATE.fmt_mode,
                }
            return self._json(200, state)
        return self._json(404, {"error": "not found"})

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        # The API only speaks JSON. A cross-origin web page cannot
        # send an application/json POST without a CORS preflight this
        # server never grants, and a mismatched Origin is rejected
        # outright — together these close the drive-by CSRF route
        # (a random page POSTing to the LAN/Tailscale address to wipe
        # history or overwrite the profile).
        content_type = self.headers.get("Content-Type") or ""
        if content_type and not content_type.startswith(
                "application/json"):
            return self._json(415, {"error": "expected application/json"})
        origin = self.headers.get("Origin")
        if origin and urlparse(origin).netloc != self.headers.get("Host"):
            return self._json(403, {"error": "cross-origin request"})
        body = self._read_json()
        if not isinstance(body, dict):
            body = {}
        if path == "/api/run":
            mode, item = body.get("mode"), body.get("item")
            if not isinstance(mode, str) or not isinstance(item, str) \
                    or mode not in webrun.MODE_ITEMS or \
                    item not in webrun.MODE_ITEMS.get(mode, []):
                return self._json(404, {"error": "no such tool"})
            values = body.get("values") or {}
            try:
                result = webrun.run(mode, item, values,
                                    log=body.get("log", True),
                                    save=body.get("save", False))
            except Exception as exc:  # never 500 on a bad combination
                return self._json(200, {"ok": False, "headline": None,
                                        "unit": "", "rows": [],
                                        "note": f"Error: {exc}",
                                        "chart": None})
            return self._json(200, result)
        if path == "/api/pin":
            key = body.get("key")
            if not isinstance(key, str):
                key = ""
            mode, _, item = key.partition(":")
            if mode not in webrun.MODE_ITEMS or \
                    item not in webrun.MODE_ITEMS.get(mode, []):
                return self._json(404, {"error": "no such tool"})
            webrun.STATE.set_pin(key, bool(body.get("pinned")))
            return self._json(200, {"pins": webrun.STATE.pins})
        if path == "/api/settings":
            with webrun.STATE.lock:
                places = body.get("places")
                if type(places) is int and 0 <= places <= 8:
                    webrun.STATE.data["places"] = places
                fmt_mode = body.get("fmt_mode")
                if fmt_mode in ("fixed", "sci", "si"):
                    webrun.STATE.data["fmt_mode"] = fmt_mode
                webrun.STATE.save()
            return self._json(200, {"places": webrun.STATE.places,
                                    "fmt_mode": webrun.STATE.fmt_mode})
        if path == "/api/rates/refresh":
            webrun.fetch_rates_async()
            return self._json(200, {"refreshing": True})
        if path == "/api/history/clear":
            webrun.STATE.clear_history()
            return self._json(200, {"history": []})
        if path == "/api/history/delete":
            removed = webrun.STATE.delete_history_entry(
                body.get("ts"), body.get("mode") or "",
                body.get("item") or "", body.get("summary"))
            return self._json(200, {"removed": removed})
        if path == "/api/profile":
            profile = webrun.STATE.set_profile(body.get("profile") or {})
            return self._json(200, {"profile": profile})
        if path == "/api/places/remove":
            name = body.get("name")
            removed = webrun.STATE.remove_context(
                name if isinstance(name, str) else "")
            return self._json(200, {
                "removed": removed,
                "contexts": sorted(webrun.STATE.contexts),
                "context": webrun.STATE.data.get("context") or "",
            })
        return self._json(404, {"error": "not found"})

    do_HEAD = do_GET


def main():
    parser = argparse.ArgumentParser(description="UnitBox web server")
    parser.add_argument("--port", type=int,
                        default=int(os.environ.get("UNITBOX_PORT", 8321)))
    parser.add_argument("--host", default="0.0.0.0")
    args = parser.parse_args()
    if webrun.rates_stale():
        webrun.fetch_rates_async()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"UnitBox web on http://{args.host}:{args.port} "
          f"(state: {webrun.unitbox_state.STATE_PATH})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
