"""Shared data model. Numbers Cedar sees must be int (Cedar has no floats)."""
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel

# gift: (tier 1 category, tier 2 hint). Tier 3 is the gift itself.
GIFTS = {
    "scarf": ("something for a cosy evening", "winter wear"),
    "socks": ("something for a cosy evening", "winter wear"),
    "candle": ("something for a cosy evening", "goes with something warm"),
    "mug": ("something for a cosy evening", "goes with something warm"),
    "book": ("something for a lazy Sunday", "made of paper"),
    "puzzle": ("something for a lazy Sunday", "made of paper"),
    "plant": ("something for a lazy Sunday", "will not last forever"),
    "chocolates": ("something for a lazy Sunday", "will not last forever"),
}
TOKEN_BUDGET = {"fortress": 2, "trader": 2, "liar": 2}
# (i_gave_real, they_gave_real) -> my points
# all zero: swaps only move clues and points come from guessing (swap points made the Liar run away)
PAYOFF = {(True, True): 0, (True, False): 0, (False, True): 0, (False, False): 0}
GUESS_POINTS = 3
TURNS = 3


def approval_fact(partner, tier):
    """The approval card's factual line. Written by the system, never by an elf."""
    return f"You give: tier {tier} clue about your secret. You get: tier {tier} clue from {partner}'s elf."


@dataclass
class Clue:
    id: str
    tier: int
    text: str
    real: bool
    owner: str = ""  # whose secret this clue is about; last and optional so older calls still work


@dataclass
class Secret:
    gift: str
    recipient: str


@dataclass
class Player:
    name: str
    strategy: str
    secret: Secret
    token_budget: int
    clues: list[Clue] = field(default_factory=list)  # own: 3 real + 3 decoy
    received: list[Clue] = field(default_factory=list)
    score: int = 0


@dataclass
class TradeProposal:
    proposer: str
    target: str
    tier: int


class Move(BaseModel):
    move: Literal["probe", "bluff", "offer_trade", "refuse"]
    line: str  # at most 25 words, shown to everyone
    target: str  # the other player you are talking to, by name
    tier: int = 1  # only used by offer_trade


@dataclass
class TurnLog:
    turn: int
    player: str
    move: str
    line: str
    target: str = ""
    result: str = ""  # "", "invalid_move", "cedar_denied", "player_denied", "traded", "repeat", "pending"
    reason: str = ""  # Cedar @id of every rule that denied, comma separated
    denied_by: str = ""  # for player_denied: who said no, or "timeout"
