from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen
import json
import re
import sys


ROOT = Path(__file__).resolve().parent
COUNTRY_RE = re.compile(r"^[a-z]{2}$|^xk$")


class WorldHitHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_cors_headers()
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/chart":
            self.handle_chart(parsed)
            return
        if parsed.path == "/api/preview":
            self.handle_preview(parsed)
            return
        super().do_GET()

    def handle_chart(self, parsed):
        query = parse_qs(parsed.query)
        country = query.get("country", [""])[0].lower()
        if not COUNTRY_RE.match(country):
            self.send_json({"error": "Invalid country"}, status=400)
            return

        url = f"https://rss.applemarketingtools.com/api/v2/{country}/music/most-played/1/songs.json"
        self.proxy_json(url)

    def handle_preview(self, parsed):
        query = parse_qs(parsed.query)
        term = query.get("term", [""])[0].strip()
        country = query.get("country", [""])[0].lower()
        if not term or not COUNTRY_RE.match(country):
            self.send_json({"error": "Invalid preview query"}, status=400)
            return

        params = urlencode({
            "term": term,
            "country": country,
            "entity": "song",
            "limit": "5",
        })
        self.proxy_json(f"https://itunes.apple.com/search?{params}")

    def proxy_json(self, url):
        request = Request(url, headers={
            "Accept": "application/json",
            "User-Agent": "Wereldhitkaart/1.0",
        })
        try:
            with urlopen(request, timeout=14) as response:
                payload = response.read()
                status = response.status
        except HTTPError as error:
            self.send_json({"error": "Feed niet beschikbaar"}, status=error.code)
            return
        except URLError as error:
            self.send_json({"error": str(error.reason)}, status=502)
            return
        except TimeoutError:
            self.send_json({"error": "Upstream timeout"}, status=504)
            return

        self.send_response(status)
        self.send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "public, max-age=300")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def send_json(self, payload, status=200):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 4191
    server = ThreadingHTTPServer(("127.0.0.1", port), WorldHitHandler)
    print(f"Wereldhitkaart draait op http://127.0.0.1:{port}/", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
