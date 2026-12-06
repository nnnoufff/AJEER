# Real documents: inventory, ingestion validation and retrieval results

Member 2 (Policy). Scope: the nine PDFs of `Saudi_Documents.zip`. The PDFs and the ZIP are **not** in git (`data/` is ignored);
this file holds non-sensitive metadata and measured results only. Nothing here is an official reading of a regulation.

How to reproduce (from `backend/policy`, Tesseract `ara+eng` installed, raw files under `data/raw/policy`):

```bash
MOCK=true python scripts/validate_real.py --index   # per-document report + retrieval/isolation check
MOCK=true python scripts/eval_real.py --show-misses # Recall@k, MRR, citation correctness, handover (hybrid)
MOCK=true python scripts/eval_real.py --bm25-only   # ablation without embeddings
MOCK=true pytest -m real tests/test_real_documents.py
```

`POLICY_RAW_DIR` overrides the folder; files are found by SHA-256, so renaming a PDF is harmless. OCR of the scans takes
minutes the first time; pages are cached in `data/processed/policy/pages` (delete it after changing the OCR code).

## 1. Inventory

No source URL is listed: none could be verified from the files themselves. "Date" is only what is printed in the
document; PDF metadata dates are the date of the file being exported or scanned, not a publication date, and are not used.
"Current" is **not** assumed for any file.

| key | document (as titled) | issuer | category | lang | pages | date / version printed in the document | text layer / OCR | confidence in category |
|---|---|---|---|---|---|---|---|---|
| theeb_tc | Terms and conditions, Theeb | Theeb (named in text); a compilation made in Canva, not the company's own file | Rental company terms | ar | 4 | none | image pages, OCR | high |
| hertz_tc | Terms and conditions, Hertz | Hertz Saudi Arabia (named in text); Canva compilation | Rental company terms | ar | 6 | none | image pages, OCR | high |
| logisti_contract | Car lease contract (Logisti) | Logisti (form on the Tajeer platform); Canva compilation | Rental contract | ar+en | 3 | none | image pages, OCR | high |
| tga_reg_apps | Executive regulation for private-car rental and brokerage through electronic applications | Transport General Authority | Official regulation | ar | 23 | cover not legible; no date found in the text | scan (copier PDF), OCR | high |
| tga_reg_private | Executive regulation for private-car rental and brokerage activities | Transport General Authority | Official regulation | ar | 25 | board decision of 1447/03/01 H (24 Aug 2025), **amended by a later decision (1448 H / 2026 as OCR reads it; number and day are not legible)**; refers to Royal Decree M/188 of 1446/08/24 H | OCR on 24 pages; text layer on the last page | high |
| sama_compulsory | Unified compulsory motor insurance policy | Saudi Central Bank (SAMA) | Insurance policies and rules | ar+en | 27 | Governor decision no. (.../S/444) of 23/06/1444 H (number garbled in the Arabic text) | text layer garbled (swapped Arabic ligatures), OCR on all pages | high |
| sama_comprehensive | Comprehensive motor insurance rules | Saudi Central Bank (SAMA) | Insurance policies and rules | ar+en | 20 | decision of 21/04/1445 H (as read) | text layer garbled, OCR on all pages | high |
| viol_apps | Violation classification and penalties table for the apps regulation | not stated in the file | Violation and penalty tables | ar | 12 | none | image pages, OCR (table cells unreadable) | high |
| viol_private | Violation classification and penalties table for the private-car regulation | not stated in the file | Violation and penalty tables | ar | 17 | none | image pages, OCR (table cells unreadable) | high |

No file fell into "Unknown"; `data/raw/policy/unknown/` is empty. Page counts equal the pages read.

### The two regulations and the two violation tables

* They are **two different regulations by scope**, not an old and a new edition of one text: the *apps* regulation covers private-car
  rental and brokerage through electronic applications (7 parts: general provisions, licensing, the car, the contract, responsibilities,
  violations and grievances, final); the *private* regulation covers the rental and brokerage activities in general (8 parts: it adds
  performance-measurement points). Both are kept; neither is replaced.
* Only the private regulation prints a date (24 Aug 2025 board decision, amended later). The apps regulation prints none, so
  which one is newer **cannot be established from the files**; ask the TGA source or Member 4 before choosing a default.
* Each violation table belongs to one regulation (by its title). Their cell values (SAR amounts by firm size, days of
  vehicle impoundment) are in a grid that OCR does not read reliably, so fines are not extracted and are never quoted as verified
  (see CLAUDE.md: the figures come from a news report of the amendment, not the official text).

## 2. Organisation

Copies, not moves, in `data/raw/policy/` (git-ignored): `regulations/tga`, `insurance/sama`, `rental_contracts/{theeb,hertz,logisti}`,
`violation_tables/tga`, `unknown/` (empty), plus `MANIFEST.json` (original filename, SHA-256, size). The ZIP stays in
`data/incoming_documents/`. Folders are by issuer so one company's documents never mix with another's.
**No company id was invented.** The harness uses `EVAL-THEEB`, `EVAL-HERTZ`, `EVAL-LOGISTI`, `EVAL-TGA`, `EVAL-SAMA` and `EVAL-ALL`;
these are evaluation placeholders, not `company_id`s (see section 6).

## 3. Ingestion validation (`scripts/validate_real.py`)

All nine documents were read in full: pages read equal pages in the file; no page was skipped silently, and unreadable
pages are listed with their character count.

| document | pages | method | clauses (numbered) | pages without a clause | thin pages (<100 chars) | article numbers missing |
|---|---|---|---|---|---|---|
| theeb_tc | 4/4 | OCR 4 | 24 (12) | none | none | n/a |
| hertz_tc | 6/6 | OCR 6 | 52 (43) | none | none | n/a |
| logisti_contract | 3/3 | OCR 3 | 17 (16) | none | none | n/a |
| tga_reg_apps | 23/23 | OCR 23 | 85 (69) | none | 1 (cover), 23 (end) | 31 |
| tga_reg_private | 25/25 | OCR 24, text 1 | 108 (83) | 2 (contents), 5 (nearly empty) | 5, 25 | 53 |
| sama_compulsory | 27/27 | OCR 27 | 62 (44) | none | none | n/a |
| sama_comprehensive | 20/20 | OCR 20 | 47 (37) | none | none | n/a |
| viol_apps | 12/12 | OCR 12 | 69 (3) | none | none | n/a |
| viol_private | 17/17 | OCR 17 | 24 (21) | none | none | n/a |

What this exercises: text-layer detection (the SAMA files carry a text layer that looks fine but has swapped ligatures, "ام ل" for
"ال"; the pipeline now detects it and OCRs every page), Tesseract `ara+eng` at 200 dpi, Arabic compound ordinals ("الخامسة والعشرون" =
25), part headings kept as context, section-scoped numbering (`§5.4`), page numbers in every citation (`Label §26 (p. 13)`), persistent Chroma
indexing, BM25 + multilingual-e5-base hybrid search, and company isolation.

Isolation: a Hertz-only fact is not returned from the Theeb scope and the reverse; an unknown scope raises `PolicyNotFound` (HTTP 404);
in the combined scope every document keeps its own citation label.

Term extraction on the real documents (`insurance_type` is **never** assumed): none of the five company/insurance documents states one
unambiguously, so the upload endpoint would answer 422 `insurance_type_not_found` for each (Theeb, Hertz, Logisti: 0-1 mentions;
SAMA compulsory: 1; SAMA comprehensive: 14 mentions inside rules about both types). That is correct behaviour for these files and a contract
question (section 6).

## 4. Evaluation (`tests/eval_real.jsonl`, `scripts/eval_real.py`)

57 questions: 50 answerable, 7 unanswerable. Every answerable row carries a fragment copied from the document (`evidence`), its page and its
clause; a retrieved clause counts as the supporting clause when it comes from the expected document and contains at least 80 % of the
evidence tokens. 17 rows were also read on the page image (`checked: text+image`); **none is `human_verified`**: a person must confirm
each row against the PDF before the numbers are quoted outside the team. Coverage: rental requirements 21, deductibles 5, exclusions 6,
insurance coverage 4, driver eligibility 4, accidents and reporting 4, violations and penalties 6, plus the unanswerable set (terms that
occur in none of the nine documents; a test checks that).

Results (no LLM configured: answers are the verbatim cited clause; **a live LLM run was NOT RUN**):

| measure | per-issuer scope, hybrid | per-issuer, BM25 only | combined scope, hybrid | combined, BM25 only |
|---|---|---|---|---|
| Recall@1 | 27/50 (54 %) | 30/50 (60 %) | 27/50 (54 %) | 28/50 (56 %) |
| Recall@3 | 44/50 (88 %) | 43/50 (86 %) | 40/50 (80 %) | 39/50 (78 %) |
| **Recall@5** | **45/50 (90 %)** | 45/50 (90 %) | **42/50 (84 %)** | 41/50 (82 %) |
| MRR@10 | 0.707 | 0.737 | 0.667 | 0.683 |
| answered (confidence >= 0.5) | 41/50 | 42/50 | 45/50 | 46/50 |
| citation: first cited clause is the supporting clause on the right page | 29/50 (58 %) | 28/50 (56 %) | 29/50 (58 %) | 28/50 (56 %) |
| citation: any of the cited clauses is | 42/50 (84 %) | 37/50 (74 %) | 40/50 (80 %) | 38/50 (76 %) |
| answer holds the expected numbers (15 rows where numbers are checkable) | 7/15 | 5/15 | 8/15 | 5/15 |
| handover on unanswerable questions | 33/35 (94 %) | 33/35 (94 %) | 5/7 (71 %) | 5/7 (71 %) |

Semantic search adds little over BM25 here: the gain shows in "any cited clause is correct" (84 % against 74 %), not in Recall@1.
"Answer correctness" is a proxy (the extractive answer is the clause text, so it is correct when the clause carries the expected numbers or the
evidence), not a semantic judgement; it is weak (40 % holds the evidence) mainly because clauses are long and the extractive quote is
cut. No overall accuracy score is given because one cannot be computed reliably without an LLM judge and human-checked answers.

By source type (hybrid, per-issuer, Recall@5 / first citation correct): company terms 18/19 and 13/19; comprehensive insurance 9/11 and 5/11;
compulsory insurance 1/2 and 0/2; regulation 10/11 and 6/11; rental contract 4/4 and 4/4; violation table 3/3 and 1/3.

## 5. Known limitations

* **First-citation precision is 58 %.** Retrieval finds the clause in the top 5 in 90 % of cases, but the best-ranked clause is often a
  neighbouring one. The answer cites up to three clauses, so a reviewer can check the neighbours; the first one is not always the best.
* **Bilingual two-column insurance PDFs** (SAMA): OCR reads the Arabic column then the English column of the same page, so an Arabic clause can
  carry the number of the English subsection next to it (`§5.4` p. 9-10). Page numbers are right; subsection numbers may be off by one on those files.
* **OCR drops the leading digit of some numbered items** (Hertz section 2 appears as `§2.0` / `§2.3`). Citations to those clauses show the page, which is correct.
* **Two article numbers are missing from the regulations** (apps §31, private §53): the heading line was lost by OCR; the text is indexed under
  the previous article, so the content is found, the number is wrong.
* **Violation tables are unreadable as tables.** Only the violation descriptions are searched; amounts and impoundment days are not extracted.
  Any fine shown to a user must say it is unverified.
* **Unanswerable questions that share generic words with a document** (UN01 Hertz, UN03 SAMA) still return a clause with confidence 0.64-0.74
  on the extractive path. An LLM validation step would reject them; it was not run. In the combined scope 2 of 7 are not handed over.
* **Dialect paraphrase** (RQ06) is not found by either index.
* **Hybrid indexing is slow on CPU**: 488 clauses took about 205 s on the test machine (one-time per upload; the index is persistent).
* **Windows only:** probing Tesseract (PIL) before torch is loaded crashes Chroma's native upsert with an access violation. `tests/conftest.py`
  and `scripts/validate_real.py` import torch first; the service has not been tried with this order in one process, and the Docker image (Linux) was not run.
* Not run: Docker, a live LLM, the gateway.

## 6. Decisions needed

* **All four members: `PolicyTerms.insurance_type` is required** in `contracts/ajeer_contracts/policy.py`. Theeb, Hertz and Logisti never state it, and
  the SAMA rules cover both types, so real uploads of these documents return 422. Options: make it optional (`None` = not stated), or add an
  `unknown` value. I did not touch `contracts/`. The service does not guess it.
* **Member 4:** real company ids for Theeb, Hertz and Logisti (the harness placeholders are not ids); where the TGA regulations and SAMA rules live
  (one shared scope per company, or a platform-level scope); the compose variable `LLM_MODEL`; what the gateway shows on 404, 503 and confidence < 0.5.
* **Member 3:** how the decision service handles terms that are `null` (not stated), multiple deductibles in one policy, and the exclusion vocabulary of these insurers.
* **Which TGA regulation is current** (section 1): only the private-car one is dated.
