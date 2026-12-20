import base64
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from agents import elves
from backend import handler
from shared.schemas import Move

assert not elves.MODEL, "unset MODEL: this test uses scripted moves"
# everyone offers Kabir (Kabir offers Mia), so there is always a card for Mia
handler.scripted_move = lambda me, players, turn, rng, nudge=None: Move(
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
assert v["waiting"] and "reveal" not in v
# Mia->Kabir and Kabir->Mia are the same swap: one card only
assert len(v["cards"]) == 1 and sum(t["result"] == "repeat" for t in v["history"]) == 1
card, first = v["cards"][0], next(t for t in v["history"] if t["result"] == "pending")
if first["player"] == "Kabir":
    assert card["pitch"] == first["line"]
else:
    assert card["pitch"].startswith("Your own elf proposed")
assert all(not t["reason"] for t in v["history"] if "Mia" not in (t["player"], t["target"]))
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


def setup(seed):
    m = call(action="new", cards=["trader", "liar", "fortress"], seed=seed)
    state = json.loads(handler.store.load(m["game_id"])[1])
    secrets_only = {n: (p["secret"], p["clues"]) for n, p in state["players"].items()}
    return secrets_only, m["tokens"]["Mia"], m


a, b = setup(7), setup(7)
assert a[0] == b[0] and a[1] != b[1]  # same game, fresh token
call(400, action="new", cards=["trader", "liar", "fortress"], seed="7")
call(400, action="new", cards=["trader", "liar", "fortress"], seed=True)

# a poll that loses a write race reloads instead of failing
made = a[2]
auth = {"game_id": made["game_id"], "token": made["tokens"]["Mia"]}
call(action="turn", **auth)
real_save, real_now, tries = handler.store.save, handler.now_ms, []
handler.now_ms = lambda: real_now() + 60_000  # the card expires, so state has something to write
handler.store.save = lambda *x: (tries.append(1), len(tries) > 1 and real_save(*x))[1]
assert not call(action="state", **auth)["waiting"] and len(tries) == 2
handler.now_ms = real_now

handler.store.save = real_save
card = call(action="turn", **auth)["cards"][0]
tries.clear()
handler.store.save = lambda *x: (tries.append(1), len(tries) > 1 and real_save(*x))[1]
v = call(action="tap", trade_id=card["trade_id"], approve=True, **auth)
assert len(tries) == 2 and not v["cards"] and v["you"]["clues"]  # the yes survived the conflict
tries.clear()
call(400, action="turn", **auth)  # a turn is never rerun
assert len(tries) == 1
handler.store.save = real_save

# a nudge is used by the next turn only, and survives being sent while a turn is running
made = call(action="new", cards=["trader", "liar", "fortress"])
auth = {"game_id": made["game_id"], "token": made["tokens"]["Mia"]}
call(400, action="nudge", nudge="dance", **auth)
call(400, action="nudge", nudge=["push"], **auth)
stub, seen = handler.scripted_move, []


def spy(me, players, turn, rng, nudge=None):
    if me.name == "Mia":
        seen.append(nudge)
        if turn == 2:
            call(action="nudge", nudge="push", **auth)  # arrives mid-turn
    return Move(move="refuse", target="Kabir" if me.name != "Kabir" else "Mia", line="no")


handler.scripted_move = spy
call(action="nudge", nudge="push", **auth)
call(action="nudge", nudge="bluff", **auth)  # the last tap wins
call(action="nudge", nudge=None, **auth)  # null clears it again
call(action="nudge", nudge="bluff", **auth)
for _ in range(3):
    call(action="turn", **auth)
assert seen == ["bluff", None, "push"]
for card in call(action="state", **auth)["cards"]:  # the TRADE on turn 3 leaves a card to answer
    call(action="tap", trade_id=card["trade_id"], approve=False, **auth)
call(400, action="nudge", nudge="push", **auth)  # the game has moved on to guessing
handler.scripted_move = stub

players = handler.new_game(["trader", "liar", "fortress"], handler.random.Random(1))
for name, move in (("bluff", "bluff"), ("push", "offer_trade")):
    assert elves.scripted_move(players["Mia"], players, 1, handler.random.Random(1), name).move == move
assert elves.scripted_move(players["Zoya"], players, 1, handler.random.Random(1), "push").move == "probe"

# a bot never refuses its own offer, and the history says who did refuse
handler.scripted_move = lambda me, players, turn, rng, nudge=None: Move(
    move="offer_trade", target="Mia", tier=turn, line="swap")
handler.BOT_APPROVE = 0.0
made = call(action="new", cards=["trader", "liar", "trader"])
auth = {"game_id": made["game_id"], "token": made["tokens"]["Mia"]}
v = call(action="turn", **auth)
assert v["cards"], v["history"]  # Mia still gets to decide
while v["cards"]:
    v = call(action="tap", trade_id=v["cards"][0]["trade_id"], approve=False, **auth)
assert {t["denied_by"] for t in v["history"] if t["result"] == "player_denied"} == {"Mia"}
handler.BOT_APPROVE, handler.scripted_move = 1.0, stub

# TRADE offers both rivals: the Fortress is refused by Cedar, a bot cannot refuse, you still decide
handler.BOT_APPROVE = 0.0
made = call(action="new", cards=["trader", "liar", "fortress"])
auth = {"game_id": made["game_id"], "token": made["tokens"]["Mia"]}
handler.scripted_move = elves.scripted_move
call(action="nudge", nudge="push", **auth)
v = call(action="turn", **auth)
mine = {t["target"]: t for t in v["history"] if t["player"] == "Mia"}
assert set(mine) == {"Kabir", "Zoya"} and mine["Zoya"]["reason"] == "fortress-target"
assert mine["Kabir"]["result"] in ("pending", "repeat") and [c["partner"] for c in v["cards"]] == ["Kabir"]
assert not v["you"]["clues"]  # nothing moves before your tap
handler.BOT_APPROVE, handler.scripted_move = 1.0, stub

# two cards at once: the second gets its own 10 seconds once the first is answered
made = call(action="new", cards=["trader", "trader", "trader"])
auth = {"game_id": made["game_id"], "token": made["tokens"]["Mia"]}
handler.scripted_move = elves.scripted_move
call(action="nudge", nudge="push", **auth)
v = call(action="turn", **auth)
assert len(v["cards"]) == 2 and v["cards"][0]["ms_left"] <= handler.TAP_MS < v["cards"][1]["ms_left"]
v = call(action="tap", trade_id=v["cards"][0]["trade_id"], approve=True, **auth)
assert len(v["cards"]) == 1 and handler.TAP_MS - 500 < v["cards"][0]["ms_left"] <= handler.TAP_MS
handler.scripted_move = stub

raw = json.dumps({"action": "state", **auth}).encode()
out = handler.lambda_handler({"body": base64.b64encode(raw).decode(), "isBase64Encoded": True}, None)
assert out["statusCode"] == 200 and out["headers"]["access-control-allow-origin"] == "*"
assert handler.lambda_handler({"body": "%%%", "isBase64Encoded": True}, None)["statusCode"] == 400
assert handler.lambda_handler({"body": "{"}, None)["statusCode"] == 400
for event in ({"httpMethod": "OPTIONS"}, {"requestContext": {"http": {"method": "OPTIONS"}}}):
    assert handler.lambda_handler(event, None)["statusCode"] == 204
handler.handle = lambda body: 1 / 0
out = handler.lambda_handler({"body": "{}"}, None)  # prints a traceback on purpose
assert out["statusCode"] == 500 and json.loads(out["body"]) == {"error": "internal error"}
print("ok")
