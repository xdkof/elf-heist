"""python -m backend.local : the Lambda handler on http://127.0.0.1:8000, also serves frontend/."""
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from backend.handler import lambda_handler


class Handler(SimpleHTTPRequestHandler):
    def do_POST(self):
        # a JSON content type forces a preflight, so other websites cannot post here
        if self.headers.get_content_type() != "application/json":
            return self.send_error(415)
        size = min(int(self.headers.get("content-length") or 0), 10_000)
        out = lambda_handler({"body": self.rfile.read(size).decode(errors="replace")}, None)
        data = out["body"].encode()
        self.send_response(out["statusCode"])
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


ThreadingHTTPServer.allow_reuse_address = True

if __name__ == "__main__":
    root = Path(__file__).parent.parent / "frontend"
    root.mkdir(exist_ok=True)
    print("http://127.0.0.1:8000")
    ThreadingHTTPServer(("127.0.0.1", 8000), functools.partial(Handler, directory=root)).serve_forever()
