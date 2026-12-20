# HTTP API

The API has one endpoint. `POST` a JSON object with `content-type: application/json`. For local use, run `make local`,
then use `http://127.0.0.1:8000/`. You can add fields, but never rename or remove one. Full example views: `frontend/sample_state.json`.

## Requests
Every action except `new` also needs `game_id` and `token`.

| action | extra fields | response |
| --- | --- | --- |
| `new` | `cards`: 3 or 4 of `fortress`, `trader`, `liar`. `humans`: seat names (default `["Mia"]`). `seed`: optional integer | `{"game_id": str, "tokens": {name: token}}` |
| `state` | | view |
| `turn` | | view |
| `tap` | `trade_id` (from a card), `approve` (only `true` approves) | view |
| `guess` | `guesses`: `{other player's name: gift}`, one for every other player | view |
| `nudge` | `nudge`: `push` (TRADE: offers every rival, bots accept), `bluff` (hold and lie) or `null` (clears it) | view |

Seats are `Mia`, `Kabir`, `Zoya`, then `Arjun`, in the order of `cards`.

## View
```
game_id   str
phase     "play" | "guess" | "reveal"
turn      int, 0 before the first turn
turns     int
players   [name]
gifts     [gift]                      the closed list to guess from
history   [{turn, player, move, line, target, result, reason, denied_by}]
          move: probe | bluff | offer_trade | refuse
          result: "" | pending | traded | player_denied | cedar_denied | repeat | invalid_move
          reason: Cedar rule ids, comma separated; filled only for the two elves involved
          denied_by: for player_denied, who said no or "timeout"; same visibility as reason
you       {name, card, secret: {gift, recipient}, tokens, guessed: bool,
           clues: [{from, tier, text}]}
cards     [{trade_id, partner, pitch, fact, ms_left}]   your open approval cards
waiting   bool                        some card (anyone's) is still open
reveal    only when phase is "reveal":
          {players: [{name, card, gift, score, got: [{text, real}]}],
           guesses: {other player's name: your guess},
           rubber_stamp: {asked, approved, leaked, avg_tap_ms}}
```

## Errors
`{"error": str}` with status 400 (bad request, or `busy, try again` when another write won) or 500 (`internal error`).
The local server answers a wrong content type or method with a plain HTML error.

The local server sends no CORS headers and does not answer `OPTIONS`. Serve the page from `frontend/` at
`http://127.0.0.1:8000/`. A dev server on another port cannot call it. The Lambda handler sends CORS headers.

## Polling rules
- Send `state` about once a second while the game is in `play` or `guess`. Stop at `reveal`.
- A card not tapped within its `ms_left` counts as no.
- Send `turn` only in `play` with `waiting` false. Only one tab should send it. It takes several seconds, so show a spinner.
- `busy, try again` is not a failure. On `turn`, another tab already started the turn, so poll.
- On `tap` or `guess`, send the same request again. The server already tried it one more time.
- A nudge steers your own elf for the next turn only. The last nudge that you send wins.
- If you send a nudge during a turn, it applies to the next turn. Send a nudge only in `play`.
- The view does not contain the nudge, so the page must remember the tapped button.
- There is no spectator view. A token shows the secret of its player.
