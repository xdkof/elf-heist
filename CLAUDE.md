# Elf Heist

Spec: `docs/SPEC.md`. Submissions close Sun Dec 20, midnight IST.

## Working rules
- State assumptions, ask when unsure. Minimum code, surgical changes, a check for each step.

## Project rules that must not break
- An elf's prompt never contains its player's exact secret or clue text.
- Real clues move only after Cedar allows it and both players tap yes.
- Numbers Cedar sees are integers. The approval card's factual line is written by the system.
- Never commit keys. No public endpoint left running.

## Team Ownership & Contract Rules
| Directory | Owner |
| --- | --- |
| `agents/`, `shared/` | Kartik |
| `policies/`, `backend/`, `infra/` | Gaurish |
| `frontend/` | Tanvisha |
| `docs/`, README | Soumil |

Task split and order: `docs/DISTRIBUTION.md`.

- Do not edit files outside the current task's lane without asking.
- `shared/schemas.py` and `frontend/sample_state.json` are additive-only contracts: never rename or remove an existing field.
- The HTTP contract is in `docs/API.md`.

## Run
    make test | make local | make build
    python -m agents.sim_cli              # scripted elves, no credentials needed
    python -m agents.sim_cli --human      # you play Mia, 10 s approval
    python -m agents.sim_cli --tune 5000  # average score per strategy
    MODEL=mantle:qwen.qwen3-32b python -m agents.sim_cli   # needs AWS_BEARER_TOKEN_BEDROCK
    python tests/test_game.py
    python tests/test_handler.py
    python -m backend.local      # HTTP API on 127.0.0.1:8000, serves frontend/
    ./infra/build.sh             # build/lambda.zip, handler backend.handler.lambda_handler

API: POST JSON {"action": new|state|turn|tap|guess}; see backend/handler.py and frontend/sample_state.json.
Rebuild before every deploy. Lambda: python3.12, x86_64, timeout 29 s (the 3 s default fails every turn), 1024 MB.
After deploying, run `python infra/smoke.py <url>` against the real table. The handler sends CORS headers itself: do not also enable CORS on the Function URL or API Gateway.
`new` takes an optional integer `seed` for a repeatable demo (model lines still vary).
There is no spectator view: each tab is one player, and only one tab should start turns.
Lambda env: MODEL, TABLE (DynamoDB, string key `id`), AWS_BEARER_TOKEN_BEDROCK.

## Bedrock access (Dec 19)
- `bedrock-runtime` returns "Operation not allowed" for every model tried in ap-south-1. Use the Mantle endpoint (`MODEL=mantle:...`).
- `qwen.qwen3-32b` playtested well: under 1.5 s a turn.

## Writing style

Write all replies, commit messages, error messages and docs in Simplified
Technical English. Use the asd-ste100 skill in flavored mode. Use short
sentences, active voice, no semicolons and no phrasal verbs. Keep hedges.
Do not change code, file names, commands or quoted text. Do not apply this
to creative or marketing copy.
