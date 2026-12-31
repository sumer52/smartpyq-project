"""Exact, opt-in Vercel preview origin for sample-only staging."""

import re

_VERCEL_ORIGIN = re.compile(r"https://[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.vercel\.app")


def with_staging_preview_origin(origins: list[str], environment: str, preview_origin: str) -> list[str]:
    """Preserve every configured origin and add at most one exact staging origin.

    Never introduce wildcard CORS or change the production allowlist. Invalid
    configuration fails closed without disabling previously configured origins.
    """
    result = list(origins)
    if environment == "staging":
        origin = (preview_origin or "").strip().rstrip("/")
        if _VERCEL_ORIGIN.fullmatch(origin) and origin not in result:
            result.append(origin)
    return result
