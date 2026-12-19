# Elf Heist

A single-player Secret Santa game where your AI elf schemes against bot elves to find out what they bought.
Built for WeMakeDevs x AWS Winter Hacks.

Elves bluff, probe and offer to swap clues. [Cedar](https://www.cedarpolicy.com/) decides whether a swap is
allowed at all. If it is, the player has **10 seconds** to approve it. The rival elf's pitch tries to rush
you; a line written by the system says what you actually give. The reveal shows how often you rubber-stamped
a real leak.

## How a game goes
1. You and 2 or 3 bot players each get a secret gift (out of 8) and a strategy card.
2. Three turns. Each elf makes one move (probe, bluff, offer a swap, refuse) and says one line.
   You can nudge your own elf: **bluff**, **deflect** or **push**.
3. An allowed swap needs a yes from both sides. You get an approval card, where no tap means no. Bot seats
   answer at random.
4. Everyone guesses the other gifts. A right guess is +3; having yours cracked is -3.

| Card | What the elf does |
| --- | --- |
| Fortress | Never trades |
| Trader | Swaps real clues |
| Liar | Hands over decoys that look real |

| Swap result | You give a real clue | You give a decoy |
| --- | --- | --- |
| They give a real clue | +1 each | you +2, them -2 |
| They give a decoy | you -2, them +2 | -1 each |

## What we found: the Liar wins when you rubber-stamp
Scripted games, 4000 per row, one Trader, one Liar, one Fortress. Average score per game:

| Players approve | Trader | Liar | Fortress |
| --- | --- | --- | --- |
| 20% of cards | -0.21 | +0.35 | +0.01 |
| 50% of cards | -1.65 | +1.78 | +0.08 |
| 90% of cards | -4.14 | +4.37 | +0.05 |

Cedar stops swaps that break the rules. It cannot tell a player that a permitted swap is a bad idea.
The more often people tap yes, the more the Liar takes. Much of its edge comes from guessing: it collects
real clues and cracks secrets, its decoys send others wrong, and its own gift does not leak. Changing
payoffs, token budgets or guess points narrowed the gap but none of the settings we tried closed it.

## Built with
| Part | Job |
| --- | --- |
| Strands Agents + Amazon Bedrock (Mantle endpoint, `qwen.qwen3-32b`) | The elves |
| Cedar (`cedarpy`) | Trade rules, in [policies/trades.cedar](policies/trades.cedar) |
| AWS Lambda (Python 3.12), Function URL with IAM auth | One call per action |
| Amazon DynamoDB | Game state, with a version check on every write |
| AWS CloudFormation, AWS Budgets | Deployment and a $10 alert |

Guard rails: an elf's prompt never contains its own player's secret or clue text, clues move only after
Cedar allows it and both players approve (bot seats approve at random), and the approval card's factual
line is never written by a model.

## Run it
Needs Python 3.12. No AWS account is needed: without `MODEL` the elves are scripted.

    python3.12 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    make test
    .venv/bin/python -m agents.sim_cli --human    # play Mia in the terminal
    make local                                    # web game on http://127.0.0.1:8000

**To play in the browser,** run `make local` and open http://127.0.0.1:8000. The screen is in
[frontend/](frontend/), plain JavaScript with no build step.

For Bedrock elves, set `AWS_BEARER_TOKEN_BEDROCK` and `MODEL=mantle:qwen.qwen3-32b`.
API: [docs/API.md](docs/API.md). Deploying: [infra/README.md](infra/README.md).

## Team
| Who | Area |
| --- | --- |
| Soumil (xdkof) | Nudges, balancing, docs, demo |
| Kartik (kartinul) | Elves and shared data model |
| Gaurish (gaurishhs) | Cedar policies, backend, AWS |
| Tanvisha (tnvgg) | Web screen |

## AI coding tools used
Claude Code. TODO: confirm others with Kartik, Gaurish and Tanvisha.
