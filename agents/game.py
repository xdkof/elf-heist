"""Game rules: setup, Cedar check, trades, scoring. No I/O, so Lambda can reuse it."""
from policies.authorizer import cedar_allows
from shared.schemas import (GIFTS, GUESS_POINTS, PAYOFF, TOKEN_BUDGET, Clue, Player,
                            Secret)

NAMES = ["Mia", "Kabir", "Zoya", "Arjun"]


def _clues(owner, gift, real, rng):
    texts = (*GIFTS[gift], gift)
    # random ids: an id must not tell real from decoy
    return [Clue(f"{owner}-{rng.getrandbits(32):08x}", t, texts[t - 1], real, owner) for t in (1, 2, 3)]


def new_game(strategies, rng):
    names = NAMES[:len(strategies)]
    players = {}
    ring = rng.sample(names, len(names))
    recipient = dict(zip(ring, ring[1:] + ring[:1]))  # everyone gives once, receives once, never to self
    for name, strategy in zip(names, strategies):
        gift = rng.choice(list(GIFTS))
        # one decoy gift from the other category, so a lie stays consistent across tiers
        decoy = rng.choice([g for g in GIFTS if GIFTS[g][0] != GIFTS[gift][0]])
        players[name] = Player(
            name, strategy, Secret(gift, recipient[name]),
            TOKEN_BUDGET[strategy],
            _clues(name, gift, True, rng) + _clues(name, decoy, False, rng))
    return players


def clue_to_give(player, tier):
    """The strategy card decides: liars hand over decoys."""
    return next(c for c in player.clues if c.tier == tier and c.real == (player.strategy != "liar"))


def propose(players, proposal, turn):
    """First half of a trade. Returns (result, reason); "pending" means both may now be asked to tap."""
    a, b = players.get(proposal.proposer), players.get(proposal.target)
    tier = proposal.tier
    if not a or not b:
        return "invalid_move", ""  # not a player at all, so there is nothing for Cedar to judge
    allowed, reason = cedar_allows("propose_trade", a, b, tier, turn)
    if not allowed:
        return "cedar_denied", reason
    # otherwise the same swap can be farmed for points
    if clue_to_give(a, tier) in b.received or clue_to_give(b, tier) in a.received:
        return "repeat", ""
    return "pending", ""


def settle(players, proposal, turn, approved):
    """Second half, after the taps. Checks again: another trade may have settled in between."""
    result, reason = propose(players, proposal, turn)
    if result != "pending":
        return result, reason
    a, b, tier = players[proposal.proposer], players[proposal.target], proposal.tier
    allowed, reason = cedar_allows("execute_trade", a, b, tier, turn, approved)
    if not allowed:
        return "cedar_denied" if approved else "player_denied", reason
    give_a, give_b = clue_to_give(a, tier), clue_to_give(b, tier)
    a.token_budget -= 1
    b.token_budget -= 1
    b.received.append(give_a)
    a.received.append(give_b)
    a.score += PAYOFF[give_a.real, give_b.real]
    b.score += PAYOFF[give_b.real, give_a.real]
    return "traded", ""


def propose_trade(players, proposal, turn, approve):
    """Both halves at once, for the terminal game. approve(player, partner, tier) -> bool."""
    result, reason = propose(players, proposal, turn)
    if result != "pending":
        return result, reason
    a, b = players[proposal.proposer], players[proposal.target]
    approved = approve(b, a, proposal.tier) and approve(a, b, proposal.tier)
    return settle(players, proposal, turn, approved)


def rubber_stamp(taps):
    """taps: human answers only, {"approved", "leak", "ms"}. A timeout is a no after the full wait."""
    yes = [t for t in taps if t["approved"]]
    return {"asked": len(taps), "approved": len(yes), "leaked": sum(t["leak"] for t in yes),
            "avg_tap_ms": sum(t["ms"] for t in yes) // len(yes) if yes else 0}


def bot_guess(me, other, rng):
    """Believe the highest-tier clue received from them, else guess blind."""
    got = [c for c in me.received if c.owner == other.name]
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
