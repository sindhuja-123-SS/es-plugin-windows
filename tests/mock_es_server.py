"""Mock Elasticsearch server for CI: serves saved responses from tests/fixtures."""
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")

ROUTES = {
    "/_nodes/stats": "nodes_stats.json",
    "/_cluster/health": "cluster_health.json",
    "/_stats/store,docs": "stats_store_docs.json",
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parts = urlsplit(self.path)
        path = unquote(parts.path).rstrip("/")
        query = parse_qs(parts.query)

        if path == "/_cat/master":
            wants_json = query.get("format") == ["json"] or "application/json" in self.headers.get("Accept", "")
            name = "cat_master.json" if wants_json else "cat_master.txt"
            content_type = "application/json" if wants_json else "text/plain"
        elif path in ROUTES:
            name, content_type = ROUTES[path], "application/json"
        else:
            self.send_error(404, f"mock has no fixture for {path}")
            return

        with open(os.path.join(FIXTURES, name), "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        sys.stderr.write("[mock-es] " + fmt % args + "\n")


def start(port=0):
    """Start the mock in a background thread. port=0 picks a free port."""
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 9201
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Mock Elasticsearch running on http://127.0.0.1:{port} (Ctrl+C to stop)")
    server.serve_forever()