# Deploy Elf Heist

Run from the repository root with dependencies installed in .venv and zip on PATH.
Use an AWS profile or temporary AWS credentials for the intended account.
The deployer needs CloudFormation, S3, IAM role creation and PassRole, Lambda,
DynamoDB and Budgets permissions. No AWS CLI is required.

Set AWS_BEARER_TOKEN_BEDROCK and BUDGET_EMAIL in the ignored .env.
Use a token that can call Qwen through Bedrock Mantle in ap-south-1.
Keep the file private and only source a file you trust.

    set -a
    . ./.env
    set +a
    .venv/bin/python infra/deploy.py

This rebuilds the package, uploads it to a private S3 bucket, creates or updates
the elf-heist stack, prints the outputs and plays a full game. The monthly
$10 alert covers the entire account and does not stop spending. The token is
stored in Lambda environment variables. Restrict access to function configuration.

## Frontend handoff

Share the Url and FunctionArn outputs. Give the tester their own same-account
AWS identity with lambda:InvokeFunctionUrl and lambda:InvokeFunction on that
function. They need no Bedrock token. With their AWS profile active, run

    .venv/bin/python infra/smoke.py <url>
    .venv/bin/python infra/preview.py <url>

Open http://127.0.0.1:8000/ and POST JSON to / from the frontend served there.
The local server signs requests. Keep AWS keys out of browser code.

## Demo and cleanup

Capture Lambda invocation metrics, the DynamoDB item ID and version, and
Bedrock usage. Hide account details, tokens, environment variables and game state.
After the demo revoke the token, then delete the CloudFormation stack when the
games can be discarded. This deletes the table and budget. Empty and delete the
printed deployment bucket separately, including old builds or failed uploads.
Remove the function's CloudWatch log group when no longer needed.
