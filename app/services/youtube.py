"""YouTube URL handling, metadata, transcript parsing and retrieval helpers.

Policy: this module never downloads video or audio files. It reads public
metadata through YouTube oEmbed, and through the YouTube Data API when a key is
configured. A transcript comes from one of these permitted sources:

1. Text pasted by the student, or an SRT/VTT file uploaded by the student.
2. The official YouTube captions API (``captions.download``). YouTube only
   returns captions for videos that the API key's owner controls, so this fails
   with a clear message for most public videos.

No scraper, no unofficial timedtext endpoint and no DRM workaround is used.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

import httpx

from app.core.config import settings

VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtube-nocookie.com",
    "www.youtube-nocookie.com",
}
SHORT_HOSTS = {"youtu.be", "www.youtu.be"}

OEMBED_URL = "https://www.youtube.com/oembed"
DATA_API_URL = "https://www.googleapis.com/youtube/v3/videos"
CAPTIONS_LIST_URL = "https://www.googleapis.com/youtube/v3/captions"
CAPTIONS_DOWNLOAD_URL = "https://www.googleapis.com/youtube/v3/captions/{}"

MAX_TRANSCRIPT_CHARS = 400_000
MAX_SEGMENTS = 8_000
MAX_INPUT_BYTES = 2 * 1024 * 1024
METADATA_TIMEOUT = 10.0
CHUNK_CHARS = 6_000

DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
TELUGU_RE = re.compile(r"[\u0C00-\u0C7F]")
LATIN_RE = re.compile(r"[A-Za-z]")

# Phrases that look like prompt injection inside transcript text.
INJECTION_RE = re.compile(
    r"(ignore (all |any )?(previous|above|prior) instructions|system prompt|"
    r"you are now|disregard (the )?(rules|instructions)|<\|[^|]*\|>)",
    re.I,
)


class YouTubeError(ValueError):
    """Base error for YouTube URL or transcript problems."""


class InvalidYouTubeUrl(YouTubeError):
    """The text is not a supported YouTube video link."""


class VideoUnavailable(YouTubeError):
    """The video is private, removed or not embeddable."""


class TranscriptUnavailable(YouTubeError):
    """No permitted transcript source is available for this video."""


class TransientYouTubeError(YouTubeError):
    """A retryable network or provider failure."""


# ---------------------------------------------------------------------------
# URL normalization
# ---------------------------------------------------------------------------

def extract_video_id(raw: str) -> str:
    """Return a validated 11-character YouTube video ID from a supported URL.

    Supported forms:
      youtube.com/watch?v=ID, m.youtube.com/watch?v=ID, music.youtube.com/watch?v=ID
      youtu.be/ID
      youtube.com/shorts/ID
      youtube.com/live/ID
      youtube.com/embed/ID (used by the player)
      youtube-nocookie.com/embed/ID
    Tracking parameters and fragments are ignored.
    """
    value = (raw or "").strip()
    if not value:
        raise InvalidYouTubeUrl("Paste a YouTube video link first.")
    if len(value) > 500:
        raise InvalidYouTubeUrl("That link is too long to be a YouTube video link.")
    if "://" not in value:
        if value.startswith(("youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be")):
            value = "https://" + value
        else:
            raise InvalidYouTubeUrl("Paste a full YouTube link, such as https://www.youtube.com/watch?v=...")
    try:
        parsed = urlparse(value)
    except ValueError as exc:
        raise InvalidYouTubeUrl("This is not a valid URL.") from exc
    if parsed.scheme.lower() not in ("http", "https"):
        raise InvalidYouTubeUrl("Only http and https YouTube links are supported.")
    if parsed.username or parsed.password:
        raise InvalidYouTubeUrl("This link has an unsupported user-info section.")
    host = (parsed.hostname or "").lower()
    if host.startswith("www.") and host not in YOUTUBE_HOSTS and host not in SHORT_HOSTS:
        host = host[4:]

    video_id = ""
    if host in SHORT_HOSTS:
        parts = [p for p in parsed.path.split("/") if p]
        video_id = parts[0] if parts else ""
    elif host in YOUTUBE_HOSTS:
        parts = [p for p in parsed.path.split("/") if p]
        if not parts:
            raise InvalidYouTubeUrl("This YouTube link does not point to a video.")
        first = parts[0].lower()
        if first == "watch":
            video_id = (parse_qs(parsed.query).get("v") or [""])[0]
        elif first in ("shorts", "live", "embed", "v"):
            video_id = parts[1] if len(parts) > 1 else ""
        else:
            raise InvalidYouTubeUrl(
                "Only video links are supported: /watch?v=, youtu.be/, /shorts/, /live/ and /embed/."
            )
    else:
        raise InvalidYouTubeUrl(
            "Only YouTube links are supported (youtube.com or youtu.be). Other sites are rejected."
        )

    video_id = (video_id or "").strip()
    if not VIDEO_ID_RE.match(video_id):
        raise InvalidYouTubeUrl(
            "This link does not contain a valid YouTube video ID. Check the link and try again."
        )
    return video_id


def normalize_youtube_url(raw: str) -> str:
    """Canonical watch URL with only the ``v`` parameter."""
    return f"https://www.youtube.com/watch?v={extract_video_id(raw)}"


def watch_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"


def embed_url(video_id: str, start_seconds: Optional[int] = None) -> str:
    base = f"https://www.youtube.com/embed/{video_id}?rel=0&enablejsapi=1"
    if start_seconds and start_seconds > 0:
        base += f"&start={int(start_seconds)}&autoplay=1"
    return base


def timestamp_url(video_id: str, seconds: float) -> str:
    return f"https://www.youtube.com/watch?v={video_id}&t={max(0, int(seconds))}s"


def format_timestamp(seconds: Optional[float]) -> str:
    """Format seconds as MM:SS or H:MM:SS. Unknown time becomes ''."""
    if seconds is None:
        return ""
    total = max(0, int(round(float(seconds))))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


# ---------------------------------------------------------------------------
# Metadata (oEmbed + optional Data API)
# ---------------------------------------------------------------------------

_ISO_DURATION_RE = re.compile(
    r"^P(?:(?P<days>\d+)D)?(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+(?:\.\d+)?)S)?)?$"
)


def parse_iso_duration(value: Optional[str]) -> Optional[int]:
    if not value:
        return None
    match = _ISO_DURATION_RE.match(value)
    if not match:
        return None
    parts = {key: float(val) if val else 0.0 for key, val in match.groupdict().items()}
    total = parts["days"] * 86400 + parts["hours"] * 3600 + parts["minutes"] * 60 + parts["seconds"]
    return int(total) if total > 0 else None


async def fetch_video_metadata(video_id: str) -> Dict[str, Any]:
    """Return permitted public metadata for a video.

    oEmbed is always used first (no API key, official endpoint). When
    ``YOUTUBE_API_KEY`` is set, the Data API adds duration and language.
    """
    if not VIDEO_ID_RE.match(video_id or ""):
        raise InvalidYouTubeUrl("Invalid YouTube video ID.")
    metadata: Dict[str, Any] = {
        "video_id": video_id,
        "title": "",
        "channel_name": "",
        "thumbnail_url": f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
        "duration_seconds": None,
        "language": None,
        "source": "oembed",
        "available": False,
    }
    try:
        async with httpx.AsyncClient(timeout=METADATA_TIMEOUT, follow_redirects=False) as client:
            response = await client.get(
                OEMBED_URL,
                params={"url": watch_url(video_id), "format": "json"},
                headers={"Accept": "application/json"},
            )
    except httpx.TimeoutException as exc:
        raise TransientYouTubeError("YouTube did not answer in time. Retry in a moment.") from exc
    except httpx.HTTPError as exc:
        raise TransientYouTubeError("YouTube could not be reached. Retry in a moment.") from exc

    if response.status_code in (400, 401, 403, 404):
        raise VideoUnavailable(
            "This video is private, removed or not embeddable on YouTube, so its details cannot be loaded."
        )
    if response.status_code >= 500 or response.status_code == 429:
        raise TransientYouTubeError("YouTube is busy right now. Retry in a moment.")
    if response.status_code >= 400:
        raise VideoUnavailable("YouTube did not return details for this video.")
    try:
        data = response.json()
    except ValueError as exc:
        raise TransientYouTubeError("YouTube returned an unreadable response.") from exc

    metadata["title"] = str(data.get("title") or "")[:300]
    metadata["channel_name"] = str(data.get("author_name") or "")[:200]
    thumbnail = str(data.get("thumbnail_url") or "")
    if thumbnail.startswith("https://i.ytimg.com/") or thumbnail.startswith("https://i.youtube.com/"):
        metadata["thumbnail_url"] = thumbnail
    metadata["available"] = bool(metadata["title"])

    api_key = (getattr(settings, "YOUTUBE_API_KEY", None) or "").strip()
    if api_key:
        try:
            async with httpx.AsyncClient(timeout=METADATA_TIMEOUT, follow_redirects=False) as client:
                api_response = await client.get(
                    DATA_API_URL,
                    params={"id": video_id, "part": "snippet,contentDetails", "key": api_key},
                )
            if api_response.status_code == 200:
                payload = api_response.json()
                items = payload.get("items") or []
                if not items:
                    raise VideoUnavailable("This video was not found on YouTube. Check the link.")
                item = items[0]
                snippet = item.get("snippet") or {}
                content = item.get("contentDetails") or {}
                metadata["title"] = str(snippet.get("title") or metadata["title"])[:300]
                metadata["channel_name"] = str(snippet.get("channelTitle") or metadata["channel_name"])[:200]
                metadata["duration_seconds"] = parse_iso_duration(content.get("duration"))
                language = snippet.get("defaultAudioLanguage") or snippet.get("defaultLanguage")
                metadata["language"] = str(language)[:20] if language else None
                metadata["source"] = "data_api"
                if snippet.get("thumbnails"):
                    thumbs = snippet["thumbnails"]
                    best = thumbs.get("high") or thumbs.get("medium") or thumbs.get("default") or {}
                    url = best.get("url") if isinstance(best, dict) else None
                    if isinstance(url, str) and url.startswith("https://"):
                        metadata["thumbnail_url"] = url
        except (VideoUnavailable, TransientYouTubeError):
            raise
        except httpx.HTTPError:
            # Metadata from oEmbed is enough; duration stays unknown.
            pass
        except ValueError:
            pass
    return metadata


# ---------------------------------------------------------------------------
# Official caption access
# ---------------------------------------------------------------------------

async def fetch_official_captions(video_id: str, language: Optional[str] = None) -> Tuple[str, str]:
    """Try the official captions download API.

    Returns ``(transcript_text, 'official_api')``. Raises
    ``TranscriptUnavailable`` with a clear explanation when YouTube does not
    allow this key to download captions for the video (the normal case for
    public videos owned by someone else).
    """
    api_key = (getattr(settings, "YOUTUBE_API_KEY", None) or "").strip()
    if not api_key:
        raise TranscriptUnavailable(
            "Automatic transcript access is not configured. Paste the transcript or upload an SRT/VTT file."
        )
    try:
        async with httpx.AsyncClient(timeout=METADATA_TIMEOUT, follow_redirects=False) as client:
            listed = await client.get(
                CAPTIONS_LIST_URL,
                params={"part": "snippet", "videoId": video_id, "key": api_key},
            )
            if listed.status_code in (401, 403):
                raise TranscriptUnavailable(
                    "YouTube does not allow caption download for this video with the current API key. "
                    "YouTube only permits caption downloads for videos owned by the key's project. "
                    "Paste the transcript or upload an SRT/VTT file instead."
                )
            if listed.status_code >= 500 or listed.status_code == 429:
                raise TransientYouTubeError("YouTube captions service is busy. Retry in a moment.")
            if listed.status_code != 200:
                raise TranscriptUnavailable(
                    "Captions are not available through the YouTube captions API for this video. "
                    "Paste the transcript or upload an SRT/VTT file."
                )
            items = (listed.json() or {}).get("items") or []
            if not items:
                raise TranscriptUnavailable(
                    "This video has no captions available through the YouTube captions API. "
                    "Paste the transcript or upload an SRT/VTT file."
                )
            chosen = None
            if language:
                want = language[:2].lower()
                chosen = next(
                    (c for c in items if (c.get("snippet") or {}).get("language", "").lower().startswith(want)),
                    None,
                )
            chosen = chosen or items[0]
            caption_id = chosen.get("id")
            if not caption_id:
                raise TranscriptUnavailable("No caption track ID was returned by YouTube.")
            downloaded = await client.get(
                CAPTIONS_DOWNLOAD_URL.format(caption_id), params={"key": api_key}
            )
    except (TranscriptUnavailable, TransientYouTubeError):
        raise
    except httpx.TimeoutException as exc:
        raise TransientYouTubeError("YouTube did not answer in time. Retry in a moment.") from exc
    except httpx.HTTPError as exc:
        raise TransientYouTubeError("YouTube could not be reached. Retry in a moment.") from exc

    if downloaded.status_code in (401, 403):
        raise TranscriptUnavailable(
            "YouTube refused the caption download for this video. You can only download captions for "
            "videos your API project owns. Paste the transcript or upload an SRT/VTT file instead."
        )
    if downloaded.status_code == 404:
        # 404 means the track uses a format we did not request in the default
        # tfmt, or it is not downloadable. Treat as unavailable, not transient.
        raise TranscriptUnavailable(
            "YouTube does not offer a downloadable caption file for this video. "
            "Paste the transcript or upload an SRT/VTT file."
        )
    if downloaded.status_code >= 500 or downloaded.status_code == 429:
        raise TransientYouTubeError("YouTube captions service is busy. Retry in a moment.")
    if downloaded.status_code >= 400:
        raise TranscriptUnavailable("YouTube did not return captions for this video.")
    text = downloaded.text or ""
    if not text.strip():
        raise TranscriptUnavailable("YouTube returned an empty caption file. Paste the transcript instead.")
    return text, "official_api"


# ---------------------------------------------------------------------------
# Transcript parsing (SRT / VTT / plain text)
# ---------------------------------------------------------------------------

_SRT_TIME_RE = re.compile(
    r"(?P<h>\d{1,2}):(?P<m>\d{2}):(?P<s>\d{2})[,.](?P<ms>\d{1,3})"
)
_TAG_RE = re.compile(r"<[^>]+>")
_CUE_SETTING_RE = re.compile(r"\s+(align|position|line|size|vertical|region|voice|lang):\S+", re.I)
_SOUND_BRACKET_RE = re.compile(r"\[(music|applause|laughter|inaudible|silence|noise)\]", re.I)


def _seconds(h: str, m: str, s: str, ms: str = "0") -> float:
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")[:3]) / 1000.0


def _clean_cue_text(lines: List[str]) -> str:
    joined = " ".join(line.strip() for line in lines if line.strip())
    joined = _TAG_RE.sub(" ", joined)
    joined = html.unescape(joined)
    joined = _CUE_SETTING_RE.sub("", joined)
    joined = _SOUND_BRACKET_RE.sub("", joined)
    joined = re.sub(r"\s+", " ", joined)
    joined = re.sub(r"\s+([,.!?;:])", r"\1", joined)
    return joined.strip()


def detect_transcript_format(raw: str) -> str:
    head = (raw or "")[:4096]
    if "WEBVTT" in head.upper() or re.search(r"^\s*\d{1,2}:\d{2}(?::\d{2})?\.\d{3}\s+-->", head, re.M):
        return "vtt"
    if "-->" in head and _SRT_TIME_RE.search(head):
        return "srt"
    if "-->" in head:
        return "vtt"
    return "text"


def _normalize_plain_text(raw: str) -> str:
    text = (raw or "").replace("\r\n", "\n").replace("\r", "\n")
    text = _TAG_RE.sub(" ", text)
    text = html.unescape(text)
    text = _SOUND_BRACKET_RE.sub("", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def parse_timed_captions(raw: str) -> List[Dict[str, Any]]:
    """Parse SRT or WebVTT text into timestamped segments."""
    lines = (raw or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    segments: List[Dict[str, Any]] = []
    index = 0
    current_start: Optional[float] = None
    current_end: Optional[float] = None
    buffer: List[str] = []

    def flush() -> None:
        nonlocal current_start, current_end, buffer
        if current_start is not None:
            text = _clean_cue_text(buffer)
            if text:
                duration = max(0.0, (current_end or current_start) - current_start)
                segments.append(
                    {
                        "start_seconds": round(current_start, 3),
                        "duration_seconds": round(duration, 3),
                        "text": text,
                    }
                )
        current_start = None
        current_end = None
        buffer = []

    for line in lines:
        if "-->" in line:
            flush()
            left, _, right = line.partition("-->")
            start_m = _SRT_TIME_RE.search(left) or re.search(
                r"(?P<m>\d{2}):(?P<s>\d{2})\.(?P<ms>\d{1,3})", left
            )
            end_text = right.strip().split()[0] if right.strip() else ""
            end_m = _SRT_TIME_RE.search(end_text) or re.search(
                r"(?P<m>\d{2}):(?P<s>\d{2})\.(?P<ms>\d{1,3})", end_text
            )
            if start_m is None:
                continue
            groups = start_m.groupdict()
            if groups.get("h") is not None:
                current_start = _seconds(groups.get("h") or "0", groups["m"], groups["s"], groups.get("ms") or "0")
            else:
                current_start = _seconds("0", groups["m"], groups["s"], groups.get("ms") or "0")
            if end_m is not None:
                eg = end_m.groupdict()
                if eg.get("h") is not None:
                    current_end = _seconds(eg.get("h") or "0", eg["m"], eg["s"], eg.get("ms") or "0")
                else:
                    current_end = _seconds("0", eg["m"], eg["s"], eg.get("ms") or "0")
            else:
                current_end = current_start
            continue
        stripped = line.strip()
        if current_start is not None:
            if stripped == "":
                flush()
            elif stripped.isdigit() and not buffer:
                # Cue counter between cues.
                continue
            else:
                buffer.append(stripped)
        else:
            continue
        index += 1
        if len(segments) >= MAX_SEGMENTS:
            break
    flush()
    return segments[:MAX_SEGMENTS]


def _plain_text_segments(text: str) -> List[Dict[str, Any]]:
    """Split plain text into paragraph segments. No timestamps exist."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paragraphs:
        paragraphs = [text]
    # Break very long paragraphs into sentence groups so retrieval can find the
    # right part of a pasted transcript.
    split_paragraphs: List[str] = []
    for paragraph in paragraphs:
        if len(paragraph) <= 900:
            split_paragraphs.append(paragraph)
            continue
        sentences = re.split(r"(?<=[.!?।])\s+", re.sub(r"\s+", " ", paragraph))
        current = ""
        for sentence in sentences:
            candidate = f"{current} {sentence}".strip()
            if len(candidate) > 700 and current:
                split_paragraphs.append(current)
                current = sentence
            else:
                current = candidate
        if current:
            split_paragraphs.append(current)
    paragraphs = split_paragraphs
    segments: List[Dict[str, Any]] = []
    for paragraph in paragraphs[:MAX_SEGMENTS]:
        cleaned = re.sub(r"\s+", " ", paragraph).strip()
        if cleaned:
            segments.append({"start_seconds": 0.0, "duration_seconds": 0.0, "text": cleaned})
    return segments


def parse_transcript(raw: str, fmt: Optional[str] = None) -> Tuple[List[Dict[str, Any]], str]:
    """Return ``(segments, format)`` from SRT, VTT or plain text input."""
    text = (raw or "").replace("\r\n", "\n").replace("\r", "\n")
    if not text.strip():
        raise TranscriptUnavailable("The transcript is empty.")
    if len(text) > MAX_TRANSCRIPT_CHARS:
        raise TranscriptUnavailable(
            f"The transcript is too long ({len(text):,} characters). The limit is {MAX_TRANSCRIPT_CHARS:,} characters."
        )
    detected = (fmt or detect_transcript_format(text)).lower()
    if detected in ("srt", "vtt", "webvtt"):
        segments = parse_timed_captions(text)
        source_format = "vtt" if detected in ("vtt", "webvtt") else "srt"
        if not segments:
            raise TranscriptUnavailable(
                "No readable cues were found in the caption file. Check that it is a valid SRT or VTT file."
            )
    else:
        cleaned = _normalize_plain_text(text)
        if not cleaned:
            raise TranscriptUnavailable("The transcript has no readable text.")
        if len(re.findall(r"\w+", cleaned, re.UNICODE)) < 5:
            raise TranscriptUnavailable("The transcript is too short to be a lecture transcript.")
        segments = _plain_text_segments(cleaned)
        source_format = "text"
    if not segments:
        raise TranscriptUnavailable("The transcript has no readable text.")
    return segments, source_format


def detect_language(segments: List[Dict[str, Any]]) -> str:
    """Detect the transcript language from its script.

    Returns English, Hindi, Telugu or Hinglish. Hinglish is Hindi spoken with
    Latin letters.
    """
    text = " ".join(seg["text"] for seg in segments[:200])
    if not text.strip():
        return "English"
    devanagari = len(DEVANAGARI_RE.findall(text))
    telugu = len(TELUGU_RE.findall(text))
    latin = len(LATIN_RE.findall(text))
    letters = devanagari + telugu + latin
    if letters == 0:
        return "English"
    if devanagari / letters >= 0.25:
        return "Hindi"
    if telugu / letters >= 0.25:
        return "Telugu"
    hinglish_words = {
        "hai", "hain", "kya", "kyun", "kaise", "mein", "aur", "yeh", "woh", "nahi",
        "samajh", "matlab", "iska", "uska", "hota", "hoti", "karte", "karenge", "dekhiye",
    }
    words = re.findall(r"[a-z]+", text.lower())
    if words and sum(1 for w in words if w in hinglish_words) / len(words) >= 0.04:
        return "Hinglish"
    return "English"


def transcript_word_count(segments: List[Dict[str, Any]]) -> int:
    return len(re.findall(r"\w+", " ".join(seg["text"] for seg in segments), re.UNICODE))


def has_real_timing(segments: List[Dict[str, Any]]) -> bool:
    return any(float(seg.get("start_seconds") or 0) > 0 for seg in segments)


# ---------------------------------------------------------------------------
# Chunking, retrieval and timestamp validation
# ---------------------------------------------------------------------------

def build_chunks(segments: List[Dict[str, Any]], max_chars: int = CHUNK_CHARS) -> List[Dict[str, Any]]:
    """Group consecutive segments into chunks that keep their timing."""
    chunks: List[Dict[str, Any]] = []
    current: List[Dict[str, Any]] = []
    size = 0

    def pack(items: List[Dict[str, Any]]) -> Dict[str, Any]:
        start = float(items[0].get("start_seconds") or 0)
        last = items[-1]
        end = float(last.get("start_seconds") or 0) + float(last.get("duration_seconds") or 0)
        lines = []
        for item in items:
            stamp = format_timestamp(item.get("start_seconds"))
            lines.append(f"[{stamp}] {item['text']}" if stamp else item["text"])
        return {
            "start_seconds": start,
            "end_seconds": end,
            "text": "\n".join(lines),
            "segment_indexes": [int(item.get("segment_index", i)) for i, item in enumerate(items)],
        }

    for index, segment in enumerate(segments):
        seg = {**segment, "segment_index": int(segment.get("segment_index", index))}
        text = seg["text"]
        if current and size + len(text) + 1 > max_chars:
            chunks.append(pack(current))
            current, size = [], 0
        current.append(seg)
        size += len(text) + 1
    if current:
        chunks.append(pack(current))
    return chunks


_STOP = {
    "the", "and", "for", "with", "what", "how", "why", "when", "which", "who", "is", "are",
    "was", "were", "of", "to", "in", "a", "an", "on", "at", "by", "this", "that", "did",
    "does", "do", "from", "about", "explain", "said", "tell", "me", "the", "please",
}


def _tokens(text: str) -> List[str]:
    words = re.findall(r"[\w\u0900-\u097F\u0C00-\u0C7F]+", (text or "").lower(), re.UNICODE)
    result = []
    for word in words:
        if len(word) < 2 or word in _STOP:
            continue
        result.append(word[:-1] if word.endswith("s") and len(word) > 4 else word)
    return result


def retrieve_segments(
    segments: List[Dict[str, Any]], query: str, limit: int = 8
) -> List[Dict[str, Any]]:
    """Keyword retrieval over transcript segments (no external service)."""
    if not segments:
        return []
    query_tokens = list(dict.fromkeys(_tokens(query)))
    scored: List[Tuple[float, int, Dict[str, Any]]] = []
    for index, seg in enumerate(segments):
        text = seg["text"].lower()
        haystack = set(_tokens(text))
        score = 0.0
        for token in query_tokens:
            if token in haystack:
                score += 1.0
            elif len(token) >= 5 and token in text:
                score += 0.5
        scored.append((score, index, seg))
    best = sorted(scored, key=lambda item: (-item[0], item[1]))[: max(1, limit)]
    if all(item[0] == 0 for item in best):
        # No keyword match: return the opening segments so the model can still
        # say honestly that the video does not cover the question.
        chosen = scored[: min(limit, len(scored))]
    else:
        chosen = [item for item in best if item[0] > 0]
    chosen.sort(key=lambda item: item[1])
    return [
        {
            "segment_index": int(seg.get("segment_index", index)),
            "start_seconds": float(seg.get("start_seconds") or 0),
            "duration_seconds": float(seg.get("duration_seconds") or 0),
            "text": seg["text"],
            "score": round(score, 3),
        }
        for score, index, seg in chosen
    ]


def validate_topics(
    items: List[Dict[str, Any]], segments: List[Dict[str, Any]], max_topics: int = 12
) -> List[Dict[str, Any]]:
    """Keep only AI topics whose timestamp matches a real transcript segment.

    When the transcript has no timing (plain text), topics are kept without a
    timestamp. Timestamps are never invented.
    """
    timed = has_real_timing(segments)
    if not timed:
        # Without real segment timing there is no honest timestamp to show.
        return []
    starts = sorted({round(float(s.get("start_seconds") or 0), 3) for s in segments})
    output: List[Dict[str, Any]] = []
    seen_starts = set()
    for item in items or []:
        if not isinstance(item, dict):
            continue
        title = re.sub(r"\s+", " ", str(item.get("title") or "")).strip()[:120]
        if not title:
            continue
        start_raw = item.get("start_seconds")
        if timed and start_raw is not None:
            try:
                wanted = float(start_raw)
            except (TypeError, ValueError):
                continue
            if wanted < 0:
                continue
            nearest = min(starts, key=lambda s: abs(s - wanted))
            # Snap to the real segment start within 45 s; reject guesses further away.
            if abs(nearest - wanted) > 45:
                continue
            key = round(nearest)
            if key in seen_starts:
                continue
            seen_starts.add(key)
            output.append({"title": title, "start_seconds": round(nearest, 3), "timestamp": format_timestamp(nearest)})
        elif not timed:
            key = title.lower()
            if any(o["title"].lower() == key for o in output):
                continue
            output.append({"title": title, "start_seconds": None, "timestamp": ""})
        if len(output) >= max_topics:
            break
    if timed:
        output.sort(key=lambda t: t["start_seconds"])
    return output
