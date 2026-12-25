# Local AWS
LocalStack free local AWS emulation. Run: docker compose --profile aws-local up -d localstack
Endpoint http://localhost:4566, test S3/Lambda/DynamoDB/SQS, no AWS account/credits.

## S3 audit export
LocalStack 3.8.1 pinned community image. Health: `curl.exe http://localhost:4566/_localstack/health` (S3 available; other services lazy-start).
Set in local `.env` (never commit): `LOCALSTACK_ENDPOINT=http://localhost:4566`
Integration test: `pytest -q tests/test_integration.py -k localstack`
Adapter: `app/s3_audit.py` exports audit records as JSON Lines to S3/LocalStack; boto3 lazy import, injectable client for unit tests.
