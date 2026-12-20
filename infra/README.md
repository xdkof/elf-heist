# Deploy Elf Heist

Install the dependencies in .venv and make sure that zip is on PATH. Run all commands from the repository root.
Use an AWS profile or temporary AWS credentials for the intended account.
The deployer needs permissions for CloudFormation, S3, Lambda, DynamoDB and Budgets.
The deployer also needs permission to create IAM roles and to use PassRole. You do not need the AWS CLI.

Set AWS_BEARER_TOKEN_BEDROCK and BUDGET_EMAIL in the ignored .env.
Use a token that can call Qwen through Bedrock Mantle in ap-south-1.
Keep the file private. Only source a file that you trust.

    set -a
    . ./.env
    set +a
    .venv/bin/python infra/deploy.py

The script does these steps:
1. It builds the package again and uploads it to a private S3 bucket.
2. It creates or updates the elf-heist stack and prints the outputs.
3. It plays a full game.

The monthly $10 alert covers the whole account. It does not stop spending.
Lambda environment variables store the token. Restrict access to the function configuration.

## Frontend handoff

Share the Url and FunctionArn outputs. Give the tester a separate AWS identity in
the same account. Give it lambda:InvokeFunctionUrl and lambda:InvokeFunction on
that function. The tester does not need a Bedrock token. The tester activates their AWS profile and runs

    .venv/bin/python infra/smoke.py <url>
    .venv/bin/python infra/preview.py <url>

Open http://127.0.0.1:8000/ and POST JSON to / from the frontend served there.
The local server signs requests. Keep AWS keys out of browser code.

## Demo and cleanup

Capture the Lambda invocation metrics, the DynamoDB item ID and version, and the
Bedrock usage. Hide account details, tokens, environment variables and game state.

After the demo:
1. Revoke the token.
2. When you no longer need the games, delete the CloudFormation stack. This deletes the table and the budget.
3. Empty the printed deployment bucket, including old builds and failed uploads. Then delete the bucket.
4. When you no longer need the CloudWatch log group of the function, delete it.
