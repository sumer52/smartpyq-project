"""Shared database connection handling for runtime and Alembic."""
import ssl

from sqlalchemy.engine import URL, make_url


def is_neon_url(url: URL | str) -> bool:
    parsed = make_url(url)
    return bool(parsed.host and parsed.host.lower().endswith(".neon.tech"))


def prepare_async_connection(raw_url: str) -> tuple[URL, dict]:
    """Normalize an async URL; enforce verified TLS for a direct Neon endpoint.

    asyncpg 0.30 does not accept libpq's channel_binding/sslmode keyword
    arguments. Neon recommends full certificate and hostname verification for
    clients without channel binding. Use a verifying SSLContext, never a
    non-verifying ssl=require connection or PgBouncer transaction endpoint.
    """
    url = make_url(raw_url)
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+asyncpg")
    elif url.drivername == "sqlite":
        url = url.set(drivername="sqlite+aiosqlite")

    if not is_neon_url(url):
        return url, {}

    if url.drivername != "postgresql+asyncpg":
        raise ValueError("Neon requires PostgreSQL asyncpg")
    if "-pooler." in (url.host or "").lower():
        raise ValueError("Use the direct Neon endpoint; SmartPYQ pools connections locally")
    if set(url.query) - {"sslmode", "channel_binding"}:
        raise ValueError("Unexpected Neon connection URL parameters")
    if url.query.get("sslmode") not in (None, "require", "verify-ca", "verify-full"):
        raise ValueError("Neon requires verified TLS")
    if url.query.get("channel_binding") not in (None, "require", "prefer", "disable"):
        raise ValueError("Invalid Neon channel-binding setting")

    tls = ssl.create_default_context()
    tls.minimum_version = ssl.TLSVersion.TLSv1_2
    # create_default_context verifies the operating system's trusted CAs and
    # the hostname. These checks substitute for unavailable channel binding.
    url = url.difference_update_query(["sslmode", "channel_binding"])
    return url, {"ssl": tls, "timeout": 30, "command_timeout": 30}
