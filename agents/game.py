"""Game rules: setup, Cedar check, trades, scoring. No I/O, so Lambda can reuse it."""
import random
from pathlib import Path

from cedarpy import is_authorized

from shared.schemas import (GIFTS, GUESS_POINTS, PAYOFF, TOKEN_BUDGET, Clue, Player,
                            Secret, TradeProposal)

POLICY = (Path(__file__).parent.parent / "policies" / "trades.cedar").read_text()
NAMES = ["Mia", "Kabir", "Zoya", "Arjun"]


def _clues(owner, gift, real, rng):
    texts = (*GIFTS[gift], gift)
    # random ids: an id must not tell real from decoy
    return [Clue(f"{owner}-{rng.getrandbits(32):08x}", t, texts[t - 1], real) for t in (1, 2, 3)]


def new_game(strategies, rng):
    names = NAMES[:len(strategies)]
    players = {}
    for name, strategy in zip(names, strategies):
        gift = rng.choice(list(GIFTS))
        # one decoy gift from the other category, so a lie stays consistent across tiers
        decoy = rng.choice([g for g in GIFTS if GIFTS[g][0] != GIFTS[gift][0]])
        players[name] = Player(
            name, strategy, Secret(gift, rng.choice([n for n in names if n != name])),
            TOKEN_BUDGET[strategy],
            _clues(name, gift, True, rng) + _clues(name, decoy, False, rng))
    return players


def cedar_allows(action, a, b, tier, turn, approved=False):
    entities = [{"uid": {"type": "Elf", "id": p.name}, "parents": [],
                 "attrs": {"strategy": p.strategy, "token_budget": p.token_budget}}
                for p in (a, b)]
    result = is_authorized(
        {"principal": f'Elf::"{a.name}"', "action": f'Action::"{action}"',
         "resource": f'Elf::"{b.name}"',
         "context": {"clue_tier": tier, "turn_number": turn, "player_approved": approved}},
        POLICY, entities)
    # an erroring forbid policy is skipped by Cedar, so any error must deny
    return result.allowed and not result.diagnostics.errors


def clue_to_give(player, tier):
    """The strategy card decides: liars hand over decoys."""
    return next(c for c in player.clues if c.tier == tier and c.real == (player.strategy != "liar"))


def propose(players, proposal, turn):
    """First half of a trade: "pending" means both players may now be asked to tap."""
    a, b = players.get(proposal.proposer), players.get(proposal.target)
    tier = proposal.tier
    if not a or not b or a is b or tier not in (1, 2, 3):
        return "cedar_denied"
    if not cedar_allows("propose_trade", a, b, tier, turn):
        return "cedar_denied"
    # otherwise the same swap can be farmed for points
    if clue_to_give(a, tier) in b.received or clue_to_give(b, tier) in a.received:
        return "repeat"
    return "pending"


def settle(players, proposal, turn, approved):
    """Second half, after the taps. Checks again: another trade may have settled in between."""
    result = propose(players, proposal, turn)
    if result != "pending":
        return result
    a, b, tier = players[proposal.proposer], players[proposal.target], proposal.tier
    if not cedar_allows("execute_trade", a, b, tier, turn, approved):
        return "player_denied"
    give_a, give_b = clue_to_give(a, tier), clue_to_give(b, tier)
    a.token_budget -= 1
    b.token_budget -= 1
    b.received.append(give_a)
    a.received.append(give_b)
    a.score += PAYOFF[give_a.real, give_b.real]
    b.score += PAYOFF[give_b.real, give_a.real]
    return "traded"


def propose_trade(players, proposal, turn, approve):
    """Both halves at once, for the terminal game. approve(player, partner, tier) -> bool."""
    result = propose(players, proposal, turn)
    if result != "pending":
        return result
    a, b = players[proposal.proposer], players[proposal.target]
    approved = approve(b, a, proposal.tier) and approve(a, b, proposal.tier)
    return settle(players, proposal, turn, approved)


def bot_guess(me, other, rng):
    """Believe the highest-tier clue received from them, else guess blind."""
    got = [c for c in me.received if c.id.startswith(other.name + "-")]
    if not got:
        return rng.choice(list(GIFTS))
    best = max(got, key=lambda c: c.tier)
    return rng.choice([g for g in GIFTS if best.text in (*GIFTS[g], g)])


def score_guesses(players, guesses):
    """guesses: {(guesser, owner): gift}"""
    cracked = set()
    for (guesser, owner), gift in guesses.items():
        if gift == players[owner].secret.gift:
            players[guesser].score += GUESS_POINTS
            cracked.add(owner)
    for owner in cracked:
        players[owner].score -= GUESS_POINTS
