"""Object storage behind a Protocol — S3 API (MinIO in dev/on-prem).

Presigned URLs embed the host they were signed for, so downloads are signed
with a client built on s3_public_endpoint_url (the browser/phone-reachable
address), while uploads use the internal endpoint. Untyped-import quarantine:
keep all aioboto3 usage inside this module.
"""

from functools import lru_cache
from typing import Protocol

import aioboto3
from aiobotocore.config import AioConfig
from botocore.exceptions import ClientError

from app.config import get_settings
from app.logging import get_logger

logger = get_logger(__name__)


class StorageBackend(Protocol):
    async def ensure_bucket(self) -> None: ...
    async def upload(self, key: str, data: bytes, content_type: str) -> None: ...
    async def download(self, key: str) -> bytes: ...
    async def presigned_download_url(
        self, key: str, filename: str, content_type: str, *, as_attachment: bool
    ) -> str: ...
    async def delete(self, key: str) -> None: ...


class S3StorageBackend:
    def __init__(self) -> None:
        settings = get_settings()
        self._bucket = settings.s3_bucket
        self._ttl = settings.s3_presign_ttl_seconds
        self._endpoint = settings.s3_endpoint_url
        self._public_endpoint = settings.s3_public_endpoint_url
        self._session = aioboto3.Session(
            aws_access_key_id=settings.s3_access_key_id,
            aws_secret_access_key=settings.s3_secret_access_key,
            region_name=settings.s3_region,
        )
        # MinIO needs path-style addressing (no virtual-host buckets)
        self._config = AioConfig(s3={"addressing_style": "path"})

    async def ensure_bucket(self) -> None:
        async with self._session.client(
            "s3", endpoint_url=self._endpoint, config=self._config
        ) as s3:
            try:
                await s3.head_bucket(Bucket=self._bucket)
            except ClientError:
                await s3.create_bucket(Bucket=self._bucket)
                logger.info("s3_bucket_created", bucket=self._bucket)

    async def upload(self, key: str, data: bytes, content_type: str) -> None:
        async with self._session.client(
            "s3", endpoint_url=self._endpoint, config=self._config
        ) as s3:
            await s3.put_object(Bucket=self._bucket, Key=key, Body=data, ContentType=content_type)

    async def download(self, key: str) -> bytes:
        async with self._session.client(
            "s3", endpoint_url=self._endpoint, config=self._config
        ) as s3:
            resp = await s3.get_object(Bucket=self._bucket, Key=key)
            data: bytes = await resp["Body"].read()
            return data

    async def presigned_download_url(
        self, key: str, filename: str, content_type: str, *, as_attachment: bool
    ) -> str:
        # Signed against the PUBLIC endpoint — a URL signed for the internal
        # host fails signature validation when fetched from a browser/phone.
        # inline → the browser renders it in-tab (needs the right Content-Type);
        # attachment → forces a download.
        disposition = "attachment" if as_attachment else "inline"
        async with self._session.client(
            "s3", endpoint_url=self._public_endpoint, config=self._config
        ) as s3:
            url: str = await s3.generate_presigned_url(
                "get_object",
                Params={
                    "Bucket": self._bucket,
                    "Key": key,
                    "ResponseContentType": content_type,
                    "ResponseContentDisposition": f'{disposition}; filename="{filename}"',
                },
                ExpiresIn=self._ttl,
            )
            return url

    async def delete(self, key: str) -> None:
        async with self._session.client(
            "s3", endpoint_url=self._endpoint, config=self._config
        ) as s3:
            await s3.delete_object(Bucket=self._bucket, Key=key)


@lru_cache
def get_storage_backend() -> StorageBackend:
    backend = get_settings().storage_backend
    if backend == "s3":
        return S3StorageBackend()
    raise ValueError(f"Unknown STORAGE_BACKEND={backend!r} — expected s3")
