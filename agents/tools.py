"""Strands tools for the elves. Cedar checks every offer; the handler still asks both players to tap."""
from strands import tool

from agents.game import propose
from shared.schemas import TradeProposal


def trade_tool(me, players, turn, waiting=()):
    """A propose_trade tool bound to one elf for one turn, plus the offers it let through."""
    offers = []

    @tool
    def propose_trade(target: str, tier: int) -> str:
        """Offer target a swap of clues at this tier. Returns pending, repeat, invalid_move, or cedar_denied with the rule."""
        if target in waiting:  # a card for this pair is already up this turn
            return "repeat"
        result, reason = propose(players, TradeProposal(me.name, target, tier), turn)
        if result == "pending":
            offers.append((target, tier))
        return f"{result} {reason}".strip()

    return propose_trade, offers
