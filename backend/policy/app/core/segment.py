"""Split policy text into clauses with their number and page. Used by rag.chunk_policy and extract.

Headings recognised at the start of a line (Arabic or English):
  المادة (5) / المادة الخامسة / البند 4.2 / الفقرة 3   ·   Article 5 / Clause 4.2 / Section 3   ·   4.2 / 4.2. / 4) / 4-
Bare numbers ("1.", "2)") only start a new clause when they follow the current number (4.2 -> 4.3, 4.2.1, 5, 5.1);
otherwise they are list items inside the current clause. Pages come from the \\f separators of extract_text().
"""

import difflib
import re
from dataclasses import dataclass

from app.core import converted
from app.core.textnorm import PAGE_BREAK, for_search, meaningful_chars

MAX_CHARS = 1400  # longer clauses are split into parts that keep the same reference

_ORDINALS = {
    "الاولي": 1, "الاول": 1, "الثانيه": 2, "الثاني": 2, "الثالثه": 3, "الثالث": 3, "الرابعه": 4, "الرابع": 4,
    "الخامسه": 5, "الخامس": 5, "السادسه": 6, "السادس": 6, "السابعه": 7, "السابع": 7, "الثامنه": 8, "الثامن": 8,
    "التاسعه": 9, "التاسع": 9, "العاشره": 10, "العاشر": 10,
}
# "الحاديه عشره" (11) uses the same units plus "عشر"; 11 has its own unit word
_UNITS = {**_ORDINALS, "الحاديه": 1, "الحادي": 1}
_TEENS_WORD = {"عشر", "عشره"}
_TENS = {
    "العشرون": 20, "العشرين": 20, "الثلاثون": 30, "الثلاثين": 30, "الاربعون": 40, "الاربعين": 40,
    "الخمسون": 50, "الخمسين": 50, "الستون": 60, "الستين": 60, "السبعون": 70, "السبعين": 70,
    "الثمانون": 80, "الثمانين": 80, "التسعون": 90, "التسعين": 90,
}
_HUNDRED = {"المايه", "المائه", "الميه"}  # for_search() writes the hamza of "المائة" as ya
# matched against for_search() text: alef/ta marbuta are already unified
_KEYWORD = re.compile(
    r"^(?P<kw>الماده|ماده|البند|بند|الفقره|فقره|article|clause|section|art\.)\s*"
    r"[\(\[]?\s*(?P<rest>.*)$",
    re.IGNORECASE,
)
_DIGITS = re.compile(r"(\d+(?:\.\d+){0,3})\s*[\)\]]?\s*(?:[:.\-–)|]|$|\s)")
# structural headings that title a group of clauses; they are search context, not clauses of their own
_PART = re.compile(r"^(?P<kw>الباب|الفصل|القسم|part|chapter)\s+(?P<rest>\S.*)$", re.IGNORECASE)
_ADVERB = {"اولا": 1, "ثانيا": 2, "ثالثا": 3, "رابعا": 4, "خامسا": 5, "سادسا": 6, "سابعا": 7, "ثامنا": 8, "تاسعا": 9, "عاشرا": 10}
_NUMBERED = re.compile(r"^[\(\[]?(\d{1,2}(?:\.\d{1,2}){0,3})(?:[.)\]\-–]|\s)\s*\S")
_BLANKS = re.compile(r"\n\s*\n+")


@dataclass
class Segment:
    number: str | None  # "4.2", or None for unnumbered text
    page: int  # page where this part starts (1-based)
    text: str
    ordinal: int  # position in the document
    para: int = 1  # paragraph on the page, for unnumbered text
    context: str = ""  # title of the parent heading ("المادة 4: التأمين"), used for search, never shown as quote
    is_part: bool = False  # a structural heading line (الباب / القسم / أولاً), kept only as context of what follows


def _parse_ordinal_words(words: list[str]) -> int | None:
    """'الخامسة والعشرون' -> 25, 'الحادية عشرة' -> 11, 'الأولى' -> 1 (words come from for_search())."""
    toks = [("ال" + w[3:] if w.startswith("وال") else w) for w in words]
    if not toks:
        return None
    if toks[0] in _HUNDRED:
        rest = _parse_ordinal_words(toks[1:]) if len(toks) > 1 else 0
        return None if rest is None else 100 + rest
    if len(toks) == 1:
        t = toks[0]
        return _ORDINALS.get(t) or _TENS.get(t)
    if len(toks) == 2:
        if toks[0] in _UNITS and toks[1] in _TEENS_WORD:
            return 10 + _UNITS[toks[0]]
        if toks[0] in _UNITS and toks[1] in _TENS:
            return _TENS[toks[1]] + _UNITS[toks[0]]
    return None


def _parse_number(raw: str) -> list[int] | None:
    raw = raw.strip()
    if raw in _ORDINALS:
        return [_ORDINALS[raw]]
    if re.fullmatch(r"\d+(?:\.\d+)*", raw):
        return [int(x) for x in raw.split(".")]
    return None


def _is_successor(cur: list[int] | None, new: list[int]) -> bool:
    if cur is None:
        return new[0] <= 2 and all(n <= 2 for n in new[1:])
    if new == cur + [1]:
        return True
    for i in range(len(cur)):
        head = cur[:i]
        for step in (1, 2):  # allow one missing number (OCR loss)
            nxt = head + [cur[i] + step]
            if new[: len(nxt)] == nxt and all(n == 1 for n in new[len(nxt):]):
                return True
    return False


_ARTICLE_KW = {"الماده", "ماده", "article", "art."}


class _State:
    """Where the segmenter is: the last numbered heading, the last article, the open section."""

    def __init__(self) -> None:
        self.cur: list[int] | None = None  # last numbered heading
        self.article: int | None = None  # last article (المادة / Article) number
        self.in_article = False  # numbered items inside an article stay in its text
        self.scope: int | None = None  # open section (القسم / أولاً): its items are numbered scope.k


def _keyword_heading(norm: str, st: _State) -> tuple[str, list[int], str] | None:
    """('article'|'item', number, title) for 'المادة 5', 'المادة الخامسة والعشرون', 'Clause 4.2', ..."""
    m = _KEYWORD.match(norm)
    if not m:
        return None
    kw, rest = m.group("kw").lower(), m.group("rest").strip().lstrip("([").strip()
    d = _DIGITS.match(rest)
    if d:
        return ("article" if kw in _ARTICLE_KW else "item"), _parse_number(d.group(1)) or [], rest[d.end():]
    words = re.findall(r"[ء-ي]+", rest.split(":")[0])[:3]
    for n in (3, 2, 1):
        if len(words) < n:
            continue
        val = _parse_ordinal_words(words[:n])
        if not val:
            continue
        tail = rest
        for w in words[:n]:  # text after the number words
            tail = tail.split(w, 1)[1] if w in tail else tail
        tail = tail.strip()
        # a sentence that merely starts with "المادة الخامسة ..." is a cross-reference, not a heading, unless the
        # number follows the previous article (some documents put the heading and text on one line)
        titled = not tail or tail[0] in ":.-–)|"
        follows = (st.article is None and val <= 2) or (st.article is not None and st.article < val <= st.article + 2)
        if titled or follows:
            return ("article" if kw in _ARTICLE_KW else "item"), [val], tail
    return None


_FUZZY_HEADING = re.compile(r"^(?P<junk>\S{2,10})\s+(?P<words>[^:]{2,40}?)\s*:\s*$")


def _fuzzy_article(norm: str, st: _State) -> list[int] | None:
    """Scanned headings where OCR damaged the word 'المادة' ('Galoll الثالثة:', 'المعادة الثامنة:') or one of the number
    words. Only a short line ending in a colon, and only the number that follows the previous article."""
    m = _FUZZY_HEADING.match(norm)
    if not m:
        return None
    junk = m.group("junk")
    if re.search(r"[ء-ي]", junk) and difflib.SequenceMatcher(None, junk, "الماده").ratio() < 0.6:
        return None
    nxt = (st.article or 0) + 1
    words = re.findall(r"[ء-ي]+", m.group("words"))
    if not words:
        return None
    val = _parse_ordinal_words(words) or next(
        (v for n in (2, 1) if len(words) >= n and (v := _parse_ordinal_words(words[-n:]))), None
    )
    if val is not None and (val == nxt or val == nxt + 1):
        return [val]
    last = words[-1] if not words[-1].startswith("وال") else "ال" + words[-1][3:]
    tens = _TENS.get(last)  # unit word unreadable ("aul] والثلاثون"): the tens word decides, the sequence gives the rest
    if tens and tens <= nxt <= tens + 9:
        return [nxt]
    return None


def _heading(line: str, st: _State) -> tuple[str, list[int] | None, str] | None:
    """(kind, number, title); kind: 'article' | 'item' (a clause), 'part' (context only)."""
    norm = for_search(line)
    hit = _keyword_heading(norm, st)
    if hit and hit[1]:
        return hit[0], hit[1], hit[2]
    fuzzy = _fuzzy_article(norm, st)
    if fuzzy:
        return "article", fuzzy, ""
    m = _PART.match(norm)
    if m:
        words = re.findall(r"[ء-ي]+", m.group("rest").split(":")[0])[:3]
        val = next((v for n in (3, 2, 1) if len(words) >= n and (v := _parse_ordinal_words(words[:n]))), None)
        if val and (":" in norm or len(norm) <= 60):
            return "part", [val] if m.group("kw") in ("القسم",) else None, line.strip()
    first = norm.split(":")[0].strip().split()
    if len(first) == 1 and first[0] in _ADVERB and ":" in norm[: len(first[0]) + 2]:
        return "part", [_ADVERB[first[0]]], line.strip()  # "أولاً: ..." opens a section
    m = _NUMBERED.match(norm)
    if m:
        num = _parse_number(m.group(1))
        if not num:
            return None
        if st.scope is not None and len(num) == 1 and not st.in_article:
            k = num[0]
            last = st.cur[1] if st.cur and len(st.cur) == 2 and st.cur[0] == st.scope else 0
            if (last == 0 and k <= 2) or last < k <= last + 2:
                return "item", [st.scope, k], ""
            return None
        if st.in_article and len(num) == 1:
            return None  # "1-", "2-" inside an article belong to its text
        if _is_successor(st.cur, num) or _same_parent(st.cur, num):
            return "item", num, ""
    return None


def _same_parent(cur: list[int] | None, new: list[int]) -> bool:
    """A dotted number under the article we are in ('5.4' while in 5.x), even if OCR lost 5.3: the parent vouches for it."""
    if not cur or len(new) < 2 or new[0] != cur[0]:
        return False
    last = cur[1] if len(cur) > 1 else 0
    return last < new[1] <= last + 3 and len(new) == 2


def _lead(text: str) -> str:
    """The opening of a clause that introduces a list ("المادة الأربعون: يلتزم مقدم الخدمة بالآتي:"), so every part of a
    long clause says who its items bind. Empty when the clause does not open with a short line ending in ':'."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    lead = []
    for ln in lines[:3]:
        lead.append(ln)
        if ln.endswith((":", "：")) and not re.fullmatch(r"(?:الماده|المادة|article|clause)[^:]*:", ln, re.IGNORECASE):
            joined = " ".join(lead)
            return joined if len(joined) <= 250 else ""
    return ""


def _split_long(text: str) -> list[str]:
    if len(text) <= MAX_CHARS:
        return [text]
    parts, buf = [], ""
    for sent in re.split(r"(?<=[.!?؟؛\n])\s+", text):
        if buf and len(buf) + len(sent) > MAX_CHARS:
            parts.append(buf.strip())
            buf = ""
        while len(sent) > MAX_CHARS:  # a single huge sentence
            parts.append(sent[:MAX_CHARS])
            sent = sent[MAX_CHARS:]
        buf += sent + " "
    if buf.strip():
        parts.append(buf.strip())
    return parts


def _fmt(num: list[int] | None) -> str | None:
    return ".".join(map(str, num)) if num else None


def _paragraph_blocks(body: str) -> list[str]:
    """Unnumbered text: one block per paragraph; short ones (titles) are grouped with what follows."""
    blocks, buf = [], ""
    for para in (b.strip() for b in _BLANKS.split(body)):
        if not para:
            continue
        buf = f"{buf}\n{para}" if buf else para
        if len(buf) >= 200:
            blocks.append(buf)
            buf = ""
    if buf:
        blocks.append(buf)
    return blocks


def _strip_running_lines(pages: list[str]) -> list[str]:
    """Drop page headers/footers (logo text, site, document title) that repeat at the top or bottom of many pages:
    they are not clauses and would otherwise be glued to the clause that happens to start or end the page."""
    if len(pages) < 4:
        return pages
    edge: list[set[str]] = []
    for page in pages:
        lines = [ln.strip() for ln in page.split("\n") if ln.strip()]
        edge.append({for_search(ln) for ln in lines[:3] + lines[-3:] if len(ln) <= 90})
    counts: dict[str, int] = {}
    for e in edge:
        for ln in e:
            counts[ln] = counts.get(ln, 0) + 1
    repeated = {ln for ln, n in counts.items() if n >= max(3, 0.4 * len(pages)) and meaningful_chars(ln) >= 3}
    if not repeated:
        return pages
    return ["\n".join(ln for ln in page.split("\n") if for_search(ln.strip()) not in repeated) for page in pages]


def _join_split_headings(lines: list[str]) -> list[str]:
    """Margin labels such as 'المادة' / 'الخامسة' on two lines are one heading ('المادة الخامسة')."""
    out: list[str] = []
    i = 0
    while i < len(lines):
        cur = lines[i]
        if for_search(cur).strip() in ("الماده", "ماده"):
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines):
                words = re.findall(r"[ء-ي]+", for_search(lines[j]))
                if 0 < len(words) <= 3 and _parse_ordinal_words(words):
                    out.append(f"{cur.strip()} {lines[j].strip()}")
                    i = j + 1
                    continue
        out.append(cur)
        i += 1
    return out


def segment(text: str) -> list[Segment]:
    """Clauses in document order. A clause that continues on the next page gets a part on that page."""
    if converted.is_converted(text):  # a readable copy of a violation table: one clause per violation, original page
        return converted.parse(text)
    raw: list[tuple[str | None, int, list[str], bool]] = []  # (number, page, lines, is_part_heading)
    st = _State()
    for page_no, page in enumerate(_strip_running_lines(text.split(PAGE_BREAK)), start=1):
        started = False
        for line in page.split("\n"):
            if not line.strip():
                if started:
                    raw[-1][2].append("")
                continue
            hit = _heading(line, st)
            if hit is not None:
                kind, num, _title = hit
                if kind == "part":
                    if num:  # a section: its numbered items are scope.k
                        st.scope, st.in_article, st.cur = num[0], False, [num[0]]
                    raw.append((None, page_no, [line], True))
                else:
                    st.cur = num
                    if kind == "article":
                        st.article, st.in_article, st.scope = num[0], True, None
                    raw.append((_fmt(num), page_no, [line], False))
            elif not started:  # first text on the page continues the open clause (or unnumbered text)
                raw.append((_fmt(st.cur), page_no, [line], False))
            else:
                raw[-1][2].append(line)
            started = True

    segments: list[Segment] = []
    paras: dict[int, int] = {}
    for number, page, lines, is_part in raw:
        if is_part:  # the heading line stands alone (it becomes context); what follows it is ordinary text
            title, lines = lines[0], lines[1:]
            seg = Segment(None, page, title.strip(), len(segments))
            seg.is_part = True
            segments.append(seg)
        body = "\n".join(lines).strip()
        blocks = [_BLANKS.sub("\n", body)] if number else _paragraph_blocks(body)
        for block in blocks:
            lead = _lead(block) if number else ""
            for i, part in enumerate(_split_long(block)):
                if meaningful_chars(part) < 3:
                    continue
                if i and lead:  # a later part of a long clause is a list item: keep who it binds
                    part = f"{lead} … {part}"
                para = 1
                if not number:
                    paras[page] = para = paras.get(page, 0) + 1
                segments.append(Segment(number, page, part, len(segments), para))
    return _fold_headings(segments)


def _fold_headings(segs: list[Segment]) -> list[Segment]:
    """A numbered heading line alone ('المادة 4: التأمين') followed by its sub-clauses (4.1, 4.2) is not a clause
    of its own: its title becomes the search context of those sub-clauses. Structural headings (الباب الثالث: ...,
    القسم الأول: ...) become the context of every clause under them."""
    titles: dict[str, str] = {}
    out: list[Segment] = []
    part_title = ""
    for i, s in enumerate(segs):
        nxt = segs[i + 1] if i + 1 < len(segs) else None
        if s.is_part and "\n" not in s.text and len(s.text) <= 120:
            part_title = s.text
            continue
        if s.number and "\n" not in s.text and len(s.text) <= 80 and nxt and nxt.number and nxt.number.startswith(s.number + "."):
            titles[s.number] = s.text
            continue
        if s.number:
            parents = [n for n in titles if s.number.startswith(n + ".")]
            s.context = " / ".join(titles[n] for n in sorted(parents, key=len))
        if part_title and not s.is_part:
            s.context = f"{part_title} / {s.context}" if s.context else part_title
        s.ordinal = len(out)
        out.append(s)
    return out


def ref_for(label: str, seg: Segment) -> str:
    """Citation shown to users, e.g. 'Policy §4.2 (p. 3)' or 'Policy p. 2 ¶3'."""
    if seg.number:
        return f"{label} §{seg.number} (p. {seg.page})"
    return f"{label} p. {seg.page} ¶{seg.para}"
