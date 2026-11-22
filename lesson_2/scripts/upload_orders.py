"""Внешний источник: готовит CSV и загружает его без запуска задач DAG."""

import argparse
import os
import boto3
from order_data import make_csv, object_key


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-id", default="batch_002")
    args = parser.parse_args()
    key = object_key(args.batch_id)
    client = boto3.client("s3", 
                          endpoint_url="http://minio:9000", 
                          region_name="us-east-1",
                          aws_access_key_id=os.environ["MINIO_ROOT_USER"],
                          aws_secret_access_key=os.environ["MINIO_ROOT_PASSWORD"])
    client.put_object(Bucket="landing-zone", Key=key, Body=make_csv(args.batch_id), ContentType="text/csv")
    print(f"Uploaded=1000 s3://landing-zone/{key}")


if __name__ == "__main__":
    main()
