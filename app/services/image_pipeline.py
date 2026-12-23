"""Turn a phone photograph of a question paper into something OCR can read.

Everything here works on an in-memory image: callers keep the uploaded
original untouched, so a paper can always be opened exactly as it was sent.
The pipeline is deliberately conservative — it corrects geometry and lighting
that demonstrably hurt reading, and never invents content:

* EXIF orientation is honoured first (``load_image``).
* The page is located and perspective-corrected only when a confident
  quadrilateral is found; a tight crop is left alone.
* Fine skew is removed by rotating the ink profile until text lines are
  sharpest.
* Lighting is evened out, contrast lifted and the result is lightly
  sharpened. Nothing is upscaled or hallucinated.

OpenCV is optional at runtime: without it, orientation/lighting steps still
run through Pillow and the geometric steps are skipped, so a host that cannot
install OpenCV keeps its previous behaviour instead of failing uploads.
"""

from __future__ import annotations

import io
import math
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageOps

try:  # pragma: no cover - exercised implicitly by the tests
    import cv2
    from app.core.config import settings
    if settings.ENV == "production":
        cv2.setNumThreads(1)
except Exception:  # noqa: BLE001 - optional dependency
    cv2 = None  # type: ignore[assignment]


# A 40MP phone photo costs ~120MB as RGB. Above this the upload is rejected
# rather than risking a decompression bomb on a small instance.
MAX_PIXELS = 40_000_000

# Working size for analysis. Big enough for OCR on printed text, small enough
# that the ONNX detector stays inside the memory budget of a small worker.
MAX_SIDE = 2400

# Blur thresholds on the variance of the Laplacian (measured after capping the
# long side at 1000px, so the numbers are comparable across photos).
BLUR_POOR = 60.0
BLUR_FAIR = 150.0


class ImageTooLarge(ValueError):
    """The decoded image exceeds MAX_PIXELS."""


@dataclass
class ImageMetrics:
    """What the pipeline did to a page, and how readable the source was."""

    width: int = 0
    height: int = 0
    blur_score: float = 0.0
    brightness: float = 0.0
    contrast: float = 0.0
    skew_angle: float = 0.0
    rotation_applied: int = 0
    orientation_confidence: float = 0.0
    orientation_method: str = ""
    document_detected: bool = False
    perspective_corrected: bool = False
    enhanced: bool = False
    quality: str = "unknown"
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def opencv_available() -> bool:
    return cv2 is not None


# ─── Loading ─────────────────────────────────────────────────────────────────

def load_image(source: Any) -> Image.Image:
    """Load a path or bytes into an RGB image with EXIF rotation applied."""
    if isinstance(source, Image.Image):
        img = source
    elif isinstance(source, (bytes, bytearray)):
        img = Image.open(io.BytesIO(source))
    else:
        img = Image.open(source)

    if img.width * img.height > MAX_PIXELS:
        raise ImageTooLarge(
            f"Image is {img.width}x{img.height} pixels; the limit is "
            f"{MAX_PIXELS // 1_000_000} megapixels. Please upload a smaller photo."
        )

    # JPEG draft reduces decoding memory for large phone photos; resize
    # before RGB conversion/EXIF rotation/array allocation. Work on a copy
    # if the input is an already-decoded PIL object; never modify disk files.
    if max(img.size) > MAX_SIDE:
        if getattr(img, "format", None) == "JPEG":
            img.draft("RGB", (MAX_SIDE, MAX_SIDE))
        img = _cap(img)
    else:
        img = img.copy()
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        # Flatten transparency onto white: transparent phone screenshots would
        # otherwise turn black and read as one giant ink blob.
        img = img.convert("RGBA")
        background = Image.new("RGB", img.size, (255, 255, 255))
        background.paste(img, mask=img.split()[3])
        return background
    return img.convert("RGB")


def _cap(img: Image.Image, max_side: int = MAX_SIDE) -> Image.Image:
    w, h = img.size
    if max(w, h) <= max_side:
        return img
    scale = max_side / max(w, h)
    return img.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.LANCZOS)


def _to_gray(img: Image.Image) -> np.ndarray:
    return np.asarray(img.convert("L"))


# ─── Quality assessment ──────────────────────────────────────────────────────

def assess_quality(img: Image.Image) -> Dict[str, Any]:
    """Blur, exposure and contrast of the page, with a coarse readability label.

    A blurry source is reported, not "fixed": sharpening cannot recover detail
    that the camera never captured, and pretending otherwise would make the
    extraction review screen lie to the user.
    """
    small = _cap(img, 1000)
    gray = _to_gray(small).astype(np.float32)

    if cv2 is not None:
        blur = float(cv2.Laplacian(gray, cv2.CV_32F).var())
    else:  # Pillow-only fallback: high-frequency energy via a difference image.
        from PIL import ImageFilter
        edges = np.asarray(small.convert("L").filter(ImageFilter.FIND_EDGES)).astype(np.float32)
        blur = float(edges.var()) * 4.0

    # A page is mostly paper, so whole-image averages say little: a clean white
    # scan and a washed-out photo both average ~250. Compare paper with ink.
    ink_pixels = gray < 160
    ink_fraction = float(ink_pixels.mean())
    if ink_fraction >= 0.001:
        paper = float(np.median(gray[~ink_pixels])) if (~ink_pixels).any() else 255.0
        ink = float(np.median(gray[ink_pixels]))
        contrast = paper - ink
    else:
        contrast = 0.0  # nothing that looks like printed text
    brightness = float(np.median(gray))

    if blur < BLUR_POOR or contrast < 55 or ink_fraction < 0.001:
        quality = "poor"
    elif blur < BLUR_FAIR or contrast < 110:
        quality = "fair"
    else:
        quality = "good"

    return {
        "blur_score": round(blur, 1),
        "brightness": round(brightness, 1),
        "contrast": round(contrast, 1),
        "quality": quality,
    }


# ─── Geometry ────────────────────────────────────────────────────────────────

def _order_quad(points: np.ndarray) -> np.ndarray:
    """Order four corners as top-left, top-right, bottom-right, bottom-left."""
    pts = points.reshape(4, 2).astype(np.float32)
    ordered = np.zeros((4, 2), dtype=np.float32)
    sums = pts.sum(axis=1)
    diffs = np.diff(pts, axis=1).reshape(-1)
    ordered[0] = pts[np.argmin(sums)]   # top-left has the smallest x+y
    ordered[2] = pts[np.argmax(sums)]   # bottom-right the largest
    ordered[1] = pts[np.argmin(diffs)]  # top-right has the smallest x-y
    ordered[3] = pts[np.argmax(diffs)]
    return ordered


def find_document_quad(img: Image.Image) -> Optional[np.ndarray]:
    """Find the paper's four corners, or None when the page fills the frame.

    Requires OpenCV. The contour must cover at least 30% of the frame and be a
    convex quadrilateral; anything less confident is skipped on purpose —
    a wrong warp is much worse for OCR than no warp.
    """
    if cv2 is None:
        return None

    small = _cap(img, 1000)
    scale_x = img.width / small.width
    scale_y = img.height / small.height

    gray = _to_gray(small)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(gray, 50, 150)
    edges = cv2.dilate(edges, np.ones((3, 3), np.uint8), iterations=1)

    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None

    frame_area = small.width * small.height
    best, best_area = None, 0.0
    for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:8]:
        area = cv2.contourArea(contour)
        if area < 0.3 * frame_area:
            continue
        # Already the whole frame: nothing to correct.
        if area > 0.98 * frame_area:
            return None
        approx = cv2.approxPolyDP(contour, 0.02 * cv2.arcLength(contour, True), True)
        if len(approx) == 4 and cv2.isContourConvex(approx):
            best, best_area = approx, area
            break

    if best is None:
        return None

    quad = _order_quad(best)
    quad[:, 0] *= scale_x
    quad[:, 1] *= scale_y
    return quad


def warp_document(img: Image.Image, quad: np.ndarray) -> Image.Image:
    """Rectify the quad into a full-frame image with the page's aspect ratio."""
    if cv2 is None:
        return img

    tl, tr, br, bl = quad
    width = max(np.linalg.norm(tr - tl), np.linalg.norm(br - bl))
    height = max(np.linalg.norm(bl - tl), np.linalg.norm(br - tr))
    if width < 50 or height < 50:
        return img

    # Keep the page inside the working budget while preserving aspect ratio.
    scale = min(1.0, MAX_SIDE / max(width, height))
    width, height = max(1, int(width * scale)), max(1, int(height * scale))

    dst = np.array([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]],
                   dtype=np.float32)
    matrix = cv2.getPerspectiveTransform(quad.astype(np.float32), dst)
    warped = cv2.warpPerspective(np.asarray(img), matrix, (width, height),
                                 flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return Image.fromarray(warped)


def estimate_skew(img: Image.Image, max_angle: float = 8.0, step: float = 0.5) -> Tuple[float, float]:
    """Estimate fine rotation from the sharpness of the horizontal ink profile.

    Returns ``(angle, score)``. Rotating the page so text lines align with the
    pixel rows maximises the variance of row sums; that peak is the deskew
    angle. Pages without a clear peak (blank, mostly graphics) score low and
    callers should leave the image alone.
    """
    if cv2 is None:
        return 0.0, 0.0

    small = _cap(img, 900)
    gray = _to_gray(small)
    _, ink = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    ink = (ink > 0).astype(np.float32)
    if ink.sum() < 0.005 * ink.size:  # almost blank page
        return 0.0, 0.0

    h, w = ink.shape
    center = (w / 2.0, h / 2.0)
    best_angle, best_score = 0.0, -1.0
    angle = -max_angle
    while angle <= max_angle + 1e-9:
        matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
        rotated = cv2.warpAffine(ink, matrix, (w, h), flags=cv2.INTER_NEAREST,
                                 borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        rows = rotated.sum(axis=1)
        score = float(np.var(rows))
        if score > best_score:
            best_angle, best_score = float(angle), score
        angle = round(angle + step, 4)

    # Normalise: score per ink pixel so a comparison across pages is meaningful.
    peak = best_score / max(1.0, float(ink.sum()))
    return round(best_angle, 2), round(peak, 4)


def rotate(img: Image.Image, degrees: int) -> Image.Image:
    """Rotate by a multiple of 90°, expanding the frame."""
    return img.rotate(-degrees, expand=True) if degrees else img


def deskew(img: Image.Image, angle: float) -> Image.Image:
    """Rotate a small angle with white padding (no content is cropped)."""
    if not angle or cv2 is None:
        return img
    matrix = cv2.getRotationMatrix2D((img.width / 2, img.height / 2), angle, 1.0)
    rotated = cv2.warpAffine(np.asarray(img), matrix, (img.width, img.height),
                             flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT,
                             borderValue=(255, 255, 255))
    return Image.fromarray(rotated)


# ─── Readability ─────────────────────────────────────────────────────────────

def enhance(img: Image.Image) -> Image.Image:
    """Even out lighting, lift local contrast, sharpen conservatively.

    Shadows and phone-flash gradients are removed by dividing out a heavily
    blurred copy of the luminance; CLAHE then restores local contrast without
    clipping the strokes. A light unsharp mask sharpens edges but is capped so
    thin strokes (brackets, minus signs) do not turn into doubles.
    """
    if cv2 is None:
        from PIL import ImageEnhance
        return ImageEnhance.Contrast(img.convert("L")).enhance(1.4).convert("RGB")

    rgb = np.asarray(img)
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
    l_channel = lab[:, :, 0].astype(np.float32)

    # Illumination normalisation: divide by the local background estimate.
    sigma = max(l_channel.shape) / 15.0
    background = cv2.GaussianBlur(l_channel, (0, 0), sigmaX=sigma)
    background[background < 1.0] = 1.0
    normalized = np.clip(l_channel * 200.0 / background, 0, 255)

    # Local contrast.
    clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
    normalized = clahe.apply(normalized.astype(np.uint8)).astype(np.float32)

    # Conservative unsharp mask.
    blurred = cv2.GaussianBlur(normalized, (0, 0), 1.2)
    sharpened = cv2.addWeighted(normalized, 1.5, blurred, -0.5, 0)

    lab[:, :, 0] = np.clip(sharpened, 0, 255).astype(np.uint8)
    out = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)
    return Image.fromarray(out)


# ─── Orchestration ───────────────────────────────────────────────────────────

def normalize_image(
    source: Any,
    *,
    rotation: int = 0,
    correct_perspective: bool = True,
    deskew_page: bool = True,
    enhance_readability: bool = True,
    orientation_confidence: float = 0.0,
    orientation_method: str = "",
) -> Tuple[Image.Image, ImageMetrics]:
    """Run the full page pipeline and describe what was done.

    ``rotation`` comes from :mod:`app.services.orientation` (degrees clockwise).
    The caller can pass 0 to keep the page as-is (e.g. a manual override).
    """
    img = load_image(source)
    metrics = ImageMetrics(width=img.width, height=img.height,
                           rotation_applied=int(rotation) % 360,
                           orientation_confidence=round(float(orientation_confidence), 2),
                           orientation_method=orientation_method)

    quality = assess_quality(img)
    metrics.blur_score = quality["blur_score"]
    metrics.brightness = quality["brightness"]
    metrics.contrast = quality["contrast"]
    metrics.quality = quality["quality"]

    if rotation:
        img = rotate(img, int(rotation) % 360)

    if correct_perspective:
        quad = find_document_quad(img)
        if quad is not None:
            img = warp_document(img, quad)
            metrics.document_detected = True
            metrics.perspective_corrected = True
        else:
            metrics.notes.append("page edges not detected; kept the original frame")

    if deskew_page:
        angle, peak = estimate_skew(img)
        # Only trust a clear peak, and never rotate a page more than 8°.
        if abs(angle) >= 0.5 and peak >= 0.02:
            img = deskew(img, angle)
            metrics.skew_angle = angle
        elif abs(angle) >= 0.5:
            metrics.notes.append("tilt detected but the evidence was weak; left unrotated")

    if enhance_readability and metrics.quality != "good":
        # Improving an already-clean scan risks changing thin mathematical
        # strokes, so enhancement is reserved for pages that need it.
        img = enhance(img)
        metrics.enhanced = True
    elif enhance_readability:
        metrics.notes.append("source was sharp enough; skipped enhancement")

    if max(img.size) > MAX_SIDE:
        img = _cap(img)

    metrics.width, metrics.height = img.size
    if metrics.quality == "poor":
        metrics.notes.append(
            "photo is low quality; verify extracted text against the original image"
        )
    return img, metrics
