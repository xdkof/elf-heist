"""Sign requests only for regional AWS Lambda Function URLs."""
import hashlib
import re
import urllib.request

import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest


def request(url, data):
    match = re.fullmatch(r"https://[a-z0-9]+\.lambda-url\.([a-z0-9-]+)\.on\.aws/?", url)
    if not match:
        raise ValueError("Expected a Lambda Function URL")
    headers = {"Content-Type": "application/json", "X-Amz-Content-SHA256": hashlib.sha256(data).hexdigest()}
    req = AWSRequest(method="POST", url=url, data=data, headers=headers)
    creds = boto3.Session().get_credentials()
    if not creds:
        raise RuntimeError("AWS credentials required")
    SigV4Auth(creds.get_frozen_credentials(), "lambda", match[1]).add_auth(req)
    return urllib.request.Request(url, data, dict(req.headers))
