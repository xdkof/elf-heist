"""Python side of trades.cedar. Kept here so policies/ owns both."""
from pathlib import Path

from cedarpy import is_authorized

POLICY = Path(__file__).with_name("trades.cedar").read_text()


def cedar_allows(action, a, b, tier, turn, approved=False):
    """Returns (allowed, reason): reason lists the @id of every rule that said no."""
    elves = {p.name: {"uid": {"type": "Elf", "id": p.name}, "parents": [],
                      "attrs": {"strategy": p.strategy, "token_budget": p.token_budget}}
             for p in (a, b)}  # a dict: a self-trade must not list the same elf twice
    result = is_authorized(
        {"principal": f'Elf::"{a.name}"', "action": f'Action::"{action}"',
         "resource": f'Elf::"{b.name}"',
         "context": {"clue_tier": tier, "turn_number": turn, "player_approved": approved}},
        POLICY, list(elves.values()))
    # an erroring forbid policy is skipped by Cedar, so any error must deny
    if result.diagnostics.errors:
        return False, "policy-error"
    if result.allowed:
        return True, ""
    ids = result.diagnostics.id_annotations_by_reason
    return False, ",".join(sorted(ids.get(r, r) for r in result.diagnostics.reasons)) or "default-deny"
