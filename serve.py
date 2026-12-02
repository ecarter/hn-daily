"""Serve the digest pages read-only on all interfaces (LAN and tailnet): python serve.py."""

import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from hn_daily import config

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def list_directory(self, path):
        self.send_error(404)

    def end_headers(self):
        # Pages are re-rendered in place; make browsers revalidate instead of showing a stale copy.
        if not self.path.split("?")[0].endswith(".jpg"):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()


if __name__ == "__main__":
    port = config.load()["port"]
    SITE.mkdir(exist_ok=True)
    handler = functools.partial(Quiet, directory=str(SITE))
    print(f"serving {SITE} on :{port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), handler).serve_forever()
