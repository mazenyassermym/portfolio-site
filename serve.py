#!/usr/bin/env python3
"""
Local preview server with caching disabled, so F5 always shows your latest build.

    python serve.py            (then open http://127.0.0.1:8000)

Serves the `public/` folder. Stop with Ctrl+C (or close the window).
"""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import functools
import sys

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "public"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8000


class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        # fonts load cleanly from any preview origin
        self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    def log_message(self, fmt, *args):
        pass  # quiet console


if __name__ == "__main__":
    handler = functools.partial(Handler, directory=str(PUBLIC))
    httpd = ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    print(f"Preview (no-cache): http://127.0.0.1:{PORT}  serving {PUBLIC}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
