"""Storage for saved study reports.

Supabase Storage is the production backend. Local storage is the development
fallback. Both return a time-limited download link; links are generated fresh
when the client asks for the job, so they cannot be shared forever.
"""

import asyncio
import logging
import time
from pathlib import Path
from typing import Any, Dict, Optional

from app.core.config import settings
from app.utils.security import generate_signed_url

logger = logging.getLogger(__name__)

REPORT_PREFIX = "reports"


def report_bucket() -> str:
    return getattr(settings, "SUPABASE_REPORT_BUCKET", None) or "study-reports"


def report_ttl() -> int:
    return int(getattr(settings, "REPORT_URL_TTL_SECONDS", 900) or 900)


def object_key(job_id: str) -> str:
    return f"{REPORT_PREFIX}/{job_id}.pdf"


def _local_path(key: str) -> Path:
    return Path(settings.LOCAL_STORAGE_PATH or "./storage") / key


def _ensure_bucket(admin, bucket: str) -> None:
    """Create the private report bucket when the project does not have it."""
    try:
        existing = admin.storage.list_buckets() or []
        names = {
            (b.get("name") if isinstance(b, dict) else getattr(b, "name", None))
            for b in existing
        }
    except Exception:
        logger.warning("Could not list Supabase buckets; trying the upload anyway", exc_info=True)
        return
    if bucket in names:
        return
    admin.storage.create_bucket(bucket, options={"public": False})
    logger.info("Created private Supabase bucket %s", bucket)


def _upload_to_supabase(job_id: str, pdf: bytes) -> str:
    """Blocking upload. Creates a private bucket once if it is missing."""
    from app.utils.supabase_client import get_supabase_admin

    admin = get_supabase_admin()
    if admin is None:
        raise RuntimeError("Supabase admin client is not configured")

    bucket = report_bucket()
    key = object_key(job_id)
    _ensure_bucket(admin, bucket)
    storage = admin.storage.from_(bucket)

    def _upload():
        return storage.upload(
            path=key,
            file=pdf,
            file_options={"content-type": "application/pdf", "upsert": "true"},
        )

    try:
        _upload()
    except Exception as exc:  # noqa: BLE001 - only inspect bucket markers
        text = f"{type(exc).__name__} {exc}".lower()
        if "bucket" not in text or ("not found" not in text and "404" not in text):
            raise
        _ensure_bucket(admin, bucket)
        _upload()
    return key


def save_report_pdf(job_id: str, pdf: bytes) -> Dict[str, str]:
    """Store the PDF and return ``{"provider", "key"}``."""
    from app.utils.supabase_client import is_supabase_storage_enabled

    if is_supabase_storage_enabled():
        key = _upload_to_supabase(job_id, pdf)
        return {"provider": "supabase", "key": key}

    key = object_key(job_id)
    path = _local_path(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pdf)
    return {"provider": "local", "key": key}


def _supabase_signed_url(key: str, ttl: int) -> str:
    from app.utils.supabase_client import get_supabase_admin

    admin = get_supabase_admin()
    if admin is None:
        raise RuntimeError("Supabase admin client is not configured")
    result = admin.storage.from_(report_bucket()).create_signed_url(key, ttl)
    if isinstance(result, dict):
        url = result.get("signedURL") or result.get("signedUrl") or result.get("signed_url")
        if url:
            return url
    if isinstance(result, str) and result:
        return result
    raise RuntimeError("Supabase did not return a signed URL")


def signed_url_for_key(key: str, ttl: int) -> str:
    """Signed download URL for a stored object key (Supabase or local)."""
    from app.utils.supabase_client import is_supabase_storage_enabled

    if is_supabase_storage_enabled():
        return _supabase_signed_url(key, ttl)
    raise ValueError("local storage has no direct signed URL")


def local_download_path(key: str) -> Path:
    """Resolve a local report key inside the storage root (no traversal)."""
    root = Path(settings.LOCAL_STORAGE_PATH or "./storage").resolve()
    path = (root / key).resolve()
    if root not in path.parents:
        raise ValueError("Invalid report path")
    return path


async def build_download_link(job: Any) -> Dict[str, Any]:
    """Return ``{"url", "expires_at", "provider"}`` for a finished job."""
    ttl = report_ttl()
    expires_at = int(time.time()) + ttl
    provider = job.storage_provider or "local"
    if provider == "supabase":
        url = await asyncio.to_thread(_supabase_signed_url, job.file_key, ttl)
    else:
        path = f"/api/v1/assistant/reports/{job.job_id}/file"
        url = generate_signed_url(path, ttl)
        expires_at = int(url.split("expires=")[1].split("&")[0])
    return {"url": url, "expires_at": expires_at, "provider": provider, "ttl_seconds": ttl}


async def save_report(job_id: str, pdf: bytes) -> Dict[str, str]:
    return await asyncio.to_thread(save_report_pdf, job_id, pdf)
