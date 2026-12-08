"""Org-isolated S3 / SeaweedFS & POSIX object archive enforcing strict tenant prefixes."""

from __future__ import annotations

import hashlib
import hmac
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

import httpx

_SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def build_org_object_key(
    *, org_id: str, site_id: str, robot_id: str, filename: str
) -> str:
    """Construct immutable `orgs/{org_id}/sites/{site_id}/robots/{robot_id}/{file}` key."""
    for label, val in (
        ("org_id", org_id),
        ("site_id", site_id),
        ("robot_id", robot_id),
        ("filename", filename),
    ):
        if not _SAFE_SEGMENT_RE.match(val) or ".." in val:
            raise ValueError(f"Unsafe tenant object key segment in {label}: {val!r}")
    return f"orgs/{org_id}/sites/{site_id}/robots/{robot_id}/{filename}"


def assert_key_belongs_to_org(*, object_key: str, expected_org_id: str) -> None:
    """Block cross-tenant object reads or directory traversal unconditionally."""
    prefix = f"orgs/{expected_org_id}/"
    if not object_key.startswith(prefix) or ".." in object_key:
        raise PermissionError(
            f"Tenant isolation blocked access to {object_key!r} for org={expected_org_id!r}"
        )


@dataclass(frozen=True)
class S3SigV4Config:
    endpoint_url: str
    bucket: str
    region: str = "us-east-1"
    access_key: str | None = None
    secret_key: str | None = None


def _sign_v4_headers(
    *,
    method: str,
    host: str,
    canonical_uri: str,
    payload: bytes,
    cfg: S3SigV4Config,
) -> dict[str, str]:
    now = datetime.now(UTC)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = now.strftime("%Y%m%d")
    payload_hash = hashlib.sha256(payload).hexdigest()
    headers = {
        "host": host,
        "x-amz-content-sha256": payload_hash,
        "x-amz-date": amz_date,
    }
    if not cfg.access_key or not cfg.secret_key:
        return {"x-amz-content-sha256": payload_hash}

    signed_headers = "host;x-amz-content-sha256;x-amz-date"
    canonical_headers = "".join(f"{k}:{headers[k]}\n" for k in signed_headers.split(";"))
    canonical_req = "\n".join(
        [method, canonical_uri, "", canonical_headers, signed_headers, payload_hash]
    )
    scope = f"{date_stamp}/{cfg.region}/s3/aws4_request"
    str_to_sign = "\n".join(
        [
            "AWS4-HMAC-SHA256",
            amz_date,
            scope,
            hashlib.sha256(canonical_req.encode("utf-8")).hexdigest(),
        ]
    )

    def _hmac(key: bytes, msg: str) -> bytes:
        return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()

    k_date = _hmac(f"AWS4{cfg.secret_key}".encode(), date_stamp)
    k_region = _hmac(k_date, cfg.region)
    k_service = _hmac(k_region, "s3")
    k_signing = _hmac(k_service, "aws4_request")
    signature = hmac.new(k_signing, str_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

    return {
        "x-amz-content-sha256": payload_hash,
        "x-amz-date": amz_date,
        "Authorization": (
            f"AWS4-HMAC-SHA256 Credential={cfg.access_key}/{scope}, "
            f"SignedHeaders={signed_headers}, Signature={signature}"
        ),
    }


class OrgIsolatedObjectArchive:
    """S3-compatible (SeaweedFS/MinIO) or local POSIX archive scoped by org prefix."""

    def __init__(
        self,
        *,
        s3: S3SigV4Config | None = None,
        posix_root: Path | None = None,
    ) -> None:
        self._s3 = s3
        self._posix_root = posix_root
        if self._posix_root is not None:
            self._posix_root.mkdir(parents=True, exist_ok=True)

    async def put_object(
        self,
        *,
        caller_org_id: str,
        site_id: str,
        robot_id: str,
        filename: str,
        data: bytes,
    ) -> str:
        key = build_org_object_key(
            org_id=caller_org_id,
            site_id=site_id,
            robot_id=robot_id,
            filename=filename,
        )
        assert_key_belongs_to_org(object_key=key, expected_org_id=caller_org_id)

        if self._posix_root is not None and self._s3 is None:
            dest = self._posix_root / key
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            return f"file://{dest}"

        assert self._s3 is not None
        base = self._s3.endpoint_url.rstrip("/")
        uri_path = f"/{self._s3.bucket}/{quote(key, safe='/')}"
        host = httpx.URL(base).netloc.decode("ascii")
        hdrs = _sign_v4_headers(
            method="PUT", host=host, canonical_uri=uri_path, payload=data, cfg=self._s3
        )
        async with httpx.AsyncClient(trust_env=False, timeout=10.0) as client:
            resp = await client.put(f"{base}{uri_path}", content=data, headers=hdrs)
            resp.raise_for_status()
        return f"s3://{self._s3.bucket}/{key}"

    async def get_object(self, *, caller_org_id: str, object_key: str) -> bytes:
        assert_key_belongs_to_org(object_key=object_key, expected_org_id=caller_org_id)
        if self._posix_root is not None and self._s3 is None:
            target = (self._posix_root / object_key).resolve()
            if not str(target).startswith(str(self._posix_root.resolve())):
                raise PermissionError("Path escape blocked")
            return target.read_bytes()

        assert self._s3 is not None
        base = self._s3.endpoint_url.rstrip("/")
        uri_path = f"/{self._s3.bucket}/{quote(object_key, safe='/')}"
        host = httpx.URL(base).netloc.decode("ascii")
        hdrs = _sign_v4_headers(
            method="GET", host=host, canonical_uri=uri_path, payload=b"", cfg=self._s3
        )
        async with httpx.AsyncClient(trust_env=False, timeout=10.0) as client:
            resp = await client.get(f"{base}{uri_path}", headers=hdrs)
            resp.raise_for_status()
            return resp.content

    async def ensure_s3_bucket(self) -> None:
        if self._s3 is None:
            return
        base = self._s3.endpoint_url.rstrip("/")
        uri_path = f"/{self._s3.bucket}"
        host = httpx.URL(base).netloc.decode("ascii")
        hdrs = _sign_v4_headers(
            method="PUT", host=host, canonical_uri=uri_path, payload=b"", cfg=self._s3
        )
        async with httpx.AsyncClient(trust_env=False, timeout=5.0) as client:
            resp = await client.put(f"{base}{uri_path}", headers=hdrs)
            if resp.status_code not in {200, 204, 409}:
                resp.raise_for_status()
