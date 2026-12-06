# TGA violation tables: conversion to readable text

Prepared by Member 2 (Policy). Status: **committing the converted files was approved by Nouf (Member 4); the 23 flagged entries are still unverified.** The converted files are a readable
representation of the two supplied PDFs for Policy retrieval. They are **not** an official or updated regulation, and
the fines in them are **unverified** (they come from a table that was not checked against the official regulation text).

## Source files and outputs

| | Private-car table | Apps table |
|---|---|---|
| Source PDF (in `data/raw/policy/violation_tables/tga/`, git-ignored, unchanged) | `جدول تصنيف المخالفات والعقوبات للائحة التنفيذية لنشاط تأجير السيارات الخاصة ونشاط الوساطة في تأجير السيارات الخاصة.pdf` | `جدول تصنيف المخالفات والعقوبات للائحة التنفيذية لأنشطة تأجير السيارات الخاصة والوساطة في تأجير السيارات الخاصة عبر التطبيقات الإلكترونية.pdf` |
| SHA-256 | `b55d77d7c2d1c3560469e693f7453cb8f389022f3b3ac963b28c475f684bbd4e` | `3c1694ffbaa5a4a46916a30a7274e4ba62ed6f21aaac245f912aa772c182b507` |
| PDF pages | 17 | 12 |
| Converted file | `tga_violations_private_car.md` | `tga_violations_apps.md` |
| **Violations converted** | **94** (numbered 1-94, no gaps) | **76** (numbered 1-76, no gaps) |
| Grave / not grave (as printed) | 37 / 57 | 28 / 48 |
| Violations with a manual-verification note | 13 | 10 |

The two documents are separate files and are indexed in separate scopes. Neither mentions the other.

## Format

One block per violation. Field names are Arabic with the English name in brackets. The values are the wording printed in
the table; nothing was reworded.

```
# المخالفة رقم 41 (Violation 41)
الرقم المرجعي للمخالفة (Violation reference): 41
وصف المخالفة (Description): ...
النطاق (Scope): جدول مخالفات تأجير السيارات الخاصة (غير عبر التطبيقات)
عنوان القسم (Section heading): ...                      (only where the table prints one)
تصنيف المخالفة (Classification): جسيمة | غير جسيمة
الإنذار (Warning): ينطبق | لا ينطبق
المهلة التصحيحية بعد الإنذار (Corrective period after the warning): ...
الغرامة المالية عند المخالفة الأولى — الحد الأدنى، ريال سعودي (Fine, first offence, minimum, SAR): ... by offender type
العقوبة غير المالية للمخالفة الأولى (Non-financial penalty, first offence): ...
التكرار 1 / تكرار 2 / تكرار 3 / التكرار 4 فصاعداً (Repetition 1-4+): الغرامة: ...؛ العقوبة: ...
شروط وملاحظات (Conditions and notes): manual-verification notes; "no article or section reference is printed"
الوثيقة المصدر (Source document): ... (unverified; not an official updated regulation)
الصفحة الأصلية في ملف PDF (Original PDF page): 8
```

- The "reference" is the table's own number (column م). The tables print **no article or section number** for any
  violation; the converted files say so in each block instead of inventing one.
- "Original PDF page" is the page index of the source PDF (1-based), read on the page image.
- A blank cell is written "خلية فارغة"; a dash printed in a cell is kept as "-".
- The header of each file (before the first violation) states what the file is and is never indexed.

## How it was done

1. Each PDF page was rendered to an image and read as an image. OCR cannot read these tables cell by cell, so OCR output
   was **not** the source of any value.
2. Cell texts that repeat on many rows (for example "مضاعفة الغرامة بمعامل 2،") were written once in a small generator
   and expanded to the printed wording; every row's own values (description, class, amounts, penalties, pages) were
   entered per row.
3. The generator refuses to write a file if violation numbers are not 1..N in order, or a page is outside the PDF.

## Validation against the original pages

| Check | Result |
|---|---|
| Violation numbers run 1..N with no gap; pages never go backwards; every original page holds at least one violation | pass for both files (test) |
| Description words found in the OCR text of the same page (an independent, imperfect reader) | mean 0.90 (apps), 0.89 (private) |
| Every amount of three or more digits looked up in the OCR text of its page | 15 of the amounts were not found by OCR (apps 3, private 12): violations apps 10, 12, 14 and private 10, 17, 18, 19, 20, 21, 22, 27, 39, 55, 71, 72. **All 15 were re-read on the page images and match.** |
| Page images compared again with the converted text, row by row | apps pages 2, 3, 4, 7, 8, 11; private pages 1, 2, 4, 5 (and private 6-17 as they were transcribed) |
| Not compared a second time | apps pages 1, 5, 6, 9, 10, 12 and private page 3: transcribed once from the image; covered only by the OCR cross-check above |

Errors found and fixed while validating (so you know the process did catch things):
- A text-encoding fault in my helper script had garbled the descriptions of 72 rows; they were repaired and the
  final files were scanned for the garbling pattern (0 hits).
- Seven private rows (75-81) had the apps wording "لا تنطبق" for the non-financial penalty; the private table prints
  "لا ينطبق". Fixed.
- The manual-verification note had been lost on 15 rows whose single first fine spans several columns; restored.

This is a careful transcription, not a certified one. **No row has been checked by a second person.**

## Entries that need a person to look (manual verification)

Marked in the files as "يلزم التحقق اليدوي (Requires manual verification)".

| Table | Violations | Why |
|---|---|---|
| Apps | 24, 58, 59, 60, 66, 70, 71, 72, 73 | A single first-offence fine (50 or 100) is printed in one cell, with the other size columns empty. I recorded it as "منشآت: 50/100"; which size categories it applies to needs checking. |
| Private | 75, 76, 77, 78, 79, 80, 81 | Same as above. |
| Apps | 75 | Added after the owner's manual visual review of the original PDF: the converted text lists four first-offence fines (micro 50, small 75, medium 150, large 400), but the PDF visibly shows only one fine amount (50) in the corresponding row. The amounts for the other establishment categories cannot be confirmed from the visible source. Nothing was changed or redistributed; the amounts stay as first transcribed. |
| Private | 55, 93 | The first-fine cell is merged across the size columns ("لا تنطبق الغرامة المالية من المرة الأولى" in 55, "لا تطبق ... في المرة الأولى" in 93) and "إلغاء الترخيص" appears under repetition 1 only. |
| Private | 57 | The repetition 4+ suspension reads "(31) شهر" (repetitions 2 and 3 read "(1)" and "(2)"). Copied as printed; it may be a misprint in the source. |
| Private | 53 | The description is printed "دم مراجعة مقدم الخدمة الهيئة ..." (the first letter looks cut off; probably "عدم") and "استدعاؤه". Copied as printed. |
| Private | 1, 14 | The description is printed "... دون الحصول ترخيص" without "على". Copied as printed (the same words in 2 and 15 carry "على"). |

Nothing was unreadable. Printed oddities are kept, not corrected (for example "(31) شهر", two spellings of the
first-fine sentence: "لا تطبق ... في المرة الأولى" and "لا تنطبق ... من المرة الأولى").

## Ingestion by Policy RAG (Task 2)

**Are the converted files included in Policy ingestion? Yes, through the ingestion script; not through the HTTP upload.**

- `scripts/ingest.py` recognises a converted file (first line `AJEER-CONVERTED: violation-table v1 | <slug>`), skips
  OCR and term extraction, and indexes it as `doc_type=violation_table` with its own citation label:
  ```bash
  python scripts/ingest.py --company-id REG-TGA-VIOL-PRIVATE --doc-type violation_table docs/converted/tga_violations_private_car.md
  python scripts/ingest.py --company-id REG-TGA-VIOL-APPS    --doc-type violation_table docs/converted/tga_violations_apps.md
  ```
  Run for real into a temporary index: 94 and 76 clauses. The scope names are examples; Member 4 decides how the
  gateway names the regulation scopes.
- `POST /policies` is unchanged: it always stores a company policy and extracts terms, which is wrong for a violation
  table. Regulation tables are loaded by the script, as the regulations already are.
- `tests/real_corpus.py` (the evaluation harness) still indexes the OCR text of the original violation PDFs, mixed in one
  scope `EVAL-TGA`. I did not change it, because the 57 existing evaluation rows and their thresholds depend on it.
  Switching the harness to the converted files is a decision for you (see below).

How it behaves:
- **One clause per violation**, containing the description, classification, fines and penalties, so a violation and its
  penalty are never split (largest block 1,682 characters).
- **Scope isolation.** Each table has its own scope and its own citation label ("TGA violations table (private car)" /
  "(apps)"). A search in one scope returns nothing from the other table (test).
- **Citations.** `<label> §<violation number> (p. <original PDF page>)`, for example
  `TGA violations table (private car) §33 (p. 6)`. The page comes from the "Original PDF page" line of the block, not
  from the converted file (which has no pages). Ten private and six apps violations were checked against the page
  images (test `SPOT_PAGES`).
- **Matching text.** BM25 and the embedding model match each block on a compact form (number, description,
  classification, first fine, non-financial penalty). With the full block, hybrid search was **worse** than BM25
  (first hit right 73/94 private and 50/76 apps), because every block shares the same field-name boilerplate and the
  embeddings could not tell them apart. The full block is still what is cited and quoted.
- **Answers.** The extractive answer quotes the violation's fields (description, class, fines, repetitions, notes)
  instead of a sentence fragment.

Retrieval measured on the converted files (BM25 only unless stated):

| Query set | Private (94) | Apps (76) |
|---|---|---|
| The violation's own description as the question: right violation first / in top 3 | 87 / 94 | 76 / 76 |
| Same, hybrid BM25 + multilingual-e5-base | 94 / 94 first | 76 / 76 first |
| 12 natural questions I wrote (8 private, 4 apps): first / top 3, BM25 | 10 / 12 and 12 / 12 | |
| Same, hybrid | 11 / 12 and 12 / 12 | |

The description-as-question set is the easy case (the question repeats the text); the 12 questions are a small sample,
not an evaluation set, and they are mine, not human-verified. One question about insurance conditions
("ما هي شروط التأمين الشامل على المركبة؟") now returns violation 56 (insurance coverage conditions) with confidence
0.66, so handover to staff is not guaranteed for questions that share words with a violation.

## Files changed (all inside `backend/policy/`)

New: `app/core/converted.py`, `docs/converted/*`, `tests/test_converted_violations.py` (20 tests).
Edited: `app/core/segment.py` (calls the converted parser first), `app/core/store.py` (`search_text`),
`app/core/rag.py` (extractive quote), `scripts/ingest.py`, `README.md`. Nothing in `contracts/`, the gateway, or other
members' folders. Ordinary documents are unaffected (test).

Tests: `MOCK=true pytest -q` in `backend/policy`: **147 passed** with Tesseract and the embedding model; **96 passed,
51 skipped** without Tesseract (the skips are the real-document tests that need OCR).

## Decisions for you

1. **Commit the converted files?** Decided: yes. Nouf (Member 4) approved committing them, although CLAUDE.md says
   never to commit data. The original PDFs, the ZIP and all indexes stay out of git (`data/` is git-ignored). The
   tests skip when `docs/converted/` is absent.
2. **Switch the real-document harness to the converted tables?** That would change what the 57 evaluation rows are
   measured against (the violation rows would then be answerable by the converted text). I left it untouched.
3. **Who checks the 23 flagged entries** and a second reading of the pages in the "not compared a second time" row.
4. **Scope names** for the two tables (examples above) are for Member 4 to confirm.

NQ01-NQ10 were not added or changed.
