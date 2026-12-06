"""OCR and text extraction. Tests marked `real` run Tesseract and skip when it (or Arabic data) is missing."""

import io

import pytest

from app.config import settings
from app.core import ocr
from app.core.textnorm import PAGE_BREAK, fix_visual_order
from tests.conftest import tesseract_ready

pymupdf = pytest.importorskip("pymupdf")
needs_tesseract = pytest.mark.skipif(not tesseract_ready(), reason="Tesseract with ara+eng is not installed")

AR_CLAUSE = "المادة 4: التأمين. يتحمل المستأجر نسبة التحمل وقدرها 2,000 ريال عن كل حادث."


def text_pdf(pages: list[str]) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), text, fontsize=11)
    return doc.tobytes()


def arabic_page_png(text: str = AR_CLAUSE) -> bytes:
    """A correctly shaped RTL Arabic page rendered to PNG (MuPDF's HTML engine shapes Arabic)."""
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_htmlbox(pymupdf.Rect(40, 40, 560, 400), f'<p dir="rtl" style="font-size:16px">{text}</p>')
    return page.get_pixmap(dpi=300, colorspace=pymupdf.csGRAY).tobytes("png")


def scanned_pdf(pngs: list[bytes]) -> bytes:
    """Image-only PDF: no text layer at all, like a scanner produces."""
    doc = pymupdf.open()
    for png in pngs:
        page = doc.new_page()
        page.insert_image(page.rect, stream=png)
    return doc.tobytes()


# ---------------------------------------------------------------- no Tesseract needed


def test_text_file_keeps_pages():
    raw = f"page one{PAGE_BREAK}page two{PAGE_BREAK}page three".encode()
    pages = ocr.extract_pages(raw, "policy.txt")
    assert [p.number for p in pages] == [1, 2, 3]
    assert ocr.extract_text(raw, "policy.txt").split(PAGE_BREAK)[1] == "page two"


def test_pdf_text_layer_keeps_page_boundaries():
    data = text_pdf(["Article 1 Rental requirements. The renter must be at least 21 years old.",
                     "Article 2 Insurance. The deductible is SAR 2,000 per accident."])
    pages = ocr.extract_pages(data, "p.pdf")
    assert [p.method for p in pages] == ["text", "text"]
    text = ocr.extract_text(data, "p.pdf")
    first, second = text.split(PAGE_BREAK)
    assert "21 years" in first and "2,000" in second


@pytest.mark.parametrize(
    ("data", "name", "code"),
    [
        (b"", "p.pdf", "empty_file"),
        (b"hello", "p.docx", "unsupported_file"),
        (b"not a pdf", "p.pdf", "invalid_pdf"),
        (b"\xff\xfe\x00bad", "p.txt", "invalid_text"),
        (b"   \n\n  ", "p.txt", "no_text"),
    ],
)
def test_explicit_errors_never_empty_text(data, name, code):
    with pytest.raises(ocr.OCRError) as e:
        ocr.extract_text(data, name)
    assert e.value.code == code


def test_arabic_digits_and_presentation_forms_are_normalised():
    raw = "ﻧﺴﺒﺔ ﺍﻟﺘﺤﻤﻞ ٢٬٠٠٠ ﺭﻳﺎﻝ".encode()
    text = ocr.extract_text(raw, "p.txt")
    assert "نسبة التحمل 2,000 ريال" in text


def test_shaped_arabic_text_layer_is_flagged_for_ocr():
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_htmlbox(pymupdf.Rect(40, 40, 560, 300), f'<p dir="rtl">{AR_CLAUSE}</p>')
    raw = pymupdf.open(stream=doc.tobytes(), filetype="pdf")[0].get_text()
    assert ocr.arabic_layer_unreliable(raw)  # MuPDF writes visual-order presentation forms
    assert not ocr.arabic_layer_unreliable("يتحمل المستأجر نسبة التحمل وقدرها 2,000 ريال عن كل حادث يقع.")


SWAPPED_LAYER = "املركبات على اإللزامي للتأمين املوحدة الوثيقة هذه السعودي املركزي للبنك املمنوحة"
CORRECT_LAYER = "المركبات على الإلزامي للتأمين الموحدة الوثيقة هذه السعودي المركزي للبنك الممنوحة كامل"


def test_swapped_ligature_text_layer_is_flagged_for_ocr(monkeypatch):
    # Word-processor PDFs (real SAMA insurance documents) extract lam-alef/lam-meem ligatures in swapped order.
    assert ocr.ligature_layer_unreliable(SWAPPED_LAYER)
    assert not ocr.ligature_layer_unreliable(CORRECT_LAYER)
    monkeypatch.setattr(settings, "pdf_text_layer", "auto")
    assert ocr._needs_ocr(SWAPPED_LAYER * 3)
    assert not ocr._needs_ocr(CORRECT_LAYER * 3)
    monkeypatch.setattr(settings, "pdf_text_layer", "text")
    assert not ocr._needs_ocr(SWAPPED_LAYER * 3)  # an explicit operator choice is respected


def test_ligature_signature_ignores_short_or_legitimate_text():
    assert not ocr.ligature_layer_unreliable("املركبات")  # too few words to judge
    assert not ocr.ligature_layer_unreliable("كامل شامل ساحل الاسم " * 6)  # "امل" inside a word is normal


def test_visual_order_fix_only_when_clearly_reversed():
    logical = "يتحمل المستأجر التأمين الشامل والالتزامات المالية الكاملة في الحالات المذكورة"
    reversed_line = logical[::-1]
    page = "\n".join([reversed_line] * 3)
    assert fix_visual_order(page).split("\n")[0] == logical
    assert fix_visual_order(logical) == logical


def test_missing_tesseract_is_explicit(monkeypatch):
    monkeypatch.setattr(settings, "tesseract_cmd", "C:/no/such/tesseract.exe")
    with pytest.raises(ocr.OCRError) as e:
        ocr.extract_text(scanned_pdf([arabic_page_png()]), "scan.pdf")
    assert e.value.code == "ocr_unavailable"


# ---------------------------------------------------------------- real Tesseract


@pytest.mark.real
@needs_tesseract
def test_scanned_arabic_pdf_is_ocrd():
    pages = ocr.extract_pages(scanned_pdf([arabic_page_png()]), "scan.pdf")
    assert pages[0].method == "ocr"
    assert "نسبة التحمل" in pages[0].text and "2,000" in pages[0].text and "ريال" in pages[0].text


@pytest.mark.real
@needs_tesseract
def test_scanned_pdf_mixed_pages_keep_order():
    data = scanned_pdf([arabic_page_png("الصفحة الأولى: شروط الاستئجار والعمر"), arabic_page_png("الصفحة الثانية: التأمين الشامل")])
    text = ocr.extract_text(data, "scan.pdf")
    p1, p2 = text.split(PAGE_BREAK)
    assert "الأولى" in p1 and "الثانية" in p2


@pytest.mark.real
@needs_tesseract
def test_shaped_arabic_pdf_is_read_in_logical_order():
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_htmlbox(pymupdf.Rect(40, 40, 560, 300), f'<p dir="rtl" style="font-size:16px">{AR_CLAUSE}</p>')
    pages = ocr.extract_pages(doc.tobytes(), "shaped.pdf")
    assert pages[0].method == "ocr"
    assert "يتحمل المستأجر نسبة التحمل" in pages[0].text


@pytest.mark.real
@needs_tesseract
def test_image_english_and_arabic():
    from PIL import Image

    png = arabic_page_png("Deductible: SAR 2,000 — نسبة التحمل")
    buf = io.BytesIO()
    Image.open(io.BytesIO(png)).save(buf, format="JPEG")
    text = ocr.extract_text(buf.getvalue(), "photo.jpg")
    assert "2,000" in text and "Deductible" in text and "نسبة التحمل" in text


@pytest.mark.real
@needs_tesseract
def test_blank_scan_is_an_error_not_empty_text():
    from PIL import Image

    buf = io.BytesIO()
    Image.new("L", (1200, 1600), 255).save(buf, format="PNG")
    with pytest.raises(ocr.OCRError) as e:
        ocr.extract_text(scanned_pdf([buf.getvalue()]), "blank.pdf")
    assert e.value.code == "no_text"


@pytest.mark.real
@needs_tesseract
def test_missing_language_is_explicit(monkeypatch):
    monkeypatch.setattr(settings, "ocr_langs", "zzz")
    with pytest.raises(ocr.OCRError) as e:
        ocr.extract_text(scanned_pdf([arabic_page_png()]), "scan.pdf")
    assert e.value.code == "ocr_language_missing"
