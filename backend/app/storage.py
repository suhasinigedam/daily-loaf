"""Where bill PDFs live: a private S3 bucket. Downloads use short-lived presigned links."""

from typing import Any, Protocol

import boto3
from botocore.config import Config

from app.config import Settings


class BillStore(Protocol):
    def put(self, key: str, data: bytes) -> None: ...
    def get(self, key: str) -> bytes: ...
    def presigned_url(self, key: str, expires_seconds: int = 300) -> str: ...


def s3_client(endpoint_url: str | None = None, region: str = "eu-central-1") -> Any:
    # Signature v4 everywhere, so links behave the same locally (moto) and on AWS.
    return boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        region_name=region,
        config=Config(signature_version="s3v4"),
    )


class S3BillStore:
    def __init__(self, bucket: str, client: Any) -> None:
        self.bucket = bucket
        self.client = client

    def put(self, key: str, data: bytes) -> None:
        self.client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=data,
            ContentType="application/pdf",
            ServerSideEncryption="AES256",
        )

    def get(self, key: str) -> bytes:
        body: bytes = self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        return body

    def presigned_url(self, key: str, expires_seconds: int = 300) -> str:
        url: str = self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": key},
            ExpiresIn=expires_seconds,
        )
        return url


def make_bill_store(settings: Settings) -> S3BillStore:
    return S3BillStore(
        settings.bills_bucket, s3_client(settings.s3_endpoint_url, settings.aws_region)
    )
