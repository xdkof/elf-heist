import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from types import SimpleNamespace

import strands

from agents import elves
from agents.game import new_game
from agents.tools import trade_tool
from shared.schemas import Clue, Move, TurnLog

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

prompts = []


class FakeAgent:  # calls every tool it was given, then answers probe
    def __init__(self, tools, **_):
        self.tools = tools

    def __call__(self, prompt, structured_output_model):
        prompts.append(prompt)
        for t in self.tools:
            t(target="Kabir", tier=1)
        return SimpleNamespace(structured_output=Move(move="probe", line="Zoya, hm", target="Kabir"))


strands.Agent, elves._model = FakeAgent, lambda: None
move = elves.llm_move(p["Mia"], p, 1, [TurnLog(1, "Mia", "bluff", "Socks again, Kabir?")])
assert (move.move, move.target, move.tier) == ("offer_trade", "Kabir", 1)  # the tool call wins
assert "never reuse" in prompts[-1] and "Socks again, Kabir?" in prompts[-1]
assert p["Mia"].secret.gift not in prompts[-1]
assert elves.llm_move(p["Zoya"], p, 1, []).move == "probe"  # fortress gets no tool
pushed = elves.llm_move(p["Kabir"], p, 2, [], "push")  # the fake answers probe
assert (pushed.move, pushed.target, pushed.tier) == ("offer_trade", "Mia", 2)  # Cedar steered it off the fortress
assert elves.llm_move(p["Zoya"], p, 2, [], "deflect").move == "refuse"
assert pushed.line == "Mia, hm"
assert elves.fits(Clue("x", 2, "made of paper", True)) == ["book", "puzzle"]
assert elves.trim("one two. " + "w " * 30) == "one two."
assert elves.trim("w " * 30) == " ".join(["w"] * 25) + "..."
assert elves.trim(" short line ") == "short line"
assert elves.trim("hm") == "hm"
print("ok")
