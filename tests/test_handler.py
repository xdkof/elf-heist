import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from agents import elves
from backend import handler
from shared.schemas import Move

assert not elves.MODEL, "unset MODEL: this test uses scripted moves"
# everyone offers Kabir (Kabir offers Mia), so there is always a card for Mia
handler.scripted_move = lambda me, players, turn, rng: Move(
    move="offer_trade", target="Mia" if me.name == "Kabir" else "Kabir", tier=turn, line="swap")
handler.BOT_APPROVE = 1.0


def call(status=200, **body):
    out = handler.lambda_handler({"body": json.dumps(body)}, None)
    assert out["statusCode"] == status, out["body"]
    return json.loads(out["body"])


call(400, action="new", cards=["trader", "liar"])
call(400, action="new", cards=["trader", "liar", {}])
call(400, action="state", game_id="nope", token="x")
made = call(action="new", cards=["trader", "liar", "fortress"])
auth = {"game_id": made["game_id"], "token": made["tokens"]["Mia"]}
call(400, action="state", game_id=made["game_id"], token="wrong")

v = call(action="turn", **auth)
assert v["waiting"] and len(v["cards"]) >= 1 and "reveal" not in v
assert '"real"' not in json.dumps(v) and "score" not in json.dumps(v)
call(400, action="turn", **auth)  # a card is still open
for card in v["cards"]:
    v = call(action="tap", trade_id=card["trade_id"], approve=True, **auth)
assert not v["waiting"] and [c["from"] for c in v["you"]["clues"]] == ["Kabir"]
call(400, action="tap", trade_id=v["history"][0]["player"], approve=True, **auth)

v = call(action="turn", **auth)  # turn 2: let the timer run out
assert v["cards"]
real_now = handler.now_ms
handler.now_ms = lambda: real_now() + 60_000
v = call(action="state", **auth)
handler.now_ms = real_now
assert not v["cards"] and not v["waiting"] and len(v["you"]["clues"]) == 1
assert any(t["result"] == "player_denied" for t in v["history"])

v = call(action="turn", **auth)
for card in v["cards"]:
    v = call(action="tap", trade_id=card["trade_id"], approve="yes", **auth)  # only true approves
assert v["phase"] == "guess"
call(400, action="turn", **auth)
call(400, action="guess", guesses={"Kabir": "mug"}, **auth)
v = call(action="guess", guesses={"Kabir": "mug", "Zoya": "mug"}, **auth)
assert v["phase"] == "reveal" and v["reveal"]["rubber_stamp"]["asked"] > 0

assert not handler.store.save(made["game_id"], 0, "{}")  # stale write is refused
print("ok")
