"""
Document Analyzer Service

Handles analysis of PDF and image files for question paper extraction:
- PDF text extraction (PyMuPDF with pdfplumber fallback)
- Image OCR (pytesseract)
- Scanned PDF OCR (page-by-page)
- Metadata detection (title, stream, semester, subject, year, etc.)
- Question structure extraction
"""

import os
import re
import logging
import tempfile
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field, asdict

logger = logging.getLogger(__name__)

# Supported file types
SUPPORTED_PDF_EXTENSIONS = {'.pdf'}
SUPPORTED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
SUPPORTED_EXTENSIONS = SUPPORTED_PDF_EXTENSIONS | SUPPORTED_IMAGE_EXTENSIONS
SUPPORTED_MIME_TYPES = {
    'application/pdf',
    'image/jpeg', 'image/jpg',
    'image/png',
    'image/webp',
}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB


@dataclass
class DetectedMetadata:
    """Metadata detected from a question paper."""
    title: str = ""
    stream: str = ""
    specialization: str = ""
    semester: str = ""
    subject: str = ""
    year: int = 0
    university: str = ""
    exam_type: str = ""
    max_marks: Optional[int] = None
    duration_minutes: Optional[int] = None
    # Standard part pattern when declared, e.g. "Part A 8x4=32, Part B 4x12=48"
    part_pattern: Optional[str] = None
    confidence: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class DetectedQuestion:
    """A question detected from the paper."""
    question_number: str = ""
    question_text: str = ""
    section: str = ""
    marks: Optional[int] = None
    question_type: str = "descriptive"
    # Structure kept for the review screen and repetition analysis: a
    # sub-question knows its parent, and internal OR choices share a group.
    parent_number: str = ""
    sub_label: str = ""
    choice_group: str = ""
    option_label: str = ""
    latex: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class AnalysisResult:
    """Complete analysis result of a document."""
    success: bool = False
    error: Optional[str] = None
    file_type: str = ""  # "pdf" or "image"
    raw_text: str = ""
    page_count: int = 1
    metadata: DetectedMetadata = field(default_factory=DetectedMetadata)
    questions: List[DetectedQuestion] = field(default_factory=list)
    sections: List[str] = field(default_factory=list)
    confidence: float = 0.0
    # What the image pipeline did (rotation, quality, notes). Present only when
    # images were read, so the review screen can show the page as processed.
    image_metrics: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "error": self.error,
            "file_type": self.file_type,
            "page_count": self.page_count,
            "metadata": self.metadata.to_dict(),
            "questions": [q.to_dict() for q in self.questions],
            "sections": self.sections,
            "confidence": self.confidence,
            "image_metrics": self.image_metrics,
            "raw_text_length": len(self.raw_text),
        }


# ─── Known values for matching ───────────────────────────────────────────────

KNOWN_STREAMS = {
    'bsc': ['b.sc', 'bsc', 'bachelor of science'],
    'bcom': ['b.com', 'bcom', 'bachelor of commerce'],
    'bca': ['bca', 'bachelor of computer applications'],
    'bba': ['bba', 'bachelor of business administration'],
    'ba': ['b.a', 'ba', 'bachelor of arts'],
    'btech': ['b.tech', 'btech', 'bachelor of technology'],
    'mtech': ['m.tech', 'mtech', 'master of technology'],
    'msc': ['m.sc', 'msc', 'master of science'],
    'mcom': ['m.com', 'mcom', 'master of commerce'],
    'mba': ['mba', 'master of business administration'],
    'ma': ['m.a', 'ma', 'master of arts'],
}

KNOWN_SPECIALIZATIONS = {
    'mscs': ['mscs', 'mathematics, statistics & computer science', 'maths stat cs'],
    'mpc': ['mpc', 'mathematics, physics & chemistry'],
    'bipc': ['bipc', 'botany, zoology & chemistry', 'life science'],
    'general': ['general'],
    'compapps': ['computer applications'],
    'honours': ['honours', 'hons'],
    'busanalytics': ['business analytics'],
}

KNOWN_UNIVERSITIES = [
    'osmania university', 'university of hyderabad',
    'jawaharlal nehru technological university', 'jntu',
    'kakatiya university', 'palamuru university',
    'satavahana university', 'telangana university',
]

KNOWN_EXAM_TYPES = {
    'final': ['final exam', 'final examination', 'end semester', 'end exam'],
    'midterm': ['mid term', 'midterm', 'mid semester', 'internal assessment', 'ia exam'],
    'quiz': ['quiz', 'class test'],
    'assignment': ['assignment', 'homework'],
    'practical': ['practical', 'lab exam', 'viva voce'],
}

# Semester patterns
SEMESTER_RE = re.compile(
    r'(?i)(?:semester|sem|semster)\s*(\d{1,2})', re.IGNORECASE
)
SEMESTER_ROMAN_RE = re.compile(
    r'(?i)(?:semester|sem)\s*(i{1,3}|iv|v|vi{0,3}|ix|x)\s*$',
    re.IGNORECASE
)
YEAR_RE = re.compile(
    r'(?i)(?:20[12]\d(?:\s*[-–/]\s*20[12]\d)?)'
)
# Year of study in annual papers: "I - Year", "II Year", "First Year".
YEAR_STUDY_RE = re.compile(
    r'(?i)\b(i{1,4}|iv|v|first|second|third|fourth|1st|2nd|3rd|4th)\s*[-–]?\s*year\b'
)
MARKS_RE = re.compile(
    r'(?i)(?:max(?:imum)?[\s.]*(?:marks?|score)|total\s*marks?)\s*[:=]?\s*(\d{1,4})',
    re.IGNORECASE
)
DURATION_RE = re.compile(
    r'(?i)(?:time|duration)\s*(?:[:=]?\s*)?(\d{1,3})\s*(min(?:ute)?s?|hrs?\.?|hours?)'
    r'(?:\s*(?:and\s*)?(\d{1,3})\s*(?:min(?:ute)?s?)?)?',
    re.IGNORECASE
)
SUBJECT_RE = re.compile(
    r'(?i)(?:subject|paper|course)\s*[:=]?\s*(.+?)(?:\n|$)',
    re.IGNORECASE
)
TITLE_RE = re.compile(
    r'(?i)(?:exam(?:ination)?\s*(?:paper|question\s*paper))\s*[:=]?\s*(.+?)(?:\n|$)',
    re.IGNORECASE
)
SECTION_RE = re.compile(
    r'(?i)(?:section|part)\s*[-–]?\s*([a-zA-Z\d]+)',
    re.IGNORECASE
)
# Standard university paper pattern stated in part headers, e.g.:
#   "PART A — Answer ALL questions. 8 x 4 = 32 marks"
#   "PART B ... 4 × 12 = 48 marks"
PART_SCHEME_RE = re.compile(
    r'(?i)(\d{1,2})\s*[x×]\s*(\d{1,3})\s*=\s*(\d{1,4})\s*marks?'
)
PART_HEADER_RE = re.compile(
    r'(?im)^\s*part\s*[-–—:.]?\s*([a-z0-9]{1,3})\b([^\n]*)'
)


# ─── Text Extraction ─────────────────────────────────────────────────────────

def extract_text_from_pdf(pdf_path: str) -> Tuple[str, int]:
    """
    Extract text from a PDF file.
    Tries PyMuPDF first (fast), then pdfplumber as fallback.
    Returns (text, page_count).
    """
    page_count = 0

    # Try PyMuPDF first
    try:
        import fitz  # PyMuPDF
        doc = fitz.open(pdf_path)
        page_count = len(doc)
        text_parts = []
        for page in doc:
            text = page.get_text("text")
            if text and text.strip():
                text_parts.append(text)
        doc.close()
        full_text = "\n\n".join(text_parts)
        if full_text.strip():
            return full_text, page_count
    except ImportError:
        logger.warning("PyMuPDF not available")
    except Exception as e:
        logger.warning(f"PyMuPDF extraction failed: {e}")

    # Fallback to pdfplumber
    try:
        import pdfplumber
        with pdfplumber.open(pdf_path) as pdf:
            page_count = len(pdf.pages)
            text_parts = []
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text)
            full_text = "\n\n".join(text_parts)
            return full_text, page_count
    except ImportError:
        logger.warning("pdfplumber not available")
    except Exception as e:
        logger.warning(f"pdfplumber extraction failed: {e}")

    return "", page_count


def ocr_pdf_page(pdf_path: str, page_num: int) -> str:
    """OCR a single page of a PDF by converting it to image first."""
    try:
        import fitz
        doc = fitz.open(pdf_path)
        if page_num >= len(doc):
            doc.close()
            return ""
        page = doc[page_num]
        # Render page to image (higher DPI for better OCR)
        mat = fitz.Matrix(2, 2)  # 2x zoom for better quality
        pix = page.get_pixmap(matrix=mat)
        img_data = pix.tobytes("png")
        doc.close()

        # Save to temp file and OCR
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
            tmp.write(img_data)
            tmp_path = tmp.name

        try:
            # Pages rendered from a scanned/merged PDF go through the same
            # orientation and quality pipeline as a directly uploaded photo.
            from PIL import Image as _PILImage
            page_img = _PILImage.frombytes("RGB", (pix.width, pix.height), pix.samples)
            text, metrics = _ocr_prepared_page(page_img)
            global _last_page_metrics
            _last_page_metrics.append(metrics)
            return text
        finally:
            os.unlink(tmp_path)
    except ValueError:
        # Keep the real reason (no vision provider / no local OCR) so the
        # caller can show a useful message instead of a blank result.
        raise
    except Exception as e:
        logger.warning(f"OCR failed for PDF page {page_num}: {e}")
        return ""


# OCR is CPU- and memory-heavy: cap the pages OCR'd per document so a huge
# scanned PDF cannot exhaust the instance (extracted text is truncated
# downstream for search indexing anyway).
MAX_OCR_PAGES = 8


# Metrics of the pages OCR'd most recently, so analyze_document can report
# what the pipeline did per page without changing the OCR helper signatures.
_last_page_metrics: List[Dict[str, Any]] = []


def ocr_pdf(pdf_path: str) -> Tuple[str, int]:
    """
    OCR the first MAX_OCR_PAGES of a scanned/image-based PDF.
    Returns (text, page_count).
    """
    _last_page_metrics.clear()
    try:
        import fitz
        doc = fitz.open(pdf_path)
        page_count = len(doc)
        doc.close()
    except Exception:
        page_count = 0

    text_parts = []
    for i in range(min(page_count, MAX_OCR_PAGES)):
        page_text = ocr_pdf_page(pdf_path, i)
        if page_text.strip():
            text_parts.append(page_text)

    return "\n\n".join(text_parts), page_count


# RapidOCR's ONNX models cost ~100-150MB resident. Load the engine once and
# reuse it: constructing one per page repeatedly peaked past the 512MB
# container on Render's free tier and OOM-killed the service mid-upload,
# which surfaced in the browser as "Network error during upload".
_rapidocr_engine = None


def _get_rapidocr():
    global _rapidocr_engine
    from app.core.config import settings
    if not settings.ENABLE_OCR:
        raise ValueError(
            "OCR is disabled on this deployment (ENABLE_OCR=false) because the "
            "ONNX models exceed available memory on small instances. Upload a "
            "PDF with a text layer, or enable OCR on a larger instance.")
    if _rapidocr_engine is None:
        from rapidocr_onnxruntime import RapidOCR
        _rapidocr_engine = RapidOCR()
    return _rapidocr_engine


def _downscale_for_ocr(img, max_side: int = 2000):
    """Cap the longest image side so OCR buffers stay small on low-RAM hosts."""
    w, h = img.size
    if max(w, h) <= max_side:
        return img
    scale = max_side / max(w, h)
    return img.resize((max(1, int(w * scale)), max(1, int(h * scale))))


def _rapidocr_image_to_text(img) -> str:
    """OCR via RapidOCR (self-contained ONNX engine, no system binary)."""
    try:
        engine = _get_rapidocr()
    except ImportError:
        raise ValueError(
            "OCR processing requires pytesseract (with the Tesseract binary)"
            " or rapidocr-onnxruntime. Neither is installed.")
    import numpy as np

    img = _downscale_for_ocr(img)
    result, _elapsed = engine(np.asarray(img))
    if not result:
        return ""
    # result rows: [box, text, confidence] - join text lines in order.
    lines = [row[1] for row in result if len(row) >= 2 and row[1]]
    return chr(10).join(lines)

def _ocr_rotated_probe(img) -> float:
    """Score an orientation candidate by how much text OCR finds in it.

    Only used as a tie-breaker between 0°/180° (and close sideways cases), so
    it runs at most twice per page. Local OCR is preferred when enabled; on
    vision-only deployments the vision model supplies the same evidence, which
    is what lets a sideways photo be turned upright without local models.
    """
    from app.core.config import settings
    if settings.ENABLE_OCR:
        try:
            return float(len(_rapidocr_image_to_text(img)))
        except Exception:  # noqa: BLE001 - a failed probe is simply no evidence
            return 0.0

    try:
        from app.services import vision_ocr
        if not vision_ocr.is_available():
            return 0.0
        import io
        buffer = io.BytesIO()
        img.convert("RGB").save(buffer, format="JPEG", quality=80)
        probe = vision_ocr.extract_text(buffer.getvalue())
        return float(len(probe.text)) if probe.ok else 0.0
    except Exception:  # noqa: BLE001
        return 0.0


def _vision_ocr_pil_image(img) -> Tuple[Optional[str], str]:
    """Read a prepared page with the vision model.

    Returns ``(text, reason)``: text is None when the vision path could not
    help, and ``reason`` is a safe short label for the page metrics so the
    review screen and operators can see why (e.g. ``vision:auth``).
    """
    from app.services import vision_ocr
    if not vision_ocr.is_available():
        return None, "vision:not_configured"
    try:
        import io
        buffer = io.BytesIO()
        img.convert("RGB").save(buffer, format="JPEG", quality=90)
        result = vision_ocr.extract_text(buffer.getvalue())
        if result.ok:
            return result.text, ""
        return None, f"vision:{result.error or 'empty'}"
    except Exception as exc:  # noqa: BLE001 - fall back to local OCR
        logger.warning("Vision OCR failed: %s", type(exc).__name__)
        return None, f"vision:{type(exc).__name__}"


def _ocr_pil_image(img) -> str:
    """OCR a PIL image through the existing file-based OCR path."""
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
        img.save(tmp, format='PNG')
        tmp_path = tmp.name
    try:
        return ocr_image(tmp_path)
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def _ocr_prepared_page(img) -> Tuple[str, Dict[str, Any]]:
    """Orient, rectify, enhance and read one photographed page.

    The original upload is never modified: this works on a decoded copy and
    returns both the text and a description of what was done to the page.
    """
    from app.services.image_pipeline import normalize_image
    from app.services.orientation import detect_orientation

    from app.services.image_pipeline import ImageMetrics

    # A preprocessing failure must not cost the upload: fall back to reading
    # the page exactly as it was sent. OCR failures, on the other hand, are
    # re-raised so analyze_document reports the real reason.
    rotation = 0
    try:
        orientation = detect_orientation(img, ocr_probe=_ocr_rotated_probe)
        rotation = orientation.get("rotation", 0)
        prepared, metrics = normalize_image(
            img,
            rotation=rotation,
            orientation_confidence=orientation.get("confidence", 0.0),
            orientation_method=orientation.get("method", ""),
        )
        metrics.notes.extend(orientation.get("notes") or [])
    except Exception as exc:  # noqa: BLE001 - degrade, do not fail the upload
        logger.warning(f"Image preparation failed, reading the page as sent: {exc}")
        prepared = img
        metrics = ImageMetrics(width=img.width, height=img.height,
                               notes=[f"preprocessing skipped: {exc}"])

    # Vision first: no local model memory, and equations come back as LaTeX.
    # Local Tesseract/RapidOCR is still used when no vision provider is set.
    vision_text, vision_reason = _vision_ocr_pil_image(prepared)
    if vision_text:
        text = vision_text
        metrics.notes.append("text read by the vision model (no local OCR models loaded)")
    else:
        if vision_reason:
            metrics.notes.append(f"vision OCR unavailable ({vision_reason})")
        try:
            text = _ocr_pil_image(prepared)
        except ValueError as local_err:
            # Do not hide a vision failure behind "OCR is disabled": the upload
            # screen needs the real reason (bad model, bad key, timeout).
            raise ValueError(
                "Could not read this image. Vision OCR failed "
                f"({vision_reason or 'unknown error'}). Local OCR is not "
                f"available ({local_err}). Set a working GEMINI_MODEL or "
                "VISION_OCR_MODEL, or enable local OCR (ENABLE_OCR=true)."
            ) from local_err

    # Enhancement can occasionally hurt (e.g. a page photographed through
    # glass). Compare against the untouched photo before keeping it. Skip the
    # extra comparison on the vision path: it would cost another API call.
    if not vision_text and metrics.enhanced and len(text.strip()) < 60:
        try:
            plain, _ = normalize_image(
                img,
                rotation=rotation,
                correct_perspective=False,
                deskew_page=False,
                enhance_readability=False,
            )
            alternative = _ocr_pil_image(plain)
            if len(alternative.strip()) > len(text.strip()):
                text = alternative
                metrics.enhanced = False
                metrics.notes.append(
                    "enhancement reduced the recognised text; used the unenhanced page"
                )
        except Exception as exc:  # noqa: BLE001
            logger.info(f"Unenhanced comparison skipped: {exc}")

    return text, metrics.to_dict()


def ocr_image(image_path: str) -> str:
    """OCR an image file using pytesseract."""
    try:
        from PIL import Image
        import pytesseract

        img = Image.open(image_path)

        # Handle common image issues
        if img.mode == 'RGBA':
            # Convert RGBA to RGB with white background
            background = Image.new('RGB', img.size, (255, 255, 255))
            background.paste(img, mask=img.split()[3])
            img = background
        elif img.mode != 'RGB':
            img = img.convert('RGB')

        # Auto-orient if possible
        try:
            from PIL import ImageOps
            img = ImageOps.exif_transpose(img)
        except Exception:
            pass

        # OCR with pytesseract
        custom_config = r'--oem 3 --psm 6'
        try:
            return pytesseract.image_to_string(img, config=custom_config)
        except pytesseract.TesseractNotFoundError:
            # Tesseract binary is not installed (common on Windows and
            # most PaaS images) - fall back to the self-contained RapidOCR
            # engine (ONNX models ship with the package; no system dep).
            return _rapidocr_image_to_text(img)
    except ImportError:
        logger.error("pytesseract not available")
        raise ValueError("OCR processing requires pytesseract or rapidocr. Please install one.")
    except Exception as e:
        logger.error(f"Image OCR failed: {e}")
        raise ValueError(f"Failed to process image: {str(e)}")


def extract_text_from_image(image_path: str) -> Tuple[str, int]:
    """Extract text from an image file via OCR. Returns (text, page_count)."""
    text = ocr_image(image_path)
    return text, 1


# ─── Metadata Detection ──────────────────────────────────────────────────────

def _clean_text(text: str) -> str:
    """Clean extracted text for analysis."""
    # Remove common header/footer noise
    lines = text.split('\n')
    cleaned = []
    for line in lines:
        s = line.strip()
        if not s:
            cleaned.append('')
            continue
        # Skip page numbers, copyright notices, etc.
        if re.match(r'^(page\s*\d+|copyright|all rights|printed\s*on|turn\s*over)', s, re.I):
            continue
        if re.match(r'^\d+$', s):
            continue
        cleaned.append(s)
    return '\n'.join(cleaned)


def detect_stream(text: str) -> str:
    """Detect the academic stream from text."""
    lower = text.lower()
    for stream_key, aliases in KNOWN_STREAMS.items():
        for alias in aliases:
            if alias in lower:
                return stream_key.upper() if stream_key in ('bsc', 'bcom', 'bca', 'bba', 'ba') else stream_key.upper()
    return ""


def detect_specialization(text: str) -> str:
    """Detect specialization from text."""
    lower = text.lower()
    for spec_key, aliases in KNOWN_SPECIALIZATIONS.items():
        for alias in aliases:
            if alias in lower:
                return spec_key
    return ""


def detect_university(text: str, source_url: str = "") -> str:
    """Detect university from the page text, then from the source address.

    Many OU papers print "FACULTY OF ARTS" but never the university name. When
    the upload records the page it came from, the host can name the university.
    The result is evidence from the source, not a guess from the course.
    """
    lower = text.lower()
    for uni in KNOWN_UNIVERSITIES:
        if uni in lower:
            # Return proper case
            uni_map = {
                'osmania university': 'Osmania University',
                'university of hyderabad': 'University of Hyderabad',
                'jawaharlal nehru technological university': 'Jawaharlal Nehru Technological University',
                'jntu': 'Jawaharlal Nehru Technological University',
                'kakatiya university': 'Kakatiya University',
                'palamuru university': 'Palamuru University',
                'satavahana university': 'Satavahana University',
                'telangana university': 'Telangana University',
            }
            return uni_map.get(uni, uni.title())

    if source_url:
        host = re.sub(r'^https?://', '', source_url.strip().lower()).split('/')[0]
        host_map = {
            'osmaniaonline.com': 'Osmania University',
            'osmania.ac.in': 'Osmania University',
            'uohyd.ac.in': 'University of Hyderabad',
            'jntuh.ac.in': 'Jawaharlal Nehru Technological University',
            'kakatiya.ac.in': 'Kakatiya University',
        }
        for domain, name in host_map.items():
            if host == domain or host.endswith('.' + domain):
                return name
        for uni in KNOWN_UNIVERSITIES:
            if uni.replace(' ', '') in host.replace('-', '').replace('.', ''):
                return uni.title()
    return ""


def detect_year(text: str) -> int:
    """Detect exam year from text."""
    matches = YEAR_RE.findall(text)
    if matches:
        years = []
        for m in matches:
            # Extract just the year numbers
            nums = re.findall(r'20[12]\d', m)
            for n in nums:
                y = int(n)
                if 2015 <= y <= 2030:
                    years.append(y)
        if years:
            return max(years)  # Most recent year found
    return 0


def detect_semester(text: str) -> str:
    """Detect semester from text."""
    m = SEMESTER_RE.search(text)
    if m:
        num = int(m.group(1))
        if 1 <= num <= 10:
            return f"sem{num}"

    # Try Roman numerals
    roman_map = {'i': 1, 'ii': 2, 'iii': 3, 'iv': 4, 'v': 5,
                 'vi': 6, 'vii': 7, 'viii': 8, 'ix': 9, 'x': 10}
    m = SEMESTER_ROMAN_RE.search(text)
    if m:
        roman = m.group(1).lower()
        if roman in roman_map:
            return f"sem{roman_map[roman]}"

    # Annual papers print a year of study, not a semester, e.g.
    # "B.A. / B.Com. I - Year (CDE)". File a first-year paper under sem1,
    # second-year under sem3, and so on: the first semester of that year.
    m = YEAR_STUDY_RE.search(text)
    if m:
        token = m.group(1).lower()
        year_map = {
            'i': 1, 'first': 1, '1st': 1,
            'ii': 2, 'second': 2, '2nd': 2,
            'iii': 3, 'third': 3, '3rd': 3,
            'iv': 4, 'fourth': 4, '4th': 4,
        }
        if token in year_map:
            return f"sem{2 * year_map[token] - 1}"

    return ""


def detect_subject(text: str) -> str:
    """Detect subject from text."""
    m = SUBJECT_RE.search(text)
    if m:
        subject = m.group(1).strip()
        # Clean up common suffixes
        subject = re.sub(r'\s*[-–]\s*(?:paper|exam|question).*$', '', subject, flags=re.I)
        return subject.strip()
    return ""


def detect_title(text: str) -> str:
    """Detect a title from text."""
    # Try explicit title/exam paper header
    m = TITLE_RE.search(text)
    if m:
        return m.group(1).strip()

    # Try first non-trivial line that looks like a header
    lines = text.split('\n')
    for line in lines[:15]:
        s = line.strip()
        if not s or len(s) < 5:
            continue
        # Skip lines that are just numbers or common non-title text
        if re.match(r'^\d+$', s):
            continue
        if re.match(r'^(university|college|department|instructions|note|time|max|total)', s, re.I):
            continue
        # If the line is short and looks like a heading
        if len(s) < 120 and any(kw in s.lower() for kw in [
            'exam', 'paper', 'question', 'question paper',
            'end semester', 'mid term', 'annual', 'supplementary'
        ]):
            return s
    return ""


def detect_exam_type(text: str) -> str:
    """Detect exam type from text."""
    lower = text.lower()
    for exam_type, keywords in KNOWN_EXAM_TYPES.items():
        for kw in keywords:
            if kw in lower:
                return exam_type
    return "final"  # Default


def detect_marks(text: str) -> Optional[int]:
    """Detect maximum marks from text."""
    m = MARKS_RE.search(text)
    if m:
        marks = int(m.group(1))
        if 10 <= marks <= 200:
            return marks
    return None


def detect_part_scheme(text: str) -> List[Tuple[str, int, int, int]]:
    """Detect the standard part pattern from part headers.

    Looks for headers like "PART A ... 8 x 4 = 32 marks" and returns
    (part_label, count, marks_per_question, part_total) tuples in order
    of appearance. This is the common university pattern, e.g.
    Part A 8x4=32 + Part B 4x12=48 (total 80).
    """
    scheme: List[Tuple[str, int, int, int]] = []
    seen_labels = set()
    for m in PART_HEADER_RE.finditer(text):
        label = m.group(1).upper()
        if label in seen_labels:
            continue
        # The scheme usually sits in the header line itself or just after it.
        tail = text[m.start():m.end() + 150]
        sm = PART_SCHEME_RE.search(tail)
        if sm:
            count, marks, total = int(sm.group(1)), int(sm.group(2)), int(sm.group(3))
            if 1 <= count <= 30 and 1 <= marks <= 100 and total == count * marks:
                scheme.append((label, count, marks, total))
                seen_labels.add(label)
    return scheme


def detect_duration(text: str) -> Optional[int]:
    """Detect exam duration in minutes from text.

    "Time: 3 Hours" is 180 minutes, not 3. The stored field is always minutes.
    "2 Hours 30 Minutes" is 150; a bare minute value stays as written.
    """
    m = DURATION_RE.search(text)
    if not m:
        return None
    value = int(m.group(1))
    unit = (m.group(2) or '').lower()
    extra = int(m.group(3)) if m.group(3) else 0
    if unit.startswith(('hr', 'hour')):
        minutes = value * 60 + extra
    else:
        minutes = value
    if 10 <= minutes <= 360:
        return minutes
    return None


def extract_metadata(text: str, source_url: str = "") -> DetectedMetadata:
    """Extract all metadata from the raw text of a question paper."""
    cleaned = _clean_text(text)

    metadata = DetectedMetadata()
    metadata.stream = detect_stream(cleaned)
    metadata.specialization = detect_specialization(cleaned)
    metadata.university = detect_university(cleaned, source_url=source_url)
    metadata.year = detect_year(cleaned)
    metadata.semester = detect_semester(cleaned)
    metadata.subject = detect_subject(cleaned)
    metadata.title = detect_title(cleaned)
    metadata.exam_type = detect_exam_type(cleaned)
    metadata.max_marks = detect_marks(cleaned)
    if metadata.max_marks is None:
        # Fall back to the sum of declared part totals (e.g. Part A 32 + Part B 48 = 80).
        scheme = detect_part_scheme(cleaned)
        if scheme:
            metadata.max_marks = sum(total for _, _, _, total in scheme)
    metadata.duration_minutes = detect_duration(cleaned)

    # Standard part pattern (Part A / Part B with per-part marks scheme)
    scheme = detect_part_scheme(cleaned)
    if scheme:
        metadata.part_pattern = ", ".join(
            f"Part {lbl} {c}x{m}={t}" for lbl, c, m, t in scheme
        )

    # If no title was detected, construct one from available metadata
    if not metadata.title:
        parts = []
        if metadata.subject:
            parts.append(metadata.subject)
        if metadata.exam_type and metadata.exam_type != 'other':
            parts.append(metadata.exam_type.replace('_', ' ').title())
        if metadata.year:
            parts.append(str(metadata.year))
        metadata.title = " - ".join(parts) if parts else "Untitled Question Paper"

    # Calculate confidence
    fields_found = sum(1 for v in [
        metadata.stream, metadata.subject, metadata.year,
        metadata.semester, metadata.university
    ] if v)
    metadata.confidence = round(min(fields_found / 5.0, 1.0), 2)

    return metadata


# ─── Question Extraction ─────────────────────────────────────────────────────

def detect_sections(text: str) -> List[str]:
    """Detect section names from text (preserving Part/Section wording)."""
    sections = []
    for m in SECTION_RE.finditer(text):
        keyword = "Part" if m.group(0).strip().lower().startswith("part") else "Section"
        section_name = f"{keyword} {m.group(1).strip()}"
        if section_name not in sections:
            sections.append(section_name)
    return sections


def _apply_part_scheme(questions: List[DetectedQuestion], text: str) -> None:
    """Infer missing per-question marks from the declared part pattern.

    Sections themselves come from part-header positions in the text. The
    scheme (e.g. Part A 8x4, Part B 4x12) only fills in marks for
    questions whose own text doesn't state them. Explicit marks win.
    """
    scheme = detect_part_scheme(text)
    if not scheme:
        return
    marks_by_label = {lbl: marks for lbl, _, marks, _ in scheme}
    for q in questions:
        if q.marks is None and q.section:
            m = re.match(r'(?i)(?:part|section)\s*[-–—:.]?\s*([a-z0-9]{1,3})', q.section)
            if m and m.group(1).upper() in marks_by_label:
                q.marks = marks_by_label[m.group(1).upper()]


def extract_questions(text: str) -> List[DetectedQuestion]:
    """
    Extract questions from the text.

    The structure parser runs first: it understands Part A/B, sub-questions,
    marks and internal OR choices, and carries a question across a page break.
    The original pattern list below remains as the fallback for documents whose
    numbering the structure parser cannot recognise.
    """
    cleaned = _clean_text(text)

    structured = _extract_structured_questions(cleaned)
    if structured:
        return structured

    questions: List[DetectedQuestion] = []
    current_section = ""

    # Detect sections
    section_positions = []
    for m in SECTION_RE.finditer(cleaned):
        keyword = "Part" if m.group(0).strip().lower().startswith("part") else "Section"
        section_positions.append((m.start(), f"{keyword} {m.group(1).strip()}"))

    def get_section_for_position(pos: int) -> str:
        section = ""
        for sp, sn in section_positions:
            if sp <= pos:
                section = sn
            else:
                break
        return section

    # Pattern 1: Q1. / Q1) format
    p1 = re.compile(
        r'(?i)(?:^|\n)\s*Q\.?\s*(\d+)[\.\)\]:\s]+(.+?)(?=(?:\n\s*Q\.?\s*\d+[\.\)\]:\s])|$)',
        re.DOTALL
    )
    matches = list(p1.finditer(cleaned))

    if matches:
        for m in matches:
            q_text = m.group(2).strip()
            section = get_section_for_position(m.start())
            mm = MARKS_RE.search(q_text) or re.search(r'\((\d+)\s*(?:marks?|m)\s*\)', q_text, re.I)
            marks = int(mm.group(1)) if mm else None
            questions.append(DetectedQuestion(
                question_number=m.group(1),
                question_text=q_text,
                section=section,
                marks=marks,
                question_type=_detect_question_type(q_text),
            ))
        _apply_part_scheme(questions, cleaned)
        return questions

    # Pattern 2: 1. / 1) / 1: format
    p2 = re.compile(
        r'(?:^|\n)\s*(\d+)[\.\)\]:\s]+(.+?)(?=(?:\n\s*\d+[\.\)\]:\s])|$)',
        re.DOTALL
    )
    for m in p2.finditer(cleaned):
        q_text = m.group(2).strip()
        if len(q_text) < 10:
            continue
        section = get_section_for_position(m.start())
        mm = MARKS_RE.search(q_text) or re.search(r'\((\d+)\s*(?:marks?|m)\s*\)', q_text, re.I)
        marks = int(mm.group(1)) if mm else None
        questions.append(DetectedQuestion(
            question_number=m.group(1),
            question_text=q_text,
            section=section,
            marks=marks,
            question_type=_detect_question_type(q_text),
        ))

    if questions:
        _apply_part_scheme(questions, cleaned)
        return questions

    # Pattern 3: Paragraph-based fallback
    paras = [p.strip() for p in re.split(r'\n\s*\n', cleaned)
             if p.strip() and len(p.strip()) > 20]
    idx = 0
    for p in paras:
        if re.match(r'^(university|college|department|exam|paper|instructions|note|time|max|total|turn)', p, re.I):
            continue
        idx += 1
        mm = MARKS_RE.search(p) or re.search(r'\((\d+)\s*(?:marks?|m)\s*\)', p, re.I)
        marks = int(mm.group(1)) if mm else None
        questions.append(DetectedQuestion(
            question_number=str(idx),
            question_text=p,
            marks=marks,
            question_type=_detect_question_type(p),
        ))

    _apply_part_scheme(questions, cleaned)
    return questions


def _extract_structured_questions(text: str) -> Optional[List[DetectedQuestion]]:
    """Try the structure parser; None means "use the legacy patterns"."""
    try:
        from app.services.question_structure import parse_question_paper
    except Exception as exc:  # noqa: BLE001 - extraction must still work
        logger.warning(f"Structure parser unavailable: {exc}")
        return None

    try:
        parsed = parse_question_paper(text)
    except Exception as exc:  # noqa: BLE001 - fall back, never fail the upload
        logger.warning(f"Structure parsing failed: {exc}")
        return None

    if len(parsed.questions) < 2:
        return None

    questions = [
        DetectedQuestion(
            question_number=q.number,
            question_text=q.text,
            section=q.section,
            marks=q.marks,
            question_type=_detect_question_type(q.text),
            parent_number=q.parent_number,
            sub_label=q.sub_label,
            choice_group=q.choice_group,
            option_label=q.option_label,
            latex=q.latex,
        )
        for q in parsed.questions
        if q.text.strip()
    ] or None

    # The scheme (Part A 5x4=20) supplies the marks for every item that does
    # not print its own marks. Explicit marks always win.
    if questions:
        _apply_part_scheme(questions, text)
    return questions


def _detect_question_type(text: str) -> str:
    """Detect the type of a question."""
    t = text.lower()
    if 'choose' in t and ('correct' in t or 'best' in t):
        return "mcq"
    if 'multiple choice' in t:
        return "mcq"
    if any(w in t for w in ['true or false', 'true/false']):
        return "true_false"
    if any(w in t for w in ['define', 'what is', 'what are']):
        return "short_answer"
    if any(w in t for w in ['explain', 'describe', 'discuss', 'elaborate']):
        return "descriptive"
    if any(w in t for w in ['write a program', 'code', 'implement', 'algorithm']):
        return "programming"
    if any(w in t for w in ['compare', 'differentiate', 'contrast']):
        return "comparison"
    return "descriptive"


# ─── Main Analysis Function ──────────────────────────────────────────────────

def analyze_document(file_path: str, filename: str = "", source_url: str = "") -> AnalysisResult:
    """
    Analyze a PDF or image file and extract metadata and questions.

    Args:
        file_path: Path to the file on disk
        filename: Original filename (used for extension detection)

    Returns:
        AnalysisResult with extracted data
    """
    result = AnalysisResult()

    # Determine file type
    ext = os.path.splitext(filename or file_path)[1].lower()

    if ext in SUPPORTED_PDF_EXTENSIONS:
        result.file_type = "pdf"
    elif ext in SUPPORTED_IMAGE_EXTENSIONS:
        result.file_type = "image"
    else:
        result.error = f"Unsupported file type: {ext}"
        return result

    ocr_reason = ""
    try:
        # Extract text
        if result.file_type == "pdf":
            raw_text, page_count = extract_text_from_pdf(file_path)
            result.page_count = page_count

            # If text extraction yielded little or no text, try OCR (opt-in:
            # the ONNX engine OOMs 512MB containers, see config.ENABLE_OCR)
            if len(raw_text.strip()) < 50:
                try:
                    ocr_text, _ = ocr_pdf(file_path)
                except ValueError as ocr_err:
                    logger.info(f"OCR skipped: {ocr_err}")
                    ocr_reason = str(ocr_err)
                    ocr_text = ""
                if len(ocr_text.strip()) > len(raw_text.strip()):
                    raw_text = ocr_text
                    logger.info(f"OCR yielded {len(ocr_text)} characters")
                else:
                    logger.warning("OCR did not improve extraction")
                if _last_page_metrics:
                    result.image_metrics = {"pages": list(_last_page_metrics)}
        else:
            # Photographed page: orient, rectify, clean up, then read it.
            from PIL import Image as _PILImage
            photo = _PILImage.open(file_path)
            raw_text, metrics = _ocr_prepared_page(photo)
            result.image_metrics = metrics
            result.page_count = 1

        result.raw_text = raw_text

        if not raw_text.strip():
            result.error = ocr_reason or (
                "Could not extract any text from the document. The file may be "
                "corrupted or the image quality too low for OCR."
            )
            return result

        # Extract metadata
        result.metadata = extract_metadata(raw_text, source_url=source_url)

        # Extract questions
        result.questions = extract_questions(raw_text)

        # Detect sections
        result.sections = detect_sections(raw_text)

        # Calculate overall confidence
        confidences = [result.metadata.confidence]
        if result.questions:
            confidences.append(0.8)  # Bonus for finding questions
        if result.sections:
            confidences.append(0.9)
        result.confidence = round(sum(confidences) / len(confidences), 2)

        result.success = True
        logger.info(
            f"Analysis complete: {len(result.questions)} questions, "
            f"metadata confidence={result.metadata.confidence}, "
            f"sections={len(result.sections)}"
        )

    except Exception as e:
        logger.error(f"Document analysis failed: {e}", exc_info=True)
        result.error = f"Analysis failed: {str(e)}"

    return result


def validate_file(file_content: bytes, filename: str) -> Dict[str, Any]:
    """
    Validate an uploaded file before processing.

    Args:
        file_content: Raw file bytes
        filename: Original filename

    Returns:
        Dict with 'valid' bool and 'error' message if invalid
    """
    if not filename:
        return {"valid": False, "error": "No filename provided"}

    ext = os.path.splitext(filename)[1].lower()

    if ext not in SUPPORTED_EXTENSIONS:
        supported = ', '.join(sorted(SUPPORTED_EXTENSIONS))
        return {
            "valid": False,
            "error": f"Unsupported file type '{ext}'. Supported formats: {supported}"
        }

    if len(file_content) == 0:
        return {"valid": False, "error": "The file is empty. Please upload a valid file."}

    if len(file_content) > MAX_FILE_SIZE:
        max_mb = MAX_FILE_SIZE // (1024 * 1024)
        return {
            "valid": False,
            "error": f"File size exceeds {max_mb}MB limit. Please upload a smaller file."
        }

    # Check for corrupted files by verifying magic bytes
    if ext in SUPPORTED_PDF_EXTENSIONS:
        if not file_content[:5] == b'%PDF-':
            return {"valid": False, "error": "The file does not appear to be a valid PDF."}
    elif ext in SUPPORTED_IMAGE_EXTENSIONS:
        # Check common image magic bytes
        valid_magic = False
        if ext in ('.jpg', '.jpeg'):
            valid_magic = file_content[:2] == b'\xff\xd8'
        elif ext == '.png':
            valid_magic = file_content[:8] == b'\x89PNG\r\n\x1a\n'
        elif ext == '.webp':
            valid_magic = file_content[:4] == b'RIFF' and file_content[8:12] == b'WEBP'
        if not valid_magic:
            return {"valid": False, "error": "The file appears to be corrupted or is not a valid image."}

    return {"valid": True, "error": None}
