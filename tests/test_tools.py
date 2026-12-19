import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from agents.game import new_game
from agents.tools import trade_tool

p = new_game(["trader", "liar", "fortress"], random.Random(1))
propose_trade, offers = trade_tool(p["Mia"], p, 1)

assert propose_trade.tool_name == "propose_trade"
assert propose_trade(target="Zoya", tier=1) == "cedar_denied fortress-target"
assert propose_trade(target="Kabir", tier=2) == "cedar_denied tier-early"
assert propose_trade(target="Nobody", tier=1) == "invalid_move"
assert offers == []
assert propose_trade(target="Kabir", tier=1) == "pending"
assert offers == [("Kabir", 1)]
assert not p["Mia"].received and p["Mia"].token_budget == 2  # proposing alone moves nothing
print("ok")
