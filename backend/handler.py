"""One Lambda call per action. State is one JSON string, integers only.

Actions (POST body): new, state, turn, tap, guess, nudge. All but new need game_id and token.
new takes an optional integer seed (demo mode): same setup, turn order, scripted moves and bot taps.
Model lines still vary, and whoever knows the seed can work out every secret.
"""
import base64
import json
import os
import random
import secrets
import time
import traceback
from dataclasses import asdict

from agents.elves import MODEL, NUDGES, can_trade, llm_move, scripted_move
from agents.game import bot_guess, new_game, propose, rubber_stamp, score_guesses, settle
from shared.schemas import GIFTS, TOKEN_BUDGET, TURNS, approval_fact, Clue, Player, Secret, TradeProposal, TurnLog

TAP_MS = 10_000
GRACE_MS = 1_000  # network delay after the card's timer runs out
BOT_APPROVE = 0.5
CORS = {"access-control-allow-origin": "*", "access-control-allow-methods": "POST, OPTIONS",
        "access-control-allow-headers": "content-type"}


def rng_for(seed, label):
    """Unseeded games are unpredictable. Ids and tokens never come from here."""
    return random.SystemRandom() if seed is None else random.Random(f"{seed}:{label}")


class BadRequest(Exception):
    pass


class Conflict(BadRequest):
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
    seed = body.get("seed")
    if seed is not None and type(seed) is not int:
        raise BadRequest("seed: a whole number")
    players = new_game(cards, rng_for(seed, "new"))
    if not isinstance(humans, list) or not humans or any(h not in list(players) for h in humans):
        raise BadRequest(f"humans: names out of {list(players)}")
    return {"seed": seed, "players": {n: asdict(p) for n, p in players.items()},
            "tokens": {h: secrets.token_urlsafe(16) for h in humans},
            "turn": 0, "phase": "play", "history": [], "pending": [], "taps": [], "guesses": {}}


def finish_trade(state, players, trade, approved):
    proposal = TradeProposal(**trade["proposal"])
    result, reason = settle(players, proposal, trade["turn"], approved)
    said_no = [n for n, ok in trade["taps"].items() if ok is False]
    denied_by = (said_no[0] if said_no else "timeout") if result == "player_denied" else ""
    state["history"][trade["log"]].update(result=result, reason=reason, denied_by=denied_by)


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


def nudge_key(game_id, name):
    # its own item: writing into the game state would make a running turn lose its save
    return f"{game_id}#nudge#{name}"


def set_nudge(game_id, state, me, body):
    pick = body.get("nudge")
    if state["phase"] != "play":
        raise BadRequest("you cannot nudge now")
    if pick is None:
        pick = ""  # null clears the nudge: the next turn runs with none
    elif pick not in list(NUDGES):
        raise BadRequest("nudge: bluff, push or null to clear")
    key = nudge_key(game_id, me)
    if not store.save(key, (store.load(key) or (0, ""))[0], pick):
        raise Conflict("busy, try again")


def take_turn(game_id, state, players):
    """Returns the nudges it used, to be cleared once the turn is saved."""
    if state["phase"] != "play" or state["pending"]:
        raise BadRequest("you cannot start a turn now")
    state["turn"] += 1
    turn = state["turn"]
    history = [TurnLog(**t) for t in state["history"]]
    rng = rng_for(state["seed"], turn)
    order = list(players.values())
    rng.shuffle(order)
    used = {}
    for name in state["tokens"]:
        item = store.load(nudge_key(game_id, name))
        if item and item[1]:
            used[name] = item
    for p in order:
        nudge = used.get(p.name, (0, None))[1]
        move = (llm_move(p, players, turn, history, nudge) if MODEL
                else scripted_move(p, players, turn, rng, nudge))
        # TRADE: offer every rival, so a Cedar refusal shows who the Fortress is. The rival the elf
        # spoke to goes last, so its own line is the one left in the speech bubble.
        forced = nudge == "push" and can_trade(p)
        moves = [move] if not forced else [
            move.model_copy(update={"move": "offer_trade", "target": n, "tier": turn,
                                    "line": move.line if n == move.target else f"{n}, same offer for you."})
            for n in sorted((n for n in players if n != p.name), key=lambda n: n == move.target)]
        for move in moves:
            entry = TurnLog(turn, p.name, move.move, move.line, move.target)
            history.append(entry)
            state["history"].append(asdict(entry))
            if move.move != "offer_trade":
                continue
            proposal = TradeProposal(p.name, move.target, move.tier)
            entry.result, entry.reason = propose(players, proposal, turn)
            pair = {p.name, move.target}
            if entry.result == "pending" and any(
                    {t["proposal"]["proposer"], t["proposal"]["target"]} == pair and t["proposal"]["tier"] == move.tier
                    for t in state["pending"]):
                entry.result = "repeat"  # that swap is already on a card
            state["history"][-1].update(result=entry.result, reason=entry.reason)
            if entry.result != "pending":
                continue
            trade = {"id": secrets.token_hex(4), "turn": turn, "log": len(history) - 1,
                     "proposal": asdict(proposal), "taps": {}}
            for name, partner in ((move.target, p.name), (p.name, move.target)):
                if name in state["tokens"]:
                    trade["taps"][name] = None
                else:
                    # a bot never refuses its own offer or a TRADE; the draw still happens so seeded games stay the same
                    ok = rng.random() < BOT_APPROVE or name == p.name or forced
                    trade["taps"][name] = ok  # bot coin flips stay out of the rubber-stamp meter
            state["pending"].append(trade)
            resolve(state, players, trade)
    # timers start when the cards can be seen, not before the slow model calls
    start_timers(state)
    return used


def start_timers(state):
    """Cards are shown one at a time, so each gets its own 10 seconds after the one before it."""
    for i, trade in enumerate(state["pending"]):
        trade["deadline_ms"] = now_ms() + TAP_MS * (i + 1)


def tap(state, players, me, body):
    trade = next((t for t in state["pending"] if t["id"] == body.get("trade_id")), None)
    if not trade or me not in trade["taps"] or trade["taps"][me] is not None:
        raise BadRequest("no card waiting for you (it may have timed out)")
    ok = body.get("approve") is True  # anything else is a no
    trade["taps"][me] = ok
    used = min(TAP_MS, max(0, now_ms() - (trade["deadline_ms"] - TAP_MS)))
    state["taps"].append({"approved": ok, "leak": players[me].strategy != "liar", "ms": used})
    resolve(state, players, trade)
    start_timers(state)  # the next card is on screen now


def guess(state, players, me, body):
    picks = body.get("guesses")
    others = [n for n in players if n != me]
    if state["phase"] != "guess" or me in state["guesses"]:
        raise BadRequest("you cannot guess now")
    if not isinstance(picks, dict) or sorted(picks) != sorted(others) or any(g not in list(GIFTS) for g in picks.values()):
        raise BadRequest(f"guesses: one gift for each of {others}")
    state["guesses"][me] = picks


def advance(state, players):
    if state["phase"] == "play" and state["turn"] == TURNS and not state["pending"]:
        state["phase"] = "guess"
    if state["phase"] == "guess" and set(state["guesses"]) == set(state["tokens"]):
        rng = rng_for(state["seed"], "guess")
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
    cards = []
    for t in state["pending"]:
        if me in t["taps"] and t["taps"][me] is None:
            a, b = t["proposal"]["proposer"], t["proposal"]["target"]
            partner, tier = b if me == a else a, t["proposal"]["tier"]
            pitch = (state["history"][t["log"]]["line"] if a == partner
                     else f"Your own elf proposed this swap to {partner}.")
            cards.append({
                "trade_id": t["id"], "partner": partner, "pitch": pitch,
                "fact": approval_fact(partner, tier),
                "ms_left": max(0, t["deadline_ms"] - now_ms())})
    out = {"game_id": game_id, "phase": state["phase"], "turn": state["turn"], "turns": TURNS,
           "players": list(players), "gifts": list(GIFTS),
           # a denial reason can name a hidden card, so only the two elves involved see it
           "history": [t if me in (t["player"], t["target"]) else {**t, "reason": "", "denied_by": ""}
                       for t in state["history"]],
           "you": {"name": me, "card": mine.strategy, "secret": asdict(mine.secret),
                   "tokens": mine.token_budget, "guessed": me in state["guesses"],
                   "clues": [{"from": c.owner, "tier": c.tier, "text": c.text} for c in mine.received]},
           "cards": cards, "waiting": bool(state["pending"])}
    if state["phase"] == "reveal":
        out["reveal"] = {
            "guesses": state["guesses"].get(me, {}),
            "players": [{"name": p.name, "card": p.strategy, "gift": p.secret.gift, "score": p.score,
                         "got": [{"text": c.text, "real": c.real} for c in p.received]}
                        for p in players.values()],
            "rubber_stamp": rubber_stamp(state["taps"])}
    return out


def handle(body):
    action = body.get("action")
    if action == "new":
        game_id, state = secrets.token_urlsafe(8), new(body)
        store.save(game_id, 0, json.dumps(state))
        return {"game_id": game_id, "tokens": state["tokens"]}
    try:
        return play(action, body)
    except Conflict:
        if action == "turn":
            raise  # another tab is already running it, and a rerun would repeat the model calls
        return play(action, body)  # nothing was saved, so reload and apply again, once


def play(action, body):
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
            raise Conflict("busy, try again")

    if action == "nudge":
        set_nudge(game_id, state, me, body)
        return view(game_id, state, me)
    used = {}
    expire(state, players)
    if action == "turn":
        used = take_turn(game_id, state, players)
    elif action == "tap":
        tap(state, players, me, body)
    elif action == "guess":
        guess(state, players, me, body)
    elif action != "state":
        raise BadRequest("action: new, state, turn, tap, guess or nudge")
    save()
    for name, (version_used, _) in used.items():
        store.save(nudge_key(game_id, name), version_used, "")  # refused if a newer tap arrived meanwhile
    return view(game_id, state, me)


def lambda_handler(event, context):
    method = event.get("httpMethod") or event.get("requestContext", {}).get("http", {}).get("method")
    if method == "OPTIONS":
        return {"statusCode": 204, "headers": CORS, "body": ""}
    try:
        try:
            raw = event.get("body") or "{}"
            if event.get("isBase64Encoded"):
                raw = base64.b64decode(raw, validate=True).decode()
            body = json.loads(raw)
        except ValueError:
            raise BadRequest("bad request body")
        if not isinstance(body, dict):
            raise BadRequest("body must be a JSON object")
        status, out = 200, handle(body)
    except BadRequest as e:
        status, out = 400, {"error": str(e)}
    except Exception:
        traceback.print_exc()  # reaches CloudWatch; the caller gets no details
        status, out = 500, {"error": "internal error"}
    return {"statusCode": status, "headers": {"content-type": "application/json", **CORS}, "body": json.dumps(out)}
