# NEET Paper Maker — English Manual

This is the complete operating manual for `neet-paper-maker`. It is written for an
AI agent or a careful operator. The user does **not** need to type commands; the agent
runs everything and reports short summaries in the user's language.

The single biggest promise of this toolkit is:

> A question that has appeared in one generated paper never appears in another paper.

That promise is enforced by `scripts/` and SQLite, not by memory. The agent's job is
only to read PDFs accurately, tag questions correctly, and ask at the two stop points.

---

## 1. Shipped state of this copy

This copy is shipped **clean on purpose**:

- Source PDFs are kept in `qution paper/`.
- Scripts, references, fonts, and guides are kept.
- Generated data (`neet_data/questions.db`, `extracted/`, `images/`, `papers/`,
  `backups/`, `pdfs/`) has been cleared.

To start again, run `python scripts/setup_check.py`. It recreates the empty data
folder and database. Then load papers one year at a time as described below.

---

## 2. Golden rules — never break these

1. **Copy questions word for word** from the source PDF. Do not rephrase, shorten,
   solve, or "improve" a question. Fix only obvious line-break/header damage.
2. **Never guess an answer.** An answer is written only from the official key for the
   **same year and same set code**. Ambiguous key entries stay unanswered.
3. **One set per year.** All sets of a year contain the same questions in a different
   order. Never load a second set. `ingest.py` blocks it; `--allow-second-set` needs
   explicit user permission.
4. **Never edit `questions.db` by hand.** No custom SQL, no manual "used" updates.
   Always use the scripts; they validate, back up, and roll back.
5. **Never use a permissive flag without explicit permission:**
   `--yes`, `--force`, `--overwrite`, `--allow-*`, and `--finalize` all need a clear
   "yes" from the user after you explain the effect.
6. **Never choose questions yourself.** Only `make_paper.py` selects paper questions.
7. **If a script fails, report it plainly.** A wrong question in a student's paper is
   worse than a smaller paper.

---

## 3. Layout and commands

Run every command from the project root (the folder that contains `SKILL.md`):

```
python scripts/<script>.py ...
```

Use `python3` instead of `python` on Mac/Linux if needed. Most scripts accept
`--home <folder>`; the default data folder is `./neet_data` and can also be set with
the `NEET_HOME` environment variable. Two exceptions are important:

- Global flags must come **before** a subcommand:
  `python scripts/pdf_tools.py --home D:\data text FILE`, not `... text FILE --home ...`
  (`reset_used.py --yes` is accepted in both positions).
- `process_paper.py` and `retag_defaults.py` hardcode `<project>/neet_data`. Do **not**
  set `NEET_HOME` or pass `--home` when using them, or the crop files and the database
  will land in different places.

```
project-root/
  SKILL.md                    skill definition / behaviour contract
  MANUAL.md                   this manual
  AGENT_ONE_PROMPT.md         one-prompt guide for any agent
  GUIDE_HINDI.md              short Hindi user guide
  INITIAL_PROMPTS.md          starter prompts
  requirements.txt            reportlab, pymupdf
  qution paper/               source PDFs (name kept as shipped)
  references/
    chapters.json             exact official chapter names + groups
    question_json_format.md   JSON schema for batches and answer keys
    tagging_guide.md          chapter / topic / difficulty rules
    troubleshooting.md        common failures and fixes
  scripts/                    all commands
  assets/                     bundled fonts for PDF output
  neet_data/                  generated; starts empty in this shipped copy
    questions.db              question bank + used-question records
    pdfs/                     optional working copy of PDFs
    extracted/                text and JSON written while reading PDFs
    images/                   cropped diagrams
    papers/                   PREVIEW files + one folder per final paper
    backups/                  automatic DB backups
```

---

## 4. Setup

```bash
python scripts/setup_check.py
```

It checks Python (3.9+), `reportlab`, `pymupdf`, `Pillow` (needed only by
`process_paper.py` for stitching crops), bundled fonts, and `chapters.json`, then creates
`neet_data/` and the database. If a library is missing, run the exact `pip install ...`
line it prints (or `python -m pip install -r requirements.txt`), then run
`setup_check.py` again until it says "All good." Note that the script creates the
database even when it reports problems; rerun after fixing them.

---

## 5. Choose source PDFs

For each year you need:

- **One English question paper**, text-based if possible.
- **One answer key for the same set/code.**

Before reading anything:

```bash
python scripts/pdf_tools.py check "qution paper"
```

Verdicts:

| Verdict | Meaning | Action |
|---|---|---|
| `TEXT_OK` | Real selectable text | Best case. Read with `pdf_tools.py text` or `process_paper.py`. |
| `SCANNED` | Pages are pictures | Render pages with `pdf_tools.py render` and read visually, 3–4 pages at a time. Double-check numbers. |
| `GARBLED` | Broken font mapping | Do not trust text. Use page images or find another copy. |
| `MIXED` | Some text pages, some picture pages | Use text for text pages; render the rest. |
| `TEXT_BILINGUAL` | Good text but lots of Hindi | Store English questions only; prefer an English-only PDF. |
| `UNREADABLE` | Cannot open | Skip and tell the user. |

Useful inspection commands:

```bash
python scripts/pdf_tools.py text "qution paper/NEET_2019_English.pdf" --pages 1-5
python scripts/pdf_tools.py render "qution paper/NEET_2019_English.pdf" --pages 3-5 --dpi 110
```

Skip these in this project unless the user explicitly asks otherwise:

- `NEET_2020_English_Set_E3.pdf` — fully scanned; not used by the automatic pipeline.
- `NEET_2026_Notice_QuestionPapers.pdf` — notice, not a question paper.
- `NEET_2020_Advance_Answer_Key.pdf`, `NEET_2020_Final_Answer_Key.pdf` — keys only.
- Any Hindi-only or unreadable PDF.
- A second set of a year (including `NEET_2026_ReExamination_English.pdf`) unless the
  user explicitly permits `--allow-second-set`.

---

## 6. Phase 1 — load old papers into the bank

Load **one year at a time**. Quality matters more than speed.

### 6.1 Fast path: `process_paper.py`

For a clean, text-based English PDF with a key printed at the end:

```bash
python scripts/process_paper.py "NEET_2019_English.pdf"
```

or, only after the pilot is approved:

```bash
python scripts/process_paper.py --all
```

**Do not use `--all` while `NEET_2026_ReExamination_English.pdf` is present unless the
user explicitly permits that second set.** `--all` means "every recognised PDF minus the
skip list", not "only unprocessed years". Safer: pass explicit file names one by one.

What it does, in order:

1. Extracts the PDF text with `pdf_tools.py text`.
2. Splits Q1..Qn blocks and takes the subject from the printed Q header.
3. Tags each question with an exact chapter plus topic and difficulty.
4. Crops questions whose options/figures are missing from the text (see §7).
5. Reads the answer key printed at the end of the same PDF. Ambiguous key entries
   (two options printed for one number) are skipped, never guessed.
6. Writes subject-wise JSON batches, then runs `ingest.py` and `set_answers.py`.

It uses no `--yes`, `--force`, or `--overwrite`. Even with this path, do the spot-check
in §6.4 before approving the year.

### 6.2 High-accuracy manual path

Use this for scanned/garbled PDFs, separate keys, or when the automatic result looks
wrong.

1. Read `references/question_json_format.md` and `references/tagging_guide.md`.
2. Run `python scripts/stats.py topics --subject Physics` (and Chemistry/Biology) so
   you reuse existing topic names.
3. Write one JSON file per subject batch (about 45 questions max) into
   `neet_data/extracted/`, for example `2020_E3_physics.json`. All batches of one
   paper must share the same `paper` block.
4. Validate and save:

   ```bash
   python scripts/ingest.py neet_data/extracted/2020_E3_physics.json neet_data/extracted/2020_E3_chemistry.json
   ```

   `ingest.py` validates everything first. If it lists problems, **nothing was saved**;
   fix the JSON and run again. It reports counts per subject, missing question numbers,
   questions waiting for review, and questions that need an image. Add `--check-only`
   for a free validation pass that saves nothing.

5. Add the official key for the same code:

   ```bash
   python scripts/set_answers.py neet_data/extracted/2020_E3_answer_key.json
   ```

   JSON key format:

   ```json
   {
     "exam": "NEET",
     "year": 2020,
     "paper_code": "E3",
     "answers": { "1": 3, "2": 1, "3": 4 },
     "dropped": [57]
   }
   ```

   `dropped` is for questions NTA removed or gave bonus marks to; they are never used.
   CSV also works:

   ```bash
   python scripts/set_answers.py key.csv --year 2020 --paper-code E3
   ```

   Matching is exact on `exam + year + paper_code`. A paper with no printed code must use
   `""` in both the batch and the key; a key for another set silently matches nothing.
   Use `--overwrite` only for a verified correction and only with explicit permission.

### 6.3 Tagging rules that matter

- Use `references/chapters.json` names **exactly**. Case/punctuation are forgiven,
  spelling is not. If a genuinely new chapter is needed, copy `chapters.json` into
  `neet_data/chapters.json`, add it there, and re-run ingest.
- Chapter = the NCERT chapter that teaches the **deciding concept**, not the story.
- Topic = 1–4 lower-case words, reused exactly. `friction`, not
  `frictional force`, if `friction` already exists.
- `confidence: "low"` + a note whenever text or chapter is uncertain. Low-confidence
  questions are held back until approved.
- Assertion–Reason, statements, and matching questions keep their structure with `\n`.
- Superscripts/subscripts use `^{2}` / `_{2}`; use real Unicode symbols (α, Ω, ∆, μ).
- After bulk ingest you may run `python scripts/retag_defaults.py` to improve only
  questions that fell into default chapters (Biology: The Living World, Chemistry:
  Some Basic Concepts of Chemistry, Physics: Units and Measurements). It is hardcoded to
  `neet_data/` (no `--home`) and sets the topic literally to `rechecked`; review with
  `stats.py chapters` and fix anything odd with `edit_questions.py set`.

### 6.4 Spot-check and review (required)

Pick 5 random questions of the year and compare question, options, and answer with the
actual PDF page:

```bash
python scripts/edit_questions.py show <id> [<id> ...]
```

Report "x/5 matched". If any is wrong, re-read that whole subject batch and fix the
stored question with:

```bash
python scripts/edit_questions.py set <id> question="..." options="..."
```

Then check the review queue and approve only what you verified:

```bash
python scripts/edit_questions.py list --status needs_review
python scripts/edit_questions.py approve <ids>
python scripts/find_duplicates.py --maybe
python scripts/stats.py years
python scripts/stats.py chapters
```

`find_duplicates.py` is a **writer**, not just a report: it takes a backup and rewrites
`cluster_id` values (with `--maybe` it uses a looser threshold). Only run it if you accept
that change; skip it if unsure. Avoid `edit_questions.py approve --all-review` — approve
ids you actually checked. A surprising 0 or a huge chapter count usually means a tagging slip.

### 6.5 Stop point 1

After the pilot year, say exactly:

> Pilot theek hai? Baaki saal bhi daalu?

Wait for a yes. Only then load the remaining years, one by one, with a two-line summary
after each. Stop immediately if a year has missing question numbers or an ambiguous key.

---

## 7. Diagrammatic / figure questions (important)

### 7.1 Skill check result

The installed skills in this environment do **not** provide NEET diagram extraction:

- `media-use` is for HyperFrames video/audio/image assets, not PYQ figure crops.
- GSAP and HyperFrames skills are animation/video tools.
- No installed skill reads question-paper PDFs or crops exam diagrams.

Therefore this project uses its own proven crop pipeline, documented here. This is the
experience gained while building this toolkit.

### 7.2 Detection and storage

`process_paper.py` marks a question `bad` when the extracted text is missing its options
or figure. For such a question it:

- sets `needs_image: true` and `confidence: "low"`;
- stores placeholder options `["A", "B", "C", "D"]` (so the four-option validation passes);
- crops the **whole original question** from the PDF and stores it as
  `image_path = images/<EXAM>_<YEAR>_q<N>.png`;
- puts it in `neet_data/extracted/<STEM>_image_questions.json` and ingests it like any
  other batch;
- attaches the answer from the key if unambiguous.

A question with `needs_image: true` but no image file is automatically excluded from
papers. That is correct and safe.

### 7.3 How the crop is made

`crop_question()` in `scripts/process_paper.py`:

1. Finds the `Q<n>. MCQ` header with `page.search_for()`.
2. Finds the end at the next `Q<n+1>. MCQ` header, or at the `Answer Key` heading for
   the last question.
3. Clips the full page width from just above the header to just above the end.
4. If the question spans pages, stitches the page parts vertically into one image.
5. Renders at 2× zoom and saves `neet_data/images/<STEM>_q<n>.png`.

Manual crop when needed:

```bash
python scripts/pdf_tools.py crop "qution paper/NEET_2019_English.pdf" --page 12 --box 0.05 0.30 0.95 0.62 --out neet_data/images/NEET_2019_q23.png --dpi 200
```

`--box` is four **fractions** of the page: `x0 y0 x1 y1` (0 = left/top, 1 = right/bottom).
Crop wider if the figure or an option is cut off.

### 7.4 Verification

- If you can see the image, open it and confirm it shows the whole question, figure,
  and all four options `(A)`–`(D)`, and nothing from the next question.
- If you cannot see images (common for text-only agents), verify programmatically:
  render the same clip/page and check that the extracted text contains the `Q<n>`
  header and the `(A)`…`(D)` markers; re-crop with a wider box if not.
- In this project the crops were checked this way; 39 cropped questions were rendered
  in the final paper without placeholder options. Keep that standard.

Do **not** convert a diagram question into invented text. Do **not** fill missing
options from memory. If the crop cannot be verified, leave the question in
`needs_review` / without an image; it will stay out of papers.

### 7.5 Approval and rendering

```bash
python scripts/edit_questions.py list --status needs_review
python scripts/edit_questions.py show <id>
python scripts/edit_questions.py approve <ids>
```

`make_paper.py` only picks a question when it is `active`, has an official answer, and
its image file exists. `paper_pdf.py` then:

- prints the original crop as-is;
- suppresses the stored `A/B/C/D` placeholders (it prints
  "Question and options are shown in the original paper image below." instead);
- still prints the official answer in the answer key.

- Images are fitted into at most **9 cm × 6 cm**. A very tall full-question crop can
  become hard to read in the PDF. If that happens, re-crop a shorter region or store the
  question verbatim as text plus a crop of only the figure — never invent missing text.
- `stats.py overview` reports how many questions still need a diagram.

---

## 8. Phase 2 — make a paper

### 8.1 Collect the request

Ask only for what is missing: chapters, size, mode, difficulty, years, title.

| Need | Flag | Example |
|---|---|---|
| Chapter or group | `--chapter "<name>"` (repeat) / `--chapters "A;B"` | `--chapter "Work, Energy and Power"` |
| Size | `--count N` or `--per-chapter N` | `--count 180` |
| Mode | `--mode random\|important\|recent` | `--mode important` |
| Difficulty | `--difficulty any\|easy\|medium\|hard\|mixed` | `--difficulty mixed` |
| Years | `--years 2015-2024` | `--years 2021-2026` |
| Title | `--title "Test 3"` | `--title "Practice Paper 1"` |
| Disambiguation | `--subject Physics` | names like `Thermodynamics` exist in two subjects |

Chapter names containing commas are fine, but pass **one `--chapter` per chapter**.
Groups such as `Class 11 Physics`, `Mechanics`, `Optics`, `Organic Chemistry`, and
`Human Physiology` are in `references/chapters.json`. NEET marking is +4 / −1 by
default; keep it unless the user asks otherwise.

### 8.2 Preview — stop point 2

```bash
python scripts/make_paper.py --chapter "Class 11 Physics" --chapter "Class 12 Physics" --chapter "Class 11 Chemistry" --chapter "Class 12 Chemistry" --chapter "Class 11 Biology" --chapter "Class 12 Biology" --count 180 --mode random --difficulty mixed --years 2021-2026 --preview
```

Preview writes `neet_data/papers/PREVIEW_paper.pdf` and
`neet_data/papers/PREVIEW_answer_key.pdf`. **Nothing is marked as used.**

Show a short summary (per chapter counts, years used, preview paths), then say:

> Preview theek hai? Final karo?

Wait for "final karo". Do not finalize early.

To swap one question, repeat the same command with the printed `--seed N` and
`--exclude-ids <id>`. Only that question is replaced.

### 8.3 Finalize

After explicit approval:

```bash
python scripts/make_paper.py --finalize
```

This creates a dedicated folder:

```
neet_data/papers/Paper_NNN_<title-slug>_<YYYYMMDD>/
  Paper_NNN_<title-slug>_<YYYYMMDD>.pdf
  Paper_NNN_<title-slug>_<YYYYMMDD>_AnswerKey.pdf
  Paper_NNN_<title-slug>_<YYYYMMDD>.json
```

It records every chosen question as used in the same transaction. If PDF generation
fails, the database is rolled back and no question is marked used. `--finalize` itself
does **not** print the "Unused questions still left" table; run
`python scripts/stats.py chapters` (and `python scripts/stats.py alerts --min 10`) and
report it yourself. One-go mode (no `--preview`, no `--finalize`) is allowed only if the
user explicitly says "just make it, no preview"; only that mode prints the remaining table.

### 8.4 Not enough questions

`make_paper.py` stops with the available counts. Offer: fewer questions, more chapters,
wider years, or `--allow-short`. Never lower the bar yourself; never reuse a used
question; never add `--allow-similar` without explicit permission.

---

## 9. Phase 3 — look after the bank

| User says | Command |
|---|---|
| "How many questions / what is left?" | `python scripts/stats.py overview` and `python scripts/stats.py chapters` |
| "Which chapters are running out?" | `python scripts/stats.py alerts --min 15` |
| "Which papers were made?" | `python scripts/history.py papers` / `python scripts/history.py show N` |
| "Was this question used before?" | `python scripts/history.py where <id>` |
| "Take paper N back" | `python scripts/reset_used.py paper N` → confirm → add `--yes` |
| "Reset a chapter" | `python scripts/reset_used.py chapter "<name>"` → confirm → add `--yes` |
| "Fix a question" | `python scripts/edit_questions.py show <id>` then `set <id> chapter="..."` |
| "NTA dropped it" | `python scripts/edit_questions.py status dropped <id>` |
| "Restore a backup" | `python scripts/backup_db.py list`, then `restore <file> --yes` after confirmation |

A question already used in a paper cannot have text/answer edited without `--force`;
explain that the printed paper would stop matching the bank.

---

## 10. Troubleshooting quick reference

See `references/troubleshooting.md` for the full list. Most common:

- **Missing libraries** → run the `pip install` line from `setup_check.py`, or
  `python -m pip install -r requirements.txt` (includes `Pillow` for `process_paper.py`).
- **No database** → run from the project root, or pass `--home <folder>` **before** a
  subcommand. Do not use `--home`/`NEET_HOME` with `process_paper.py` or
  `retag_defaults.py`; they are hardcoded to `neet_data/`.
- **SCANNED/GARBLED** → render pages and read visually; mark doubtful text low confidence.
- **Crop cut off** → re-run `pdf_tools.py crop` with a wider `--box`; re-check.
- **Unknown chapter** → use the suggestion from `chapters.json`, or add it to
  `neet_data/chapters.json` if genuinely missing.
- **Already loaded from another set** → do not load the second set. Restore a backup
  only if the first load was wrong, and only with permission.
- **Conflict from `set_answers.py`** → check the key PDF; use `--overwrite` only with
  verified correction and explicit permission.
- **Not enough unused questions** → fewer questions / more chapters / wider years /
  `--allow-short` with permission.
- **Preview out of date** → make a new preview; something changed since the last one.
- **Preview PDF will not reopen on Windows** → close it in the viewer first.

---

## 11. Reporting style

- Run commands yourself. Never ask the user to open a terminal.
- Reply in the language the user writes in. For Hindi/Hinglish users, keep it short:
  what was done, what is next, and the two stop-point questions.
- Show small tables or 1–2 line summaries, never raw command output dumps.
- End a successful run with: paper path, answer-key path, per-chapter questions left,
  and one line on how to request the next paper.
- These papers are for the user's own study. Do not publish or sell scanned
  third-party material.
