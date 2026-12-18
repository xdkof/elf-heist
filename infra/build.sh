#!/bin/sh
# Builds build/lambda.zip for Lambda python3.12 x86_64. boto3 is already in the runtime.
set -e
cd "$(dirname "$0")/.."
rm -rf build
mkdir -p build/pkg
"${PIP:-.venv/bin/pip}" install -q --target build/pkg --python-version 3.12 --implementation cp \
  --platform manylinux2014_x86_64 --platform manylinux_2_28_x86_64 --only-binary=:all: \
  'strands-agents[openai]==1.70.0' cedarpy==4.12.2
rm -rf build/pkg/boto3 build/pkg/botocore build/pkg/s3transfer
cp -r agents backend policies shared build/pkg/
find build/pkg -name __pycache__ -exec rm -rf {} +
(cd build/pkg && zip -qr ../lambda.zip .)
du -sh build/pkg build/lambda.zip
