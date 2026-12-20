# Submission text

**Name:** Elf Heist

**One line:** A Secret Santa spying game that shows how easily people approve what their AI agent asks for.

**What it does:** A single-player game: your AI elf bluffs and bargains with bot players' elves to learn what they bought. A swap of clues
must pass Cedar rules, then get the player's yes within 10 seconds. Some clues are decoys. The reveal shows
which were fake and how many real secrets you handed over.

**Why:** AI agents increasingly stop to ask "approve this?". Policy can block what is forbidden, but a person
tapping yes under time pressure decides the rest. The game makes that visible and funny.

**How we built it:** Strands Agents with Amazon Bedrock (`qwen.qwen3-32b` through the Mantle endpoint) for
the elves, Cedar for trade rules, AWS Lambda behind an IAM-protected Function URL, DynamoDB for state,
CloudFormation and a $10 budget alert.

**What we learned:** In scripted simulations the Liar beats the Trader at every approval rate, and the gap
grows as approvals go up, largely because real clues win the guessing round and decoys spoil it. Bedrock's runtime API refused every model we tried from our account in Mumbai; the
Mantle endpoint worked.

**AI coding tools used:** Claude Code. ElevenLabs for the demo video's music and Santa's laugh.

**Repository:** https://github.com/xdkof/elf-heist

**Video:** https://youtu.be/84cYrZY21-Q
