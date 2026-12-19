"""Deploy from the repository root using the active boto3 credentials."""
import os
from pathlib import Path
import subprocess
import sys
import uuid

import boto3

STACK = "elf-heist"


def main():
    region = os.getenv("AWS_REGION", "ap-south-1")
    token = os.getenv("AWS_BEARER_TOKEN_BEDROCK")
    email = os.getenv("BUDGET_EMAIL")
    if not token or not email:
        sys.exit("Set AWS_BEARER_TOKEN_BEDROCK and BUDGET_EMAIL before deploying.")
    session = boto3.Session(region_name=region)
    account = session.client("sts").get_caller_identity()["Account"]
    print(f"Deploying {STACK} to {account} in {region}", flush=True)
    cf = session.client("cloudformation")
    s3 = session.client("s3")
    try:
        stack = cf.describe_stacks(StackName=STACK)["Stacks"][0]
    except cf.exceptions.ClientError as exc:
        if "does not exist" not in exc.response["Error"]["Message"]:
            raise
        stack = None
    subprocess.run(["make", "build"], check=True)
    if stack:
        bucket = next(p["ParameterValue"] for p in stack["Parameters"] if p["ParameterKey"] == "Bucket")
    else:
        bucket = f"elf-heist-{uuid.uuid4().hex}"
        options = {} if region == "us-east-1" else {"CreateBucketConfiguration": {"LocationConstraint": region}}
        s3.create_bucket(Bucket=bucket, **options)
    print("Private deployment bucket:", bucket, flush=True)
    key = f"{uuid.uuid4().hex}.zip"
    s3.upload_file("build/lambda.zip", bucket, key)
    params = dict(Bucket=bucket, PackageKey=key, Token=token, Email=email)
    action = "update" if stack else "create"
    deploy = cf.update_stack if stack else cf.create_stack
    deploy(StackName=STACK, TemplateBody=Path("infra/stack.yaml").read_text(),
           Capabilities=["CAPABILITY_IAM"],
           Parameters=[dict(ParameterKey=k, ParameterValue=v) for k, v in params.items()])
    cf.get_waiter(f"stack_{action}_complete").wait(StackName=STACK)
    outputs = cf.describe_stacks(StackName=STACK)["Stacks"][0]["Outputs"]
    values = {o["OutputKey"]: o["OutputValue"] for o in outputs}
    print(values, flush=True)
    subprocess.run([sys.executable, "infra/smoke.py", values["Url"]], check=True)


if __name__ == "__main__":
    main()
