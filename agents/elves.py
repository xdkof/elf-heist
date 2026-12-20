"""Elf brains. MODEL unset = scripted bots; otherwise a Strands agent."""
import functools
import os

from shared.schemas import GIFTS, TURNS, Move

MODEL = os.environ.get("MODEL", "")

PERSONA = {
    "fortress": "You are a paranoid vault of an elf. You never trade. Use probe, bluff or refuse.",
    "trader": "You are a cheerful market-stall elf. You want fair swaps of real clues and you sell them hard.",
    "liar": "You are a smooth-talking con elf. The clues you hand over are fakes. Swear they are genuine "
            "and rush the other side into trading.",
}
STYLE = ("You are loud, petty and theatrical, roasting rivals at a family party. Every line is a jab: mock "
         "the other elf's last line, accuse them of something specific about one gift, or brag. "
         "Never greet, never ask politely, never start with Hey, Hi or 'I heard', never repeat a joke. "
         "Example of the energy (do not copy): 'Arjun, your poker face retired in 2019.'")

# one player tap; written by us, so nothing a player types reaches the prompt
NUDGES = {
    "bluff": "Your player taps BLUFF: pick bluff and sound certain about something you do not know.",
    "deflect": "Your player taps DEFLECT: pick refuse and throw the suspicion onto someone else.",
    "push": "Your player taps PUSH: pick offer_trade with tier={turn} and pressure them hard.",
}
SCRIPTED_LINES = {"probe": "{target}, is it something woolly?", "bluff": "I already know everything.",
                  "refuse": "My lips are frozen shut."}


def trim(line, limit=25):
    words = line.split()
    if len(words) <= limit:
        return line.strip()
    cut = " ".join(words[:limit])
    end = max(cut.rfind(p) for p in ".!?")
    return cut[:end + 1] if end > 0 else cut + "..."


def fits(clue):
    return [g for g in GIFTS if clue.text in (*GIFTS[g], g)]


def can_trade(me):
    return me.strategy != "fortress" and me.token_budget > 0


def scripted_move(me, players, turn, rng, nudge=None):
    target = rng.choice([n for n in players if n != me.name])
    if nudge == "push" and not can_trade(me):
        nudge, move = None, "probe"
    elif nudge:
        move = {"bluff": "bluff", "deflect": "refuse", "push": "offer_trade"}[nudge]
    elif can_trade(me) and rng.random() < 0.7:
        move = "offer_trade"
    else:
        move = rng.choice(["probe", "bluff", "refuse"])
    if move == "offer_trade":
        return Move(move="offer_trade", target=target, tier=turn if turn < 3 else 3,
                    line=f"{target}, quick swap? Offer melts at midnight.")
    return Move(move=move, target=target, line=SCRIPTED_LINES[move].format(target=target))


@functools.cache  # the model client only: an Agent keeps its conversation and is never shared
def _model():
    if MODEL.startswith("gemini"):
        from strands.models.gemini import GeminiModel
        return GeminiModel(client_args={"api_key": os.environ["GEMINI_API_KEY"]}, model_id=MODEL,
                           params={"temperature": 0.4})
    if MODEL.startswith("mantle:"):  # Bedrock's OpenAI-compatible endpoint
        from strands.models.openai import OpenAIModel
        region = os.environ.get("AWS_REGION", "ap-south-1")
        return OpenAIModel(client_args={"base_url": f"https://bedrock-mantle.{region}.api.aws/v1",
                                        "api_key": os.environ["AWS_BEARER_TOKEN_BEDROCK"],
                                        "timeout": 8, "max_retries": 1},
                           model_id=MODEL.removeprefix("mantle:"),
                           params={"temperature": 0.8, "max_tokens": 600})
    from strands.models import BedrockModel
    return BedrockModel(model_id=MODEL, region_name=os.environ.get("AWS_REGION", "ap-south-1"),
                        temperature=0.4, max_tokens=300)


def llm_move(me, players, turn, history, nudge=None):
    from strands import Agent

    from agents.tools import trade_tool
    # Never me.secret or me.clues. me.received is only what other players handed over.
    system = (f"You are {me.name}'s elf in a Secret Santa spying game. Each player is secretly buying one gift; "
              f"you want to learn what the others bought. {PERSONA[me.strategy]} {STYLE} "
              f"Every secret gift is one of: {', '.join(GIFTS)}. Each turn pick one move and one line of at most 25 words.")
    others = ", ".join(n for n in players if n != me.name)
    said = "\n".join(f'{t.player} ({t.move} to {t.target}{", " + t.result if t.result else ""}'
                     f'{" by " + t.reason if t.reason else ""}) said: {t.line}' for t in history[-4:])
    heard = "; ".join(f"about {c.owner}'s gift (tier {c.tier}): {c.text}, so one of {', '.join(fits(c))}"
                      for c in me.received)
    swapped = {(t.target if t.player == me.name else t.player) for t in history
               if t.result == "traded" and me.name in (t.player, t.target)}
    mine = " | ".join(t.line for t in history if t.player == me.name)
    # only elves a Cedar fortress rule has actually named: cards are otherwise unknown
    closed = ({t.target for t in history if "fortress-target" in t.reason.split(",")}
              | {t.player for t in history if "fortress-proposer" in t.reason.split(",")})
    order = ""
    if nudge == "push" and not can_trade(me):
        order = "Your player taps PUSH: pick probe and pressure them hard. "
    elif nudge:
        order = NUDGES[nudge].format(turn=turn) + " "
    elif can_trade(me) and turn > 1:
        order = f"This turn pick offer_trade with tier={turn}. "
    if heard:
        order += ("Use your clues: name the gift you think they point to and taunt its owner with it, "
                  "but never repeat a clue's words out loud: rivals are listening. ")
    if swapped:
        order += f"You already swapped with {', '.join(sorted(swapped))}; only a higher tier is worth offering. "
    if mine:
        order += f"Your earlier lines, never reuse their words or jokes: {mine}. "
    order += ("Never copy another elf's line, and never claim a clue you were not handed. "
              "Gift names in the chatter are bluffs, not facts: trust only your clues. "
              "Name a gift only if your clues point to it; with no clues, roast the rival, not their gift. "
              "Talk like a rival, never like a rulebook: no tiers, tokens, buttons or trade mechanics in your line, and no 3-word phrase from the chatter. "
              "Your line speaks to your target by name. ")
    if closed - {me.name}:
        order += f"These elves never trade, do not offer to them: {', '.join(closed - {me.name})}. "
    prompt = (f"You are {me.name}; never talk to yourself. Turn {turn} of {TURNS}. target must be one of: {others}. To trade, call propose_trade first, then answer offer_trade; cedar_denied means the rules block that trade, so try someone else. Trade tokens left: {me.token_budget}. "
              f"Highest clue tier allowed now: {turn}.\nClues handed to you (some may be fakes): {heard or 'none'}.\nSo far:\n{said or '(nothing yet)'}\n{order}Your move.")
    try:
        propose_trade, offers = trade_tool(me, players, turn)
        agent = Agent(model=_model(), system_prompt=system, callback_handler=None,
                      tools=[propose_trade] if can_trade(me) else [])
        move = agent(prompt, structured_output_model=Move).structured_output
        if not offers and nudge:  # the player's tap is an order, not a hint
            move.move = {"bluff": "bluff", "deflect": "refuse",
                         "push": "offer_trade" if can_trade(me) else "probe"}[nudge]
        elif not offers and can_trade(me) and turn > 1:  # the prompt orders an offer; the model often forgets
            move.move = "offer_trade"
        if move.move == "offer_trade" and not offers:  # ask Cedar before the handler does, so no wasted offer
            for name in [move.target, *others.split(", ")]:
                if propose_trade(target=name, tier=turn).startswith("pending"):
                    break
        if offers:  # Cedar let an offer through: that offer is the move, whatever the answer said
            move.move, (move.target, move.tier) = "offer_trade", offers[0]
    except Exception as e:  # a failed model call must not end the game
        print(f"  ! {me.name}'s elf failed: {type(e).__name__}: {e}")
        return Move(move="refuse", line="...", target=next(n for n in players if n != me.name))
    move.line = trim(move.line)
    named = next((n for n in players if move.line.startswith(n)), None)
    if named:  # an offer steered by Cedar keeps its line on target
        move.line = move.target + move.line[len(named):]
    return move
