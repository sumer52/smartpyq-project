"""Turn a paper photographed page by page into one uploadable document.

A paper submitted as several phone photos is a single paper, not five: the
uploader picks the pages in order, and this module stitches them into one PDF
so analysis, OCR, storage and the public PYQ record all keep working on one
file. A PDF is always sent on its own — mixing a PDF with loose images would
mean guessing where its pages belong.
"""

from __future__ import annotations

import io
import os
from typing import Iterable, Optional, Sequence

MAX_PAGES = 5
MAX_PAGE_BYTES = 50 * 1024 * 1024  # 50MB per page, same as the single-file limit
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

# Pixels are kept as-is; this only sets the PDF page size (pixels / DPI inches),
# so a ~2400px-wide phone photo lands near A4 instead of a 20-inch sheet.
PDF_RESOLUTION = 300


class PageSetError(ValueError):
    """A page set the caller should reject with a 400 and this message."""


def is_image_name(filename: str) -> bool:
    return os.path.splitext(filename or "")[1].lower() in IMAGE_EXTENSIONS


def _extension(filename: str) -> str:
    return os.path.splitext(filename or "")[1].lower()


def merge_images_to_pdf(pages: Sequence[tuple[str, bytes]]) -> bytes:
    """Combine images into one multi-page PDF, in the order given."""
    from PIL import Image, ImageOps

    images = []
    for filename, data in pages:
        try:
            image = Image.open(io.BytesIO(data))
            # Phone cameras record rotation in EXIF; without this a sideways
            # photo stays sideways in the PDF and OCR reads it poorly.
            image = ImageOps.exif_transpose(image)
            images.append(image.convert("RGB"))
        except Exception as exc:  # noqa: BLE001 - any decode failure is a bad page
            raise PageSetError(
                f"Could not read “{filename}”. Please choose a JPG, PNG or WEBP photo."
            ) from exc

    out = io.BytesIO()
    try:
        first, rest = images[0], images[1:]
        first.save(out, format="PDF", resolution=PDF_RESOLUTION,
                   save_all=True, append_images=rest)
    except Exception as exc:  # noqa: BLE001
        raise PageSetError("Could not combine those pages into a PDF. Please try again.") from exc
    return out.getvalue()


async def collect_pages(
    file: Optional[object],
    files: Optional[Iterable[object]],
) -> tuple[str, bytes]:
    """Resolve the submitted pages into one ``(filename, content)`` pair.

    ``file`` is the primary upload and ``files`` the extra page images the
    uploader picked after it. Returns the bytes unchanged when there is only
    one page; several images are merged into a single PDF named after the
    first page.
    """
    supplied = []
    if file is not None:
        supplied.append(file)
    supplied.extend(files or [])

    if not supplied:
        raise PageSetError("Please choose a file to upload.")
    if len(supplied) > MAX_PAGES:
        raise PageSetError(
            f"You can upload up to {MAX_PAGES} images of the same paper at once."
        )

    pages: list[tuple[str, bytes]] = []
    for upload in supplied:
        filename = getattr(upload, "filename", "") or ""
        ext = _extension(filename)
        if ext != ".pdf" and ext not in IMAGE_EXTENSIONS:
            supported = ".pdf, .jpg, .jpeg, .png, .webp"
            raise PageSetError(f"Unsupported file type. Supported formats: {supported}")
        data = await upload.read()
        if not data:
            raise PageSetError(f"“{filename}” is empty. Please choose a valid file.")
        if len(data) > MAX_PAGE_BYTES:
            raise PageSetError(f"“{filename}” is larger than 50MB. Please choose a smaller file.")
        pages.append((filename, data))

    if len(pages) == 1:
        return pages[0]

    if any(_extension(name) == ".pdf" for name, _ in pages):
        raise PageSetError(
            "Choose one PDF, or up to 5 images of the same paper — PDFs can't be combined with photos."
        )

    stem = os.path.splitext(pages[0][0])[0] or "paper"
    return f"{stem}-pages.pdf", merge_images_to_pdf(pages)
