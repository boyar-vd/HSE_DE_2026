"""Создаёт бакет при старте стенда. Повторный запуск безопасен."""

import os
import time
import boto3
from botocore.exceptions import BotoCoreError, ClientError
from botocore.config import Config

client = boto3.client(
    "s3", 
    endpoint_url="http://minio:9000", 
    region_name="us-east-1",
    aws_access_key_id=os.environ["MINIO_ROOT_USER"],
    aws_secret_access_key=os.environ["MINIO_ROOT_PASSWORD"],
    config=Config(
        connect_timeout=3, 
        read_timeout=5, 
        retries={"max_attempts": 1}
    ),
)
for attempt in range(60):
    try:
        client.list_buckets()
        break
    except (BotoCoreError, ClientError):
        if attempt == 59:
            raise
        time.sleep(2)
try:
    client.head_bucket(Bucket="landing-zone")
except ClientError as exc:
    if exc.response["Error"]["Code"] not in ("404", "NoSuchBucket"):
        raise
    client.create_bucket(Bucket="landing-zone")
print("Bucket landing-zone ready")
