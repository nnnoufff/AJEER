"""Converted violation tables: one clause per violation, cited with the page of the ORIGINAL PDF.

The two TGA violation tables are scanned images; OCR cannot read their cells. docs/converted/ holds readable text
versions (one block per violation, written from the page images). They start with a marker line and contain no form
feeds, so the normal page logic would call everything "p. 1". Instead each block carries its own page:

    AJEER-CONVERTED: violation-table v1 | <slug>
    ... header (ignored, never indexed) ...
    # المخالفة رقم 12 (Violation 12)
    ...fields...
    الصفحة الأصلية في ملف PDF (Original PDF page): 4

The block becomes one Segment: number = the violation reference (م), page = the original PDF page, text = the whole
block (violation and penalties stay together). Citations read "<label> §12 (p. 4)" with p. = the original PDF page.
"""

import re

MARKER = "AJEER-CONVERTED: violation-table"
_HEADING = re.compile(r"^# المخالفة رقم (\d+)\b", re.MULTILINE)
_PAGE = re.compile(r"Original PDF page\):\s*(\d+)\s*$", re.MULTILINE)


class ConvertedFormatError(ValueError):
    """A converted document that does not follow the format (missing page, repeated or out-of-order number)."""


def is_converted(text: str) -> bool:
    return text.lstrip("﻿ \n")[:200].startswith(MARKER)


def header(text: str) -> dict[str, str]:
    """{'slug', 'pdf_sha256', 'label', 'pages'} from the marker line and the header bullets."""
    first = text.lstrip("﻿ \n").split("\n", 1)[0]
    out = {"slug": first.split("|", 1)[1].strip() if "|" in first else ""}
    for key, pattern in (("pdf_sha256", r"^- SHA-256 of the source PDF: (\w+)"), ("label", r"^- Citation label: (.+)$"), ("pages", r"^- Original PDF pages: (\d+)")):
        m = re.search(pattern, text, re.MULTILINE)
        if m:
            out[key] = m.group(1).strip()
    return out


def parse(text: str):
    """Segments of a converted document. Raises ConvertedFormatError instead of guessing a page or a number."""
    from app.core.segment import Segment  # segment.py calls this module: import late

    text = text.lstrip("﻿")
    heads = list(_HEADING.finditer(text))
    if not heads:
        raise ConvertedFormatError("no violation blocks ('# المخالفة رقم N') found")
    segs: list[Segment] = []
    last_no = 0
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        block = text[m.start():end].strip()
        number = int(m.group(1))
        if number != last_no + 1:
            raise ConvertedFormatError(f"violation numbers must run 1, 2, 3...; found {number} after {last_no}")
        last_no = number
        pages = _PAGE.findall(block)
        if len(pages) != 1:
            raise ConvertedFormatError(f"violation {number}: expected one 'Original PDF page' line, found {len(pages)}")
        segs.append(Segment(str(number), int(pages[0]), block, len(segs)))
    return segs


_QUOTE_SKIP = ("# المخالفة رقم", "الرقم المرجعي", "النطاق (Scope)", "عنوان القسم", "الوثيقة المصدر", "الصفحة الأصلية")


def is_block(text: str) -> bool:
    return text.startswith("# المخالفة رقم")


def answer_quote(block: str) -> str:
    """The lines of a violation block that answer a question (description, classification, fines, penalties,
    repetitions, and any manual-verification note), verbatim, one line each. The reference and the original page are
    in the citation, so they are not repeated; a 'Conditions and notes' line that holds only the boilerplate is dropped."""
    keep = []
    for ln in block.split("\n"):
        ln = ln.strip()
        if not ln or ln.startswith(_QUOTE_SKIP):
            continue
        if ln.startswith("شروط وملاحظات") and "Requires manual verification" not in ln:
            continue
        keep.append(ln)
    return " | ".join(keep)


_INDEX_KEEP = ("وصف المخالفة", "تصنيف المخالفة", "الغرامة المالية عند", "العقوبة غير المالية")
NL = chr(10)
_PAREN = re.compile(r"\s*\([A-Za-z][^)]*\)")


def search_text(block: str) -> str:
    """What is matched for a violation block: its number, description, classification, first-offence fine and penalty,
    without the field-name boilerplate (scope, source line, English labels, repetitions) that every block shares.
    The shared boilerplate made all blocks look alike to the embedding model; the full block is still what is cited."""
    num = _HEADING.match(block)
    keep = [f"المخالفة رقم {num.group(1)}"] if num else []
    for ln in block.split(NL):
        if ln.startswith(_INDEX_KEEP):
            label, _, value = ln.partition(":")
            keep.append(f"{_PAREN.sub('', label).split('—')[0].strip()}: {value.strip()}")
    return NL.join(keep)
