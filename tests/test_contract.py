"""Every key the frontend was promised in sample_state.json must still be in handler.view()."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from backend import handler
from shared.schemas import GIFTS, Move

handler.scripted_move = lambda me, players, turn, rng, nudge=None: Move(
    move="offer_trade", target="Mia" if me.name == "Kabir" else "Kabir", tier=turn, line="swap")
handler.BOT_APPROVE = 1.0


def keys(value, path=""):
    if isinstance(value, dict):
        return {f"{path}.{k}" for k in value} | {p for k, v in value.items() for p in keys(v, f"{path}.{k}")}
    if isinstance(value, list):
        return {p for v in value for p in keys(v, path + "[]")}
    return set()


made = handler.handle({"action": "new", "cards": ["trader", "liar", "fortress"], "seed": 1})
auth = {"game_id": made["game_id"], "token": made["tokens"]["Mia"]}
views = {}
for _ in range(3):
    view = handler.handle({"action": "turn", **auth})
    views.setdefault("mid_game", view)  # first turn: a card is open
    for card in view["cards"]:
        view = handler.handle({"action": "tap", "trade_id": card["trade_id"], "approve": True, **auth})
others = [n for n in view["players"] if n != "Mia"]
views["reveal"] = handler.handle({"action": "guess", "guesses": dict.fromkeys(others, next(iter(GIFTS))), **auth})

sample = json.loads((ROOT / "frontend" / "sample_state.json").read_text())
for name, expected in sample.items():
    missing = keys(expected) - keys(views[name])
    assert not missing, f"{name}: view() lost {sorted(missing)}"
print("ok")
