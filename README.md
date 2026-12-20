# Elf Heist

Elf Heist is a single-player Secret Santa game. Your AI elf schemes against bot elves to learn what they bought.
We built it for WeMakeDevs x AWS Winter Hacks.

**Demo video:** https://youtu.be/1Z1bi-lPqug

Elves bluff, probe and offer to swap clues. [Cedar](https://www.cedarpolicy.com/) decides whether the rules
allow a swap. If they do, you have **10 seconds** to approve it. The rival elf's pitch tries to rush you.
A line that the system writes says what you give. The reveal shows how often you approved a real leak
without care.

## How a game goes
1. You and 2 or 3 bot players each get a secret gift (out of 8) and a strategy card. In the web game, rival
   cards are random and can repeat.
2. The game has three turns. In each turn, each elf makes one move (probe, bluff, offer a swap, refuse) and
   says one line. Before each turn, you pick one of two options:
   - **trade**: your elf offers a swap to both rivals. Only a Fortress can refuse.
   - **hold and lie**: your elf brags and does not trade. A Fortress can only hold.
3. An allowed swap needs a yes from both sides. You get an approval card. If you do not tap, the answer is no.
   Bot seats answer at random, but they never refuse their own offer.
4. Everyone guesses the other gifts. A right guess gives +3. If a player guesses your gift, you get -3.

| Card | What the elf does |
| --- | --- |
| Fortress | Never trades |
| Trader | Swaps real clues |
| Liar | Hands over decoys that look real |

A swap gives no points. A real clue helps you guess. A decoy sends you the wrong way.

## What we found: the Liar wins when you rubber-stamp
We ran scripted games with one Trader, one Liar and one Fortress, 4000 games per row. Average score per game:

| Players approve | Trader | Liar | Fortress |
| --- | --- | --- | --- |
| 20% of cards | -0.48 | +0.67 | +0.02 |
| 50% of cards | -1.14 | +1.38 | +0.02 |
| 90% of cards | -1.54 | +1.80 | +0.02 |

Cedar stops swaps that break the rules. It cannot tell a player that a permitted swap is a bad idea.
When people tap yes more often, the Liar takes more. It collects real clues and cracks secrets. Its decoys
send others the wrong way, and its own gift does not leak. At first, swaps also gave points, which made
this effect much worse. We removed those points.

## Built with
| Part | Job |
| --- | --- |
| Strands Agents + Amazon Bedrock (Mantle endpoint, `qwen.qwen3-32b`) | The elves |
| Cedar (`cedarpy`) | Trade rules, in [policies/trades.cedar](policies/trades.cedar) |
| AWS Lambda (Python 3.12), Function URL with IAM auth | One call per action |
| Amazon DynamoDB | Game state, with a version check on every write |
| AWS CloudFormation, AWS Budgets | Deployment and a $10 alert |

Guard rails:
- An elf's prompt never contains the secret or clue text of its own player.
- Clues move only after Cedar allows the swap and both players approve. Bot seats approve at random.
- A model never writes the factual line on the approval card.

## Run it
You need Python 3.12. You do not need an AWS account. Without `MODEL`, the elves follow a script.

    python3.12 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    make test
    .venv/bin/python -m agents.sim_cli --human    # play Mia in the terminal
    make local                                    # web game on http://127.0.0.1:8000

**To play in the browser,** run `make local` and open http://127.0.0.1:8000. The screen is in
[frontend/](frontend/). It is plain JavaScript with no build step.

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
Claude Code. ElevenLabs for the demo video's music and Santa's laugh.
