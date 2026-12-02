"""Work out which way up a photographed question paper is.

Text reading sideways produces almost no horizontal structure: every pixel row
of a rotated page contains slivers of many letters, so the row-ink profile is
nearly flat. Aligning the page with the text rows makes that profile strongly
periodic, so the rotation whose result has the strongest row profile tells us
which *pair* of orientations is upright-ish.

Row structure alone cannot say which of the pair is the right way up (an
upside-down page has the mirror profile of an upright one). That last decision
needs reading evidence, so the caller can pass an OCR probe: each candidate is
differenced by how much text OCR recovers, and a clear winner is chosen. This
runs only inside the OCR path, where the engine is already loaded.

Without a probe the page is left as it is (rotation 0) and the result says the
direction is unverified. Guessing a 180° turn would hide every question; an
unrotated page is visible and fixable.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

import numpy as np
from PIL import Image

from app.services.image_pipeline import cv2, rotate

CANDIDATE_ANGLES = (0, 90, 180, 270)

# Below this how-much-better margin the page has no clearly horizontal text
# (blank page, graphics, or a photo taken at an angle too steep to judge).
MIN_STRUCTURE_MARGIN = 1.15

# How much more text the winning candidate must recover before a direction is
# chosen on OCR evidence alone.
MIN_PROBE_MARGIN = 0.10


def _ink(img: Image.Image, max_side: int = 1400) -> np.ndarray:
    """Binary ink mask (text dark), capped so scoring stays cheap."""
    w, h = img.size
    if max(w, h) > max_side:
        scale = max_side / max(w, h)
        img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))))
    gray = np.asarray(img.convert("L"))

    if cv2 is not None:
        _, mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        return mask > 0

    # Pillow-only: assume dark text on a light page.
    return gray < int(np.percentile(gray, 35))


def text_line_structure(ink: np.ndarray) -> float:
    """How periodic the horizontal ink profile is (text rows score high)."""
    mass = float(ink.sum())
    if mass < 0.002 * ink.size:
        return 0.0
    rows = ink.sum(axis=1).astype(np.float64)
    # Coefficient of variation: independent of page size and ink amount.
    return float(rows.std() / (rows.mean() + 1e-6))


def _probe(ocr_probe: Callable[[Image.Image], float], img: Image.Image) -> float:
    try:
        return float(ocr_probe(img))
    except Exception:  # noqa: BLE001 - a failed probe is simply no evidence
        return 0.0


def _less_rotation(a: int, b: int) -> int:
    """Of two 180°-apart angles, the one needing the smaller turn."""
    return a if min(a, 360 - a) <= min(b, 360 - b) else b


def detect_orientation(
    img: Image.Image,
    ocr_probe: Optional[Callable[[Image.Image], float]] = None,
) -> Dict[str, Any]:
    """Choose the clockwise rotation that puts the page upright.

    Returns ``{"rotation": int, "confidence": float, "method": str, "notes": [...]}``.
    ``rotation`` is one of 0/90/180/270 and is applied clockwise by the caller.
    """
    scores = {angle: text_line_structure(_ink(rotate(img, angle))) for angle in CANDIDATE_ANGLES}
    notes: List[str] = []

    best = max(CANDIDATE_ANGLES, key=lambda angle: scores[angle])
    pair = (best, (best + 180) % 360)
    others = [angle for angle in CANDIDATE_ANGLES if angle not in pair]
    margin = scores[best] / (max(scores[angle] for angle in others) + 1e-6)

    if margin < MIN_STRUCTURE_MARGIN:
        notes.append("no clearly horizontal text found; page kept as sent")
        return {"rotation": 0, "confidence": 0.2, "method": "inconclusive", "notes": notes}

    default = _less_rotation(*pair)
    alternate = pair[1] if default == pair[0] else pair[0]

    if ocr_probe is not None:
        default_text = _probe(ocr_probe, rotate(img, default))
        alternate_text = _probe(ocr_probe, rotate(img, alternate))
        strongest = max(default_text, alternate_text)
        if strongest > 0:
            winner = default if default_text >= alternate_text else alternate
            difference = abs(default_text - alternate_text) / strongest
            if difference >= MIN_PROBE_MARGIN:
                notes.append(
                    f"direction confirmed by OCR ({int(round(strongest))} characters read)"
                )
                return {"rotation": winner,
                        "confidence": round(min(0.95, 0.6 + difference), 2),
                        "method": "text-line profile + OCR probe",
                        "notes": notes}
        notes.append("OCR could not confirm which way up the page is; used the smaller turn")

    return {"rotation": default,
            "confidence": round(min(0.7, 0.35 + 0.1 * (margin - 1)), 2),
            "method": "text-line profile",
            "notes": notes}
