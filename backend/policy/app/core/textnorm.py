"""Arabic + English text normalisation shared by OCR, extraction and retrieval."""

import re
import unicodedata

PAGE_BREAK = "\f"  # extract_text() separates pages with a form feed

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫٬", "01234567890123456789.,")
_DIACRITICS = re.compile(r"[ً-ٰٟۖ-ۭ]")
_TATWEEL = "ـ"
_SEARCH_MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"})
_ARABIC = re.compile(r"[؀-ۿ]")
_WORD = re.compile(r"[^\W_]+", re.UNICODE)

_STOP = set(
    """
    a an the and or of to in on at for by with from is are was were be been it this that these those as
    i you he she we they my your our me can could may might do does did will would should shall what
    which who whom when where why how if then than there here any all no not
    في من الى إلى على عن مع او أو و ثم ان إن أن كان تكون يكون هذا هذه ذلك تلك التي الذي الذين ما ماذا متى
    كيف هل لماذا اين أين اذا إذا لا لم لن قد كل اي أي هو هي هم انا أنا انت أنت نحن عند لدى بعد قبل حتى
    ابي أبي ابغى ابغي ودي وش ايش كم يعني اقدر أقدر ممكن لازم يكون تكون عندكم عندك عندي الحين اللي مو مب ليش
    شلون وين يصير اسوي
    """.split()
)
_STOP = {w.translate(_SEARCH_MAP) for w in _STOP}
_PREFIXES = ("وبال", "وكال", "فبال", "وال", "بال", "كال", "فال", "لل", "ال")


def to_ascii_digits(text: str) -> str:
    return text.translate(_DIGITS)


def clean_text(text: str) -> str:
    """Readable clean-up kept in stored text: presentation forms, tatweel, digits, spaces. Keeps lines and pages."""
    text = unicodedata.normalize("NFKC", text).replace(_TATWEEL, "")
    text = to_ascii_digits(text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t ​-‏‪-‮⁦-⁩]+", " ", text)
    return "\n".join(line.strip() for line in text.split("\n"))


def for_search(text: str) -> str:
    """Matching form: no diacritics, unified alef/ya/ta marbuta, lower case. Not for display."""
    text = clean_text(text)
    text = _DIACRITICS.sub("", text).translate(_SEARCH_MAP)
    return text.lower()


def _stem(tok: str) -> str:
    if _ARABIC.search(tok):
        for p in _PREFIXES:
            if tok.startswith(p) and len(tok) - len(p) >= 3:
                return tok[len(p):]
        if tok.startswith(("و", "ب", "ل", "ف")) and len(tok) >= 4:  # "لعمر" -> "عمر"
            return tok[1:]
        return tok
    if len(tok) > 4 and tok.endswith("ies"):
        return tok[:-3] + "y"
    if len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss"):
        return tok[:-1]
    return tok


def tokenize(text: str) -> list[str]:
    """Tokens for BM25: normalised words, stop words removed, light Arabic prefix stripping."""
    out = []
    for tok in _WORD.findall(for_search(text)):
        if tok in _STOP or (len(tok) < 2 and not tok.isdigit()):
            continue
        out.append(_stem(tok))
    return out


def tokens_match(a: str, b: str) -> bool:
    if a == b:
        return True
    short, long_ = sorted((a, b), key=len)
    return len(short) >= 4 and long_.startswith(short)


def is_arabic(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum(1 for c in letters if _ARABIC.match(c)) / len(letters) > 0.3


_NUM = re.compile(r"(?<![\d.])\d{1,3}(?:,\d{3})+(?:\.\d+)?|(?<![\d.,])\d+(?:\.\d+)?")


def numbers_in(text: str) -> set[float]:
    """Every number in the text as a float ('2,000' and '٢٠٠٠' both give 2000.0)."""
    vals = set()
    for m in _NUM.finditer(to_ascii_digits(unicodedata.normalize("NFKC", text))):
        try:
            vals.add(float(m.group().replace(",", "")))
        except ValueError:
            pass
    return vals


def meaningful_chars(text: str) -> int:
    return sum(1 for c in text if c.isalnum())


def fix_visual_order(page_text: str) -> str:
    """Some PDFs store Arabic in visual (reversed) order. Reverse lines only when the page clearly is.

    Signal: reversed Arabic shows the article 'ال' at word ends ('لا' at the end) far more often than at starts.
    """
    words = [w for w in re.findall(r"[؀-ۿ]+", page_text) if len(w) >= 4]
    starts = sum(1 for w in words if w.startswith("ال"))
    ends = sum(1 for w in words if w.endswith("لا"))
    if len(words) < 8 or ends < 5 or ends < 3 * max(starts, 1):
        return page_text
    fixed = []
    for line in page_text.split("\n"):
        if not _ARABIC.search(line):
            fixed.append(line)
            continue
        rev = line[::-1]
        # put LTR runs (numbers, Latin) back in reading order
        fixed.append(re.sub(r"[A-Za-z0-9][A-Za-z0-9.,:/%\-]*", lambda m: m.group()[::-1], rev))
    return "\n".join(fixed)
