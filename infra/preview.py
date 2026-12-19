"""Serve frontend/ locally and forward game actions to an IAM-protected Function URL."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import sys
from urllib.error import HTTPError
from urllib.request import urlopen

from signed import request


class Preview(SimpleHTTPRequestHandler):
    def do_POST(self):
        if self.headers.get("Host") != "127.0.0.1:8000" or self.headers.get("Origin") != "http://127.0.0.1:8000":
            return self.send_error(403)
        if self.headers.get_content_type() != "application/json":
            return self.send_error(415)
        size = int(self.headers.get("Content-Length", 0))
        if not 0 < size <= 10000:
            return self.send_error(400)
        try:
            response = urlopen(request(sys.argv[1], self.rfile.read(size)), timeout=35)
        except HTTPError as error:
            response = error
        with response:
            self.send_response(response.status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(response.read())


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python infra/preview.py <Function URL>")
    print("Open http://127.0.0.1:8000/")
    ThreadingHTTPServer(("127.0.0.1", 8000), partial(Preview, directory="frontend")).serve_forever()
