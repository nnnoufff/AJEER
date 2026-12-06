"""Policy OCR — Member 2.

PDF: the text layer is read page by page (PyMuPDF). A page with no usable text layer (scanned page, broken font
mapping) is rendered and read with Tesseract (`ara+eng`). Images go straight to Tesseract. UTF-8 text files are
accepted too (useful for typed policies and tests).

Pages are kept: extract_text() joins them with a form feed (\\f), so page N is text.split("\\f")[N-1].
Failures are explicit (OCRError with a code); empty text is never returned silently.
"""

import io
import logging
import os
import re
from dataclasses import dataclass

from app.config import settings
from app.core.textnorm import PAGE_BREAK, clean_text, fix_visual_order, meaningful_chars

log = logging.getLogger(__name__)

MIN_PAGE_CHARS = 25  # below this a PDF page is treated as scanned and OCR'd
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
TEXT_EXT = {".txt", ".md"}
SUPPORTED = sorted({".pdf"} | IMAGE_EXT | TEXT_EXT)


class OCRError(Exception):
    """Text could not be extracted. `code` is stable for API clients; the message says why."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class Page:
    number: int  # 1-based
    text: str
    method: str  # "text" (PDF text layer), "ocr" (Tesseract) or "plain" (text file)


def _ext(filename: str) -> str:
    return os.path.splitext(filename or "")[1].lower()


def _kind(file_bytes: bytes, filename: str) -> str:
    if file_bytes[:5] == b"%PDF-":
        return "pdf"
    ext = _ext(filename)
    if ext in TEXT_EXT:
        return "text"
    if ext in IMAGE_EXT or file_bytes[:8] == b"\x89PNG\r\n\x1a\n" or file_bytes[:3] == b"\xff\xd8\xff":
        return "image"
    if ext == ".pdf":
        raise OCRError("invalid_pdf", f"{filename} has a .pdf name but is not a PDF file.")
    raise OCRError("unsupported_file", f"Unsupported file type '{ext or '?'}'. Supported: {', '.join(SUPPORTED)}.")


def _tesseract():
    try:
        import pytesseract
    except ImportError as e:  # pragma: no cover - dependency missing
        raise OCRError("ocr_unavailable", "pytesseract is not installed.") from e
    if settings.tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
    return pytesseract


def ocr_status() -> dict:
    """Tesseract version and languages, for /health. Never raises."""
    try:
        t = _tesseract()
        langs = set(t.get_languages(config=""))
        need = set(settings.ocr_langs.split("+"))
        return {"tesseract": str(t.get_tesseract_version()), "langs": sorted(langs & need), "missing": sorted(need - langs)}
    except Exception as e:  # noqa: BLE001 - health must not fail
        return {"tesseract": None, "error": str(e).splitlines()[0][:200]}


# Tesseract's glyph-size window is narrow and erratic: a page of large glyphs can read at 0.35x and fail at 0.5x, and the
# right factor changes with the dpi. A page that comes back (almost) empty is therefore tried at a few smaller sizes.
_RETRY_SCALES = (0.5, 0.35, 0.25)


def _ocr_image(img) -> str:
    """Tesseract on one page. Tesseract misses very large glyphs (big titles, short pages scanned at high dpi),
    so a page that comes back (almost) empty is read again at smaller sizes and the longest result is kept."""
    img = img.convert("L")
    text = _tesseract_once(img)
    if meaningful_chars(text) < 40 and min(img.size) >= 800:
        from PIL import Image

        for scale in _RETRY_SCALES:
            retry = _tesseract_once(img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS))
            if meaningful_chars(retry) > meaningful_chars(text):
                text = retry
            if meaningful_chars(text) >= 40:
                break
    return text


def _tesseract_once(img) -> str:
    t = _tesseract()
    try:
        return t.image_to_string(img, lang=settings.ocr_langs, config="--psm 3")
    except t.TesseractNotFoundError as e:
        raise OCRError(
            "ocr_unavailable",
            "Tesseract is not installed or not on PATH (set TESSERACT_CMD). Scanned pages cannot be read.",
        ) from e
    except t.TesseractError as e:
        msg = str(e)
        if "Failed loading language" in msg or "traineddata" in msg:
            raise OCRError(
                "ocr_language_missing",
                f"Tesseract language data missing for '{settings.ocr_langs}' (install tesseract-ocr-ara / set TESSDATA_PREFIX).",
            ) from e
        raise OCRError("ocr_failed", f"Tesseract failed: {msg[:300]}") from e


def _looks_broken(text: str) -> bool:
    """Text layers with a broken font mapping give private-use glyphs or (cid:NN) codes instead of letters."""
    if "(cid:" in text:
        return True
    odd = sum(1 for c in text if "\ue000" <= c <= "\uf8ff" or c == "\ufffd")
    return odd > 0.2 * max(meaningful_chars(text), 1)


_PRESENTATION = re.compile(r"[ﭐ-﷿ﹰ-﻿]")
_ARABIC_ANY = re.compile(r"[؀-ۿﭐ-﷿ﹰ-﻿]")
_LATIN_IN_ARABIC = re.compile(
    r"[؀-ۿﭐ-﷿ﹰ-﻿][Ā-ɏ]|[Ā-ɏ][؀-ۿﭐ-﷿ﹰ-﻿]"
)


def arabic_layer_unreliable(raw: str) -> bool:
    """Arabic text layers made of shaped glyphs (presentation forms) usually come out in visual order, with word
    order reversed and some letters mis-mapped; such a page is read with OCR instead."""
    arabic = len(_ARABIC_ANY.findall(raw))
    if arabic < 20:
        return False
    return len(_PRESENTATION.findall(raw)) > 0.3 * arabic or bool(_LATIN_IN_ARABIC.search(raw))


_ARABIC_WORD = re.compile(r"[\u0600-\u06ff]+")
# Ligature glyphs (lam-alef, lam-meem, ...) extracted in visual order turn "al" + hamza/meem/jeem into the sequences
# alef+hamza-alef+lam and alef+meem+lam at a word start (e.g. "AMLRKBAT" for "ALMRKBAT"). In correct Arabic these
# sequences almost never start a word.
_SWAPPED_LIGATURE = re.compile(
    r"(?<![\u0600-\u06ff])[\u0648\u0628\u0641\u0644]?\u0627(?:[\u0623\u0625\u0622]\u0644|[\u0645\u062c\u062d\u062e]\u0644)"
)


def ligature_swap_ratio(raw: str) -> tuple[int, float]:
    """(hits, share of Arabic words) of the swapped-ligature signature in a text layer."""
    words = _ARABIC_WORD.findall(raw)
    if len(words) < 8:
        return 0, 0.0
    hits = len(_SWAPPED_LIGATURE.findall(raw))
    return hits, hits / len(words)


def ligature_layer_unreliable(raw: str) -> bool:
    """True when the text layer shows the swapped-ligature signature (a font/extraction fault, not the writer's)."""
    hits, ratio = ligature_swap_ratio(raw)
    return hits >= 2 and ratio >= 0.01


def _needs_ocr(raw: str) -> bool:
    mode = settings.pdf_text_layer
    if mode == "ocr":
        return True
    if meaningful_chars(raw) < MIN_PAGE_CHARS or _looks_broken(raw):
        return True
    return mode == "auto" and (arabic_layer_unreliable(raw) or ligature_layer_unreliable(raw))


def _pdf_pages(file_bytes: bytes, filename: str) -> list[Page]:
    try:
        import pymupdf as fitz
    except ImportError as e:  # pragma: no cover
        raise OCRError("pdf_unavailable", "PyMuPDF is not installed.") from e
    from PIL import Image

    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as e:  # noqa: BLE001 - PyMuPDF raises several types
        raise OCRError("invalid_pdf", f"{filename} could not be opened as a PDF: {e}") from e
    if doc.needs_pass:
        raise OCRError("encrypted_pdf", f"{filename} is password protected.")
    pages = []
    raws = [page.get_text("text", sort=True) for page in doc]
    # One bad page means the PDF's font is bad everywhere: pages with too few words to show the signature follow the rest.
    flagged = sum(1 for r in raws if ligature_layer_unreliable(r))
    arabic_pages = sum(1 for r in raws if len(_ARABIC_WORD.findall(r)) >= 8)
    doc_garbled = settings.pdf_text_layer == "auto" and flagged >= 2 and flagged >= 0.3 * max(arabic_pages, 1)
    for i, page in enumerate(doc, start=1):
        text = raws[i - 1]
        method = "text"
        if _needs_ocr(text) or (doc_garbled and len(_ARABIC_WORD.findall(text)) >= 3):
            pix = page.get_pixmap(dpi=settings.ocr_dpi, colorspace=fitz.csGRAY)
            text = _ocr_image(Image.open(io.BytesIO(pix.tobytes("png"))))
            method = "ocr"
        else:
            text = fix_visual_order(clean_text(text))
        pages.append(Page(i, clean_text(text), method))
    return pages


def _image_pages(file_bytes: bytes, filename: str) -> list[Page]:
    from PIL import Image, ImageSequence, UnidentifiedImageError

    try:
        img = Image.open(io.BytesIO(file_bytes))
    except UnidentifiedImageError as e:
        raise OCRError("invalid_image", f"{filename} is not a readable image.") from e
    return [Page(i, clean_text(_ocr_image(frame.copy())), "ocr") for i, frame in enumerate(ImageSequence.Iterator(img), start=1)]


def _text_pages(file_bytes: bytes, filename: str) -> list[Page]:
    try:
        raw = file_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise OCRError("invalid_text", f"{filename} is not UTF-8 text.") from e
    return [Page(i, clean_text(p), "plain") for i, p in enumerate(raw.split(PAGE_BREAK), start=1)]


def extract_pages(file_bytes: bytes, filename: str) -> list[Page]:
    """Text of every page, in order. Raises OCRError if the file is unreadable or has no text at all."""
    if not file_bytes:
        raise OCRError("empty_file", f"{filename or 'The file'} is empty.")
    kind = _kind(file_bytes, filename)
    pages = {"pdf": _pdf_pages, "image": _image_pages, "text": _text_pages}[kind](file_bytes, filename)
    if not pages or sum(meaningful_chars(p.text) for p in pages) == 0:
        raise OCRError("no_text", f"No text could be read from {filename} ({len(pages)} page(s)).")
    blank = [p.number for p in pages if meaningful_chars(p.text) == 0]
    if blank:
        log.warning("%s: no text on page(s) %s", filename, blank)
    log.info("%s: %d page(s), methods=%s", filename, len(pages), sorted({p.method for p in pages}))
    return pages


def extract_text(file_bytes: bytes, filename: str) -> str:
    """Return the full text of a policy file (PDF or image, Arabic and English). Pages are separated by \\f."""
    return PAGE_BREAK.join(p.text for p in extract_pages(file_bytes, filename))
