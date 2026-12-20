# Submission text

**Name:** Elf Heist

**One line:** A Secret Santa spying game that shows how easily people approve what their AI agent asks for.

**What it does:** Elf Heist is a single-player game. Your AI elf bluffs and bargains with the elves of bot
players to learn what they bought. A swap of clues must pass the Cedar rules. Then you must say yes within
10 seconds. Some clues are decoys. The reveal shows which clues were fake and how many real secrets you gave away.

**Why:** AI agents stop more and more often to ask "approve this?". A policy can block what is forbidden.
A person who taps yes under time pressure decides the rest. The game makes that visible and funny.

**How we built it:** 
- Strands Agents and Amazon Bedrock run the elves (`qwen.qwen3-32b` through the Mantle endpoint).
- Cedar holds the trade rules.
- AWS Lambda runs behind an IAM-protected Function URL.
- The public demo link goes through Amazon API Gateway.
- DynamoDB stores the game state.
- CloudFormation deploys the stack, with a $10 budget alert.

**What we learned:** In scripted simulations, the Liar beats the Trader at every approval rate. The gap grows when
approvals go up. The main reason is that real clues win the guessing round and decoys spoil it.

The Bedrock runtime API refused every model that we tried from our account in Mumbai. The Mantle endpoint worked.

**AI coding tools used:** Claude Code. ElevenLabs for the demo video's music and Santa's laugh.

**Repository:** https://github.com/xdkof/elf-heist

**Video:** https://youtu.be/1Z1bi-lPqug
