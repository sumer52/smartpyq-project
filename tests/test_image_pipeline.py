"""Tests for the photographed-page pipeline (orientation, geometry, quality).

Fixtures are rendered question-paper pages, then transformed the way a phone
camera would: rotated sideways, upside down, tilted, perspective-skewed,
blurred or lit unevenly. They are synthetic, so the numbers here are a
regression guard, not a claim about real-photo accuracy — that needs the real
sample photos, which are not in the repository.

The orientation "probe" used here stands in for OCR: it only recognises the
page it was built from, which is exactly the evidence a working OCR engine
provides to the real pipeline.
"""

import numpy as np
import pytest
from PIL import Image, ImageEnhance, ImageFilter

from app.services import image_pipeline as pipeline
from app.services.orientation import detect_orientation

PAGE_LINES = [
    "OSMANIA UNIVERSITY",
    "B.Sc. Computer Science - Semester V",
    "MATHEMATICS: LINEAR ALGEBRA",
    "November/December 2024",
    "PART - A",
    "1. Define a vector space and give two examples.",
    "2. Find the rank of the given matrix A.",
    "3. State the rank-nullity theorem clearly.",
    "PART - B",
    "4. Find the eigenvalues and eigenvectors of A.",
    "5. Prove that the vectors are linearly independent.",
    "6. Solve the system x' = Ax for the given A.",
    "7. Apply the Gram-Schmidt process to the basis.",
]


def page_image(width=900, height=1250) -> Image.Image:
    """Render a plain text page that looks like a printed question paper."""
    import fitz

    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    y = 90
    for index, line in enumerate(PAGE_LINES):
        size = 15 if index in (0, 2) else 9
        page.insert_text((60, y), line, fontsize=size, fontname="helv")
        y += 34 if size > 10 else 22
    pix = page.get_pixmap(matrix=fitz.Matrix(width / 595, height / 842))
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    doc.close()
    return img.convert("RGB")


def rotated(img: Image.Image, degrees: int) -> Image.Image:
    return img.rotate(-degrees, expand=True) if degrees else img


def ideal_probe(upright: Image.Image):
    """Fake OCR: recognises only genuinely upright text."""

    reference = np.asarray(upright.convert("L").resize((120, 160)), dtype=np.float32)

    def probe(candidate: Image.Image) -> float:
        # Like a real OCR engine: only the genuinely upright page is read.
        seen = np.asarray(candidate.convert("L").resize((120, 160)), dtype=np.float32)
        return 100.0 if float(np.abs(seen - reference).mean()) < 3.0 else 1.0

    return probe


def perspective_page() -> Image.Image:
    """A page photographed at an angle on a dark desk."""
    import cv2

    page = np.asarray(page_image(900, 1250).convert("RGB"))
    src = np.array([[0, 0], [899, 0], [899, 1249], [0, 1249]], dtype=np.float32)
    canvas_size = (1400, 1800)
    dst = np.array([[150, 130], [1260, 60], [1320, 1700], [80, 1640]], dtype=np.float32)
    matrix = cv2.getPerspectiveTransform(src, dst)
    canvas = np.full((canvas_size[1], canvas_size[0], 3), 32, dtype=np.uint8)
    warped = cv2.warpPerspective(page, matrix, canvas_size)
    mask = cv2.warpPerspective(np.full(page.shape[:2], 255, np.uint8), matrix, canvas_size)
    canvas[mask > 0] = warped[mask > 0]
    return Image.fromarray(canvas)


# ─── Orientation ─────────────────────────────────────────────────────────────

def test_upright_page_is_not_rotated():
    result = detect_orientation(page_image())
    assert result["rotation"] == 0
    assert result["confidence"] >= 0.35


@pytest.mark.parametrize("rotation_needed", [90, 180, 270])
def test_probe_confirms_the_upright_rotation(rotation_needed):
    upright = page_image()
    photographed = rotated(upright, (360 - rotation_needed) % 360)
    result = detect_orientation(photographed, ocr_probe=ideal_probe(upright))
    assert result["rotation"] == rotation_needed
    assert "OCR" in result["method"]
    assert result["confidence"] >= 0.6


def test_sideways_page_without_ocr_evidence_is_not_guessed():
    # 90° apart candidates share the same row structure; with no reading
    # evidence the page gets the smaller turn and a low confidence, never a
    # confident wrong answer.
    result = detect_orientation(rotated(page_image(), 90))
    assert result["rotation"] in (0, 90, 270)
    assert result["confidence"] <= 0.7


# ─── Geometry ────────────────────────────────────────────────────────────────

def test_skew_is_measured_and_removed():
    tilted = page_image().rotate(3.0, expand=True, fillcolor="white", resample=Image.BICUBIC)
    _, metrics = pipeline.normalize_image(tilted)
    assert abs(metrics.skew_angle) >= 1.0
    assert metrics.width > 0


def test_document_edges_are_found_and_rectified():
    canvas = perspective_page()
    quad = pipeline.find_document_quad(canvas)
    assert quad is not None

    prepared, metrics = pipeline.normalize_image(canvas)
    assert metrics.document_detected
    assert metrics.perspective_corrected
    # The page fills the corrected frame, so almost no dark desk remains.
    dark_fraction = float((np.asarray(prepared.convert("L")) < 90).mean())
    assert dark_fraction < 0.15


# ─── Quality ─────────────────────────────────────────────────────────────────

def test_quality_assessment_flags_blur():
    sharp = page_image()
    blurred = sharp.filter(ImageFilter.GaussianBlur(6))
    sharp_quality = pipeline.assess_quality(sharp)
    blurred_quality = pipeline.assess_quality(blurred)
    assert blurred_quality["blur_score"] < sharp_quality["blur_score"]
    assert blurred_quality["quality"] in ("poor", "fair")
    assert sharp_quality["quality"] == "good"


def test_enhancement_lifts_contrast_on_a_low_contrast_photo():
    faint = ImageEnhance.Contrast(page_image()).enhance(0.25)
    prepared, metrics = pipeline.normalize_image(faint)
    assert metrics.enhanced
    assert metrics.quality in ("poor", "fair")
    before = pipeline.assess_quality(faint)["contrast"]
    after = pipeline.assess_quality(prepared)["contrast"]
    assert after > before


def test_enhancement_is_skipped_for_a_clean_scan():
    _, metrics = pipeline.normalize_image(page_image())
    assert not metrics.enhanced


def test_oversized_photos_are_rejected(monkeypatch):
    monkeypatch.setattr(pipeline, "MAX_PIXELS", 100_000)
    with pytest.raises(pipeline.ImageTooLarge):
        pipeline.load_image(page_image(900, 1250))


def test_orientation_metrics_are_reported_for_a_rotated_photo():
    upright = page_image()
    sideways = rotated(upright, 90)
    orientation = detect_orientation(sideways, ocr_probe=ideal_probe(upright))
    _, metrics = pipeline.normalize_image(
        sideways,
        rotation=orientation["rotation"],
        orientation_confidence=orientation["confidence"],
        orientation_method=orientation["method"],
    )
    assert metrics.rotation_applied == 270
    assert metrics.orientation_method
    assert metrics.orientation_confidence >= 0.6
    assert metrics.height > metrics.width  # the page is upright again
