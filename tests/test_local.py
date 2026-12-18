import json
import sys
import threading
import urllib.request
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from backend.local import Handler

Handler.log_message = lambda *a: None
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory="."))
threading.Thread(target=server.serve_forever, daemon=True).start()


def post(content_type):
    body = json.dumps({"action": "new", "cards": ["trader", "liar", "fortress"]}).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{server.server_port}/", body, {"content-type": content_type})
    try:
        return urllib.request.urlopen(req, timeout=5).status
    except urllib.error.HTTPError as e:
        return e.code


assert post("application/json; charset=utf-8") == 200
assert post("text/plain;charset=application/json") == 415
server.shutdown()
print("ok")
