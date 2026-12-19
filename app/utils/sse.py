"""Server-sent events helper without process-global state.

``sse_starlette.EventSourceResponse`` keeps one global ``anyio.Event``
(``AppStatus.should_exit_event``) that binds to the first event loop it sees.
Every later event loop (each test, or a reload) then fails with
"Event is bound to a different event loop". This helper writes the same
``data: <payload>\\n\\n`` framing with a plain Starlette StreamingResponse.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any, AsyncIterable, Dict, Optional

from starlette.responses import StreamingResponse

SSE_MEDIA_TYPE = "text/event-stream"


def format_sse(item: Any) -> str:
    """Frame one payload as an SSE event. Strings stay verbatim."""
    if isinstance(item, (dict, list)):
        payload = json.dumps(item, ensure_ascii=False)
    else:
        payload = str(item)
    return f"data: {payload}\n\n"


def sse_response(
    generator: AsyncIterable[Any], headers: Optional[Dict[str, str]] = None
) -> StreamingResponse:
    """Return a streaming SSE response for an async generator of payloads."""

    async def frames():
        try:
            async for item in generator:
                yield format_sse(item)
        except asyncio.CancelledError:
            raise

    merged = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    if headers:
        merged.update(headers)
    return StreamingResponse(frames(), media_type=SSE_MEDIA_TYPE, headers=merged)
