# Who does what

Submissions close **Sunday Dec 20, midnight IST**.

| Who | Folders | Work |
| --- | --- | --- |
| Soumil (xdkof) | `docs/`, README | Player nudges, balance the Liar, README, demo video, submission |
| Kartik (kartinul) | `agents/`, `shared/` | Real Strands `propose_trade` tool still checked by Cedar, less repetitive elves that use their clues, playtesting |
| Gaurish (gaurishhs) | `infra/`, `backend/`, `policies/` | DynamoDB, Lambda, Function URL, `python infra/smoke.py <url>`, $10 budget alert, AWS shots for the video |
| Tanvisha (tnvgg) | `frontend/` | Whole web screen, nudge buttons, screen recording |

## Flow
1. Gaurish starts the AWS deploy first: nothing has run on real AWS yet.
2. Soumil pushes the nudges early. They touch `agents/elves.py` (Kartik's) and `backend/handler.py` (Gaurish's), so tell both first.
3. Kartik pulls after that push. Balancing may change `shared/schemas.py` payoffs, so tell Kartik.
4. Soumil gives Tanvisha the nudge field name. Gaurish gives Tanvisha the AWS URL.
5. Saturday: build. Sunday: join up, record, write, submit.

If time runs short, drop the nudges and balancing first.

## Rules
- Work on your own branch and open a PR.
- Ask before editing another person's folder.
- `shared/schemas.py` and `frontend/sample_state.json` only gain fields; never rename or remove one.
- Keep `make test` passing.
