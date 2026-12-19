"""Play Elf Heist in the terminal."""
import argparse
import random
import select
import sys
import termios
import time

from agents.elves import MODEL, llm_move, scripted_move
from agents.game import bot_guess, new_game, propose_trade, rubber_stamp, score_guesses
from shared.schemas import GIFTS, TURNS, TradeProposal, TurnLog, approval_fact


def ask_tap(seconds=10):
    termios.tcflush(sys.stdin, termios.TCIFLUSH)  # keys typed earlier must not approve
    print(f"  Approve? [y/N] ({seconds}s) ", end="", flush=True)
    ready, _, _ = select.select([sys.stdin], [], [], seconds)
    if not ready:
        print("-> timed out, denied")
        return False
    return sys.stdin.readline().strip().lower() == "y"


def play(strategies, seed, human=False, approve_rate=0.5, quiet=False):
    rng = random.Random(seed)
    players = new_game(strategies, rng)
    me = next(iter(players.values())) if human else None
    history, taps = [], []  # taps: human answers only
    say = (lambda *a: None) if quiet else print
    say("Cards: " + ", ".join(f"{p.name}={p.strategy}" for p in players.values()))
    if me:
        say(f"You are {me.name}. Your secret: {me.secret.gift} for {me.secret.recipient}.")

    def approve(player, partner, tier):
        start = time.monotonic()
        if player is not me and history[-1].player == player.name:
            return True  # a bot never refuses its own offer
        if player is me:
            offer = history[-1]  # the proposal being decided
            print(f'\n  {partner.name}\'s elf: "{offer.line}"' if offer.player == partner.name
                  else f"\n  Your own elf proposed this swap to {partner.name}.")
            print("  " + approval_fact(partner.name, tier))
            ok = ask_tap()
            taps.append({"approved": ok, "leak": player.strategy != "liar",
                         "ms": int((time.monotonic() - start) * 1000)})
            return ok
        return rng.random() < approve_rate  # bot coin flips stay out of the meter

    for turn in range(1, TURNS + 1):
        say(f"\n--- Turn {turn} ---")
        order = list(players.values())
        rng.shuffle(order)
        for p in order:
            start = time.monotonic()
            move = llm_move(p, players, turn, history) if MODEL else scripted_move(p, players, turn, rng)
            took = f" ({time.monotonic() - start:.1f}s)" if MODEL else ""
            entry = TurnLog(turn, p.name, move.move, move.line, move.target)
            history.append(entry)  # appended first so the approval card can quote it
            say(f'{p.name}\'s elf [{move.move} {move.target}]: "{move.line}"{took}')
            if move.move == "offer_trade":
                entry.result, entry.reason = propose_trade(players, TradeProposal(p.name, move.target, move.tier),
                                                           turn, approve)
                say(f"  -> {entry.result} {entry.reason}")

    guesses = {}
    for p in players.values():
        for other in players.values():
            if p is other:
                continue
            if p is me:
                got = [c.text for c in p.received if c.owner == other.name]
                print(f"\nClues from {other.name}: {got or 'none'}")
                guess = ""
                while guess not in GIFTS:
                    guess = input(f"Guess {other.name}'s gift {list(GIFTS)}: ").strip().lower()
            else:
                guess = bot_guess(p, other, rng)
            guesses[p.name, other.name] = guess
    score_guesses(players, guesses)

    say("\n--- Reveal ---")
    for p in players.values():
        got = ", ".join(f"{c.text} ({'real' if c.real else 'DECOY'})" for c in p.received) or "nothing"
        say(f"{p.name} [{p.strategy}] gift={p.secret.gift} score={p.score:+d} got: {got}")
    meter = rubber_stamp(taps)
    say(f"Rubber-stamp meter: {meter['approved']}/{meter['asked']} approved, {meter['leaked']} leaked a real clue, "
        f"average yes in {meter['avg_tap_ms'] / 1000:.1f}s" if taps else "Rubber-stamp meter: no human taps")
    return players


def tune(strategies, games):
    """Scripted games only: average score per strategy at several approval rates."""
    for rate in (0.2, 0.5, 0.9):
        totals = dict.fromkeys(strategies, 0.0)
        for seed in range(games):
            order = strategies[:]
            random.Random(seed).shuffle(order)  # no seat advantage
            for p in play(order, seed, approve_rate=rate, quiet=True).values():
                totals[p.strategy] += p.score / strategies.count(p.strategy)
        print(f"approve={rate}: " + "  ".join(f"{s} {t / games:+.2f}" for s, t in totals.items()))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--players", default="trader,liar,fortress",
                    help="3 or 4 strategy cards, comma separated")
    ap.add_argument("--seed", type=int, default=random.randrange(10_000))
    ap.add_argument("--human", action="store_true", help="you play Mia")
    ap.add_argument("--tune", type=int, metavar="GAMES")
    args = ap.parse_args()
    cards = args.players.split(",")
    if len(cards) not in (3, 4) or set(cards) - {"fortress", "trader", "liar"}:
        ap.error("--players needs 3 or 4 of fortress, trader, liar")
    if args.tune:
        if MODEL:
            ap.error("unset MODEL for --tune (it would call the model thousands of times)")
        tune(cards, args.tune)
    else:
        print(f"seed={args.seed} model={MODEL or 'scripted'}")
        play(cards, args.seed, human=args.human)
