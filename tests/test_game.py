import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from agents.game import cedar_allows, new_game, propose_trade, score_guesses
from shared.schemas import TradeProposal

yes, no = (lambda *a: True), (lambda *a: False)
p = new_game(["trader", "liar", "fortress"], random.Random(1))
mia, kabir, zoya = p["Mia"], p["Kabir"], p["Zoya"]


def trade(target, tier, turn, tap=yes, proposer="Mia"):
    return propose_trade(p, TradeProposal(proposer, target, tier), turn, tap)


assert trade("Zoya", 1, 1) == "cedar_denied"  # fortress never accepts
assert trade("Mia", 1, 1, proposer="Zoya") == "cedar_denied"  # or proposes
assert trade("Kabir", 2, 1) == "cedar_denied"  # tier too high for turn 1
assert trade("Nobody", 1, 1) == "cedar_denied"
assert not cedar_allows("execute_trade", mia, kabir, 1, 1, approved=False)
assert trade("Kabir", 1, 1, no) == "player_denied" and not mia.received and mia.score == 0
assert trade("Kabir", 1, 1) == "traded"
assert (mia.score, kabir.score) == (-2, 2)  # real for decoy
assert mia.received[0].real is False and kabir.received[0].real is True
assert trade("Kabir", 1, 2) == "repeat"
assert trade("Kabir", 2, 2) == "traded"
assert trade("Kabir", 3, 3) == "cedar_denied"  # out of tokens
score_guesses(p, {("Kabir", "Mia"): mia.secret.gift, ("Zoya", "Mia"): mia.secret.gift})
assert mia.score == -7 and zoya.score == 3  # cracked once, however many guessed it
print("ok")
