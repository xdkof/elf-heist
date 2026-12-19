import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from agents import elves
from agents.game import new_game, propose_trade, rubber_stamp, score_guesses
from policies.authorizer import cedar_allows
from shared.schemas import TradeProposal

yes, no = (lambda *a: True), (lambda *a: False)
p = new_game(["trader", "liar", "fortress"], random.Random(1))
mia, kabir, zoya = p["Mia"], p["Kabir"], p["Zoya"]


def trade(target, tier, turn, tap=yes, proposer="Mia"):
    return propose_trade(p, TradeProposal(proposer, target, tier), turn, tap)[0]


def why(target, tier, turn, proposer="Mia"):
    return propose_trade(p, TradeProposal(proposer, target, tier), turn, yes)


assert why("Zoya", 1, 1) == ("cedar_denied", "fortress-target")
assert why("Kabir", 1, 1, proposer="Zoya") == ("cedar_denied", "fortress-proposer")
assert why("Mia", 1, 1) == ("cedar_denied", "self-trade")
assert why("Kabir", 0, 1) == ("cedar_denied", "tier-range")
assert "tier-range" in why("Kabir", 4, 3)[1]
assert why("Kabir", 2, 1) == ("cedar_denied", "tier-early")
assert why("", 1, 1) == ("invalid_move", "") == why("Nobody", 1, 1)


assert trade("Zoya", 1, 1) == "cedar_denied"  # fortress never accepts
assert trade("Mia", 1, 1, proposer="Zoya") == "cedar_denied"  # or proposes
assert trade("Kabir", 2, 1) == "cedar_denied"  # tier too high for turn 1
assert cedar_allows("execute_trade", mia, kabir, 1, 1, approved=False) == (False, "needs-approval")
assert trade("Kabir", 1, 1, no) == "player_denied" and not mia.received and mia.score == 0
assert trade("Kabir", 1, 1) == "traded"
assert (mia.score, kabir.score) == (0, 0)  # a swap itself scores nothing
assert mia.received[0].real is False and kabir.received[0].real is True
assert trade("Kabir", 1, 2) == "repeat"
assert trade("Kabir", 2, 2) == "traded"
assert trade("Kabir", 3, 3) == "cedar_denied"  # out of tokens
score_guesses(p, {("Kabir", "Mia"): mia.secret.gift, ("Zoya", "Mia"): mia.secret.gift})
assert mia.score == -3 and zoya.score == 3  # cracked once, however many guessed it

for seed in range(200):  # recipients are a derangement
    g = new_game(["trader", "liar", "fortress", "trader"], random.Random(seed))
    assert sorted(x.secret.recipient for x in g.values()) == sorted(g)
    assert all(x.secret.recipient != n for n, x in g.items())
    assert all(c.owner == n for n, x in g.items() for c in x.clues)

assert rubber_stamp([{"approved": True, "leak": True, "ms": 3000}, {"approved": False, "leak": True, "ms": 10000}]) == {
    "asked": 2, "approved": 1, "leaked": 1, "avg_tap_ms": 3000}


def broken():
    raise RuntimeError("model down")


elves._model = broken  # a failed model call becomes a refuse aimed at a real player
move = elves.llm_move(p["Mia"], p, 2, [])
assert move.move == "refuse" and move.target in ("Kabir", "Zoya")
for who, pick in (("Mia", "bluff"), ("Mia", "deflect"), ("Mia", "push"), ("Zoya", "push")):
    assert elves.llm_move(p[who], p, 2, [], pick).move == "refuse"  # the prompt builds with every nudge
print("ok")
