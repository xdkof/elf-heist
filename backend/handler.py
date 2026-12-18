"""One Lambda call per action. State is one JSON string, integers only.

Actions (POST body): new, state, turn, tap, guess. All but new need game_id and token.
"""
import json
import os
import random
import secrets
import time
from dataclasses import asdict

from agents.elves import MODEL, llm_move, scripted_move
from agents.game import bot_guess, new_game, propose, score_guesses, settle
from shared.schemas import GIFTS, TOKEN_BUDGET, Clue, Player, Secret, TradeProposal, TurnLog

TURNS = 3
TAP_MS = 10_000
GRACE_MS = 1_000  # network delay after the card's timer runs out
BOT_APPROVE = 0.5
rng = random.SystemRandom()


class BadRequest(Exception):
    pass


class Memory:
    """For local play and tests."""
    def __init__(self):
        self.items = {}

    def load(self, game_id):
        return self.items.get(game_id)  # (version, json) or None

    def save(self, game_id, version, text):
        """version is the one loaded (0 for new). False if someone else saved first."""
        if self.items.get(game_id, (0, ""))[0] != version:
            return False
        self.items[game_id] = (version + 1, text)
        return True


class Dynamo:
    def __init__(self, table):
        import boto3
        self.table = boto3.resource("dynamodb").Table(table)

    def load(self, game_id):
        item = self.table.get_item(Key={"id": game_id}, ConsistentRead=True).get("Item")
        return item and (int(item["version"]), item["state"])

    def save(self, game_id, version, text):
        try:
            self.table.put_item(
                Item={"id": game_id, "version": version + 1, "state": text},
                ConditionExpression="attribute_not_exists(#id) OR #v = :v",
                ExpressionAttributeNames={"#id": "id", "#v": "version"},
                ExpressionAttributeValues={":v": version})
        except self.table.meta.client.exceptions.ConditionalCheckFailedException:
            return False
        return True


store = Dynamo(os.environ["TABLE"]) if os.environ.get("TABLE") else Memory()


def now_ms():
    return int(time.time() * 1000)


def load_players(state):
    return {n: Player(**{**p, "secret": Secret(**p["secret"]),
                         "clues": [Clue(**c) for c in p["clues"]],
                         "received": [Clue(**c) for c in p["received"]]})
            for n, p in state["players"].items()}


def new(body):
    cards, humans = body.get("cards"), body.get("humans", ["Mia"])
    if not isinstance(cards, list) or len(cards) not in (3, 4) or any(c not in list(TOKEN_BUDGET) for c in cards):
        raise BadRequest("cards: 3 or 4 of fortress, trader, liar")
    players = new_game(cards, rng)
    if not isinstance(humans, list) or not humans or any(h not in list(players) for h in humans):
        raise BadRequest(f"humans: names out of {list(players)}")
    return {"players": {n: asdict(p) for n, p in players.items()},
            "tokens": {h: secrets.token_urlsafe(16) for h in humans},
            "turn": 0, "phase": "play", "history": [], "pending": [], "taps": [], "guesses": {}}


def finish_trade(state, players, trade, approved):
    proposal = TradeProposal(**trade["proposal"])
    result = settle(players, proposal, trade["turn"], approved)
    state["history"][trade["log"]]["result"] = result


def expire(state, players):
    """A trade whose timer ran out is a deny."""
    late = [t for t in state["pending"] if now_ms() > t["deadline_ms"] + GRACE_MS]
    for trade in late:
        for name, ok in trade["taps"].items():
            if ok is None:
                state["taps"].append({"approved": False, "leak": players[name].strategy != "liar", "ms": TAP_MS})
        finish_trade(state, players, trade, False)
        state["pending"].remove(trade)


def resolve(state, players, trade):
    """Settle once someone says no or everyone has said yes."""
    taps = trade["taps"].values()
    if False in taps or None not in taps:
        finish_trade(state, players, trade, False not in taps)
        state["pending"].remove(trade)


def take_turn(state, players):
    if state["phase"] != "play" or state["pending"]:
        raise BadRequest("not time for a turn")
    state["turn"] += 1
    turn = state["turn"]
    history = [TurnLog(**t) for t in state["history"]]
    order = list(players.values())
    rng.shuffle(order)
    for p in order:
        move = llm_move(p, players, turn, history) if MODEL else scripted_move(p, players, turn, rng)
        entry = TurnLog(turn, p.name, move.move, move.line, move.target)
        history.append(entry)
        state["history"].append(asdict(entry))
        if move.move != "offer_trade":
            continue
        proposal = TradeProposal(p.name, move.target, move.tier)
        entry.result = propose(players, proposal, turn)
        state["history"][-1]["result"] = entry.result
        if entry.result != "pending":
            continue
        trade = {"id": secrets.token_hex(4), "turn": turn, "log": len(history) - 1,
                 "proposal": asdict(proposal), "taps": {}}
        for name, partner in ((move.target, p.name), (p.name, move.target)):
            if name in state["tokens"]:
                trade["taps"][name] = None
            else:
                ok = rng.random() < BOT_APPROVE
                trade["taps"][name] = ok  # bot coin flips stay out of the rubber-stamp meter
        state["pending"].append(trade)
        resolve(state, players, trade)
    # timers start when the cards can be seen, not before the slow model calls
    for trade in state["pending"]:
        trade["deadline_ms"] = now_ms() + TAP_MS


def tap(state, players, me, body):
    trade = next((t for t in state["pending"] if t["id"] == body.get("trade_id")), None)
    if not trade or me not in trade["taps"] or trade["taps"][me] is not None:
        raise BadRequest("no card waiting for you (it may have timed out)")
    ok = body.get("approve") is True  # anything else is a no
    trade["taps"][me] = ok
    used = min(TAP_MS, max(0, now_ms() - (trade["deadline_ms"] - TAP_MS)))
    state["taps"].append({"approved": ok, "leak": players[me].strategy != "liar", "ms": used})
    resolve(state, players, trade)


def guess(state, players, me, body):
    picks = body.get("guesses")
    others = [n for n in players if n != me]
    if state["phase"] != "guess" or me in state["guesses"]:
        raise BadRequest("not time to guess")
    if not isinstance(picks, dict) or sorted(picks) != sorted(others) or any(g not in list(GIFTS) for g in picks.values()):
        raise BadRequest(f"guesses: one gift for each of {others}")
    state["guesses"][me] = picks


def advance(state, players):
    if state["phase"] == "play" and state["turn"] == TURNS and not state["pending"]:
        state["phase"] = "guess"
    if state["phase"] == "guess" and set(state["guesses"]) == set(state["tokens"]):
        picks = {(me, other): g for me, mine in state["guesses"].items() for other, g in mine.items()}
        for me in players.values():
            if me.name not in state["tokens"]:
                for other in players.values():
                    if me is not other:
                        picks[me.name, other.name] = bot_guess(me, other, rng)
        score_guesses(players, picks)
        state["phase"] = "reveal"


def view(game_id, state, me):
    """What one player may see. Secrets, cards, real/decoy and scores stay hidden until the reveal."""
    players = load_players(state)
    mine = players[me]
    partner_line = lambda name: next((t["line"] for t in reversed(state["history"]) if t["player"] == name), "")
    cards = []
    for t in state["pending"]:
        if me in t["taps"] and t["taps"][me] is None:
            a, b = t["proposal"]["proposer"], t["proposal"]["target"]
            partner, tier = b if me == a else a, t["proposal"]["tier"]
            cards.append({
                "trade_id": t["id"], "partner": partner, "pitch": partner_line(partner),
                "fact": f"You give: tier {tier} clue about your secret. "
                        f"You get: tier {tier} clue from {partner}'s elf.",
                "ms_left": max(0, t["deadline_ms"] - now_ms())})
    out = {"game_id": game_id, "phase": state["phase"], "turn": state["turn"], "turns": TURNS,
           "players": list(players), "gifts": list(GIFTS), "history": state["history"],
           "you": {"name": me, "card": mine.strategy, "secret": asdict(mine.secret),
                   "tokens": mine.token_budget, "guessed": me in state["guesses"],
                   "clues": [{"from": c.id.split("-")[0], "tier": c.tier, "text": c.text} for c in mine.received]},
           "cards": cards, "waiting": bool(state["pending"])}
    if state["phase"] == "reveal":
        yes = [t for t in state["taps"] if t["approved"]]
        out["reveal"] = {
            "players": [{"name": p.name, "card": p.strategy, "gift": p.secret.gift, "score": p.score,
                         "got": [{"text": c.text, "real": c.real} for c in p.received]}
                        for p in players.values()],
            "rubber_stamp": {"asked": len(state["taps"]), "approved": len(yes),
                             "leaked": sum(t["leak"] for t in yes),
                             "avg_tap_ms": sum(t["ms"] for t in yes) // len(yes) if yes else 0}}
    return out


def handle(body):
    action = body.get("action")
    if action == "new":
        game_id, state = secrets.token_urlsafe(8), new(body)
        store.save(game_id, 0, json.dumps(state))
        return {"game_id": game_id, "tokens": state["tokens"]}
    game_id, token = str(body.get("game_id", "")), body.get("token")
    found = game_id and store.load(game_id)
    if not found:
        raise BadRequest("no such game")
    version, text = found
    state = json.loads(text)
    me = next((n for n, t in state["tokens"].items() if t == token), None)
    if not me:
        raise BadRequest("bad token")
    players = load_players(state)

    def save():
        advance(state, players)
        state["players"] = {n: asdict(p) for n, p in players.items()}
        new_text = json.dumps(state)
        if new_text != text and not store.save(game_id, version, new_text):
            raise BadRequest("busy, try again")

    expire(state, players)
    if action == "turn":
        take_turn(state, players)
    elif action == "tap":
        tap(state, players, me, body)
    elif action == "guess":
        guess(state, players, me, body)
    elif action != "state":
        raise BadRequest("action: new, state, turn, tap or guess")
    save()
    return view(game_id, state, me)


def lambda_handler(event, context):
    try:
        body = json.loads(event.get("body") or "{}")
        if not isinstance(body, dict):
            raise BadRequest("body must be a JSON object")
        status, out = 200, handle(body)
    except (BadRequest, json.JSONDecodeError) as e:
        status, out = 400, {"error": str(e)}
    return {"statusCode": status, "headers": {"content-type": "application/json"}, "body": json.dumps(out)}
