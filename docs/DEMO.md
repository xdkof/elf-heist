# Demo video (3 minutes max)

| Time | On screen | Say |
| --- | --- | --- |
| 0:00 | Strategy cards (README) | "Secret Santa, but your AI elf is spying for you. Three cards: hoard, trade honestly, or lie." |
| 0:20 | A game, turns 1 and 2: elf lines, a nudge button | "Elves bluff and bargain. Each turn I choose: trade, or hold and lie." |
| 1:20 | Approval card with its 10 s timer, then tap yes | "The pitch says hurry. The line under it is written by the system: this is what you lose." |
| 1:40 | A `cedar_denied` in the history | "My elf tried to trade with a Fortress. Cedar said no before anyone was asked." |
| 2:00 | Reveal: real and decoy clues, rubber-stamp meter | "That clue was fake. Here is how often I approved, and how fast." |
| 2:25 | Gaurish's shots: Lambda metrics, DynamoDB item, Bedrock usage | "Bedrock writes the elves, Lambda runs each turn, DynamoDB holds the game." |
| 2:45 | README findings table | "Rules can block what is forbidden. They cannot stop you saying yes to a bad offer." |

## Repeatable setup
Send `new` with `{"cards": ["trader", "liar", "fortress"], "seed": 20}` and play Mia.
Before turn 1, tap **TRADE**. With scripted elves (`make local`), turn 1 then gives both moments:
- The Liar's offer puts a card in front of Mia.
- Cedar blocks the offer from Mia's elf to the Fortress (`fortress-target`).

If you tap HOLD & LIE, Mia makes no offer, so there is no block.

With Bedrock elves, the seed fixes the deal and the turn order. It does not fix what the elves do.
Record several takes. Keep the take with a block and a leak.

## Before recording
- Hide the account ID, tokens, environment variables and game state.
- Zoom the browser so the card text is readable.
- Check the finished video is under 3 minutes and shows AWS.
