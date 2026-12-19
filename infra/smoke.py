"""python infra/smoke.py [url] : play one whole game against a running API."""
import json
import sys
import urllib.request

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/"


def call(**body):
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"content-type": "application/json"})
    if ".lambda-url." in URL:
        from signed import request
        req = request(URL, req.data)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


made = call(action="new", cards=["trader", "liar", "fortress"])
auth = {"game_id": made["game_id"], "token": made["tokens"]["Mia"]}
for _ in range(3):
    view = call(action="turn", **auth)
    for card in view["cards"]:
        view = call(action="tap", trade_id=card["trade_id"], approve=True, **auth)
view = call(action="guess", guesses={"Kabir": "mug", "Zoya": "candle"}, **auth)
for h in view["history"]:
    print(h["player"], h["move"], h["result"], h["line"])
assert view["phase"] == "reveal", view["phase"]
assert any(h["line"] != "..." for h in view["history"]), "every model call failed"
print("ok", view["reveal"]["rubber_stamp"])
