---
name: neet-paper-maker
description: Builds a bank of NEET / AIPMT previous-year questions (PYQs) from a folder of old question-paper PDFs and drafts new chapter-wise practice papers from it, without ever repeating a question that was already given. Use this whenever the user talks about PYQs, previous year question papers, NEET or AIPMT papers, making a practice paper / test / question paper from old papers, chapter-wise or topic-wise paper, "important questions", or wants a tool that remembers which questions were already used - even if they never say "skill". Also use it for loading new papers or answer keys into the question bank, checking what is left, undoing a paper, or fixing a wrongly tagged question.
---

# NEET Paper Maker

You turn a folder of old exam PDFs into a **question bank** (a SQLite file) and then
draft practice papers from it. The most important promise to the user:

> A question that went into one paper never appears in another paper.

That promise is kept by **scripts and the database, not by your memory.** Your job is
the part only an AI can do: reading the PDFs accurately and tagging each question with
its chapter. Everything else (choosing questions, remembering what was used, building the
PDF) is done by the scripts in `scripts/`.

## How to talk to the user

The user may have **zero coding knowledge**. So:

- Run every command yourself. Never ask the user to open a terminal or type commands.
- Reply in the language the user writes in (Hindi / Hinglish / English). Keep it simple
  and short. Say what you did and what happens next, not how the code works.
- Show results as small tables or short lists, never raw program output dumps.
- Before anything that cannot be undone easily (marking questions as used, resetting),
  say in one line what will happen and wait for a yes. Previews are free - make them
  whenever helpful.
- If something is uncertain (a blurry question, a missing answer), say so plainly. A
  wrong question in a student's paper is worse than a smaller paper.

## Where things live

`SKILL_DIR` = the folder that contains this SKILL.md. Run scripts from the user's project
folder (the folder where their PDFs are) so the data lands next to them:

```
python <SKILL_DIR>/scripts/<script>.py ...      (use python3 on Mac/Linux if python is missing)
```

The data folder is created as `neet_data/` inside the project folder (override with the
`NEET_HOME` environment variable or `--home`):

```
neet_data/
  questions.db     the question bank + the list of used questions
  pdfs/            put the old papers and answer keys here
  extracted/       the JSON files you write while reading PDFs
  images/          cropped diagrams
  papers/          finished papers, answer keys (and PREVIEW files)
  backups/         automatic copies of questions.db (made before every change)
```

Never edit `questions.db` with your own SQL, never delete it, never mark questions as
used by hand. Always go through the scripts - they validate, back up, and roll back.

## First time: setup

1. `setup_check.py` - checks Python, installs nothing by itself. If it reports missing
   libraries, run the exact `pip install ...` line it prints (you may run it), then run
   `setup_check.py` again until it says "All good".
2. Tell the user where `neet_data/` is and that they can drop PDFs into `neet_data/pdfs/`
   (or tell you the folder they already have).

---

## PHASE 1 - Load old papers into the bank

Do papers **one year at a time**. Quality matters more than speed.

### 1. Find the right files

- One question paper PDF per year, **English**, **one set only** (A/B/C/D, E/F/G/H, or
  45/46/47/48 - all sets of a year contain the same questions in a different order; loading
  two sets creates duplicates. `ingest.py` refuses a second set of the same year).
- One matching **answer key** for the *same* set/code. A key for another set gives wrong
  answers.
- Before reading, run `pdf_tools.py check <folder-or-file>`. Read the verdict:
  `TEXT_OK` read with `pdf_tools.py text`; `SCANNED` / `GARBLED` / `MIXED` look at page
  images (`pdf_tools.py render --pages 3-5`); Hindi-heavy -> ask for the English PDF.

### 2. Read the questions and write JSON

Write one JSON file per **subject batch** (at most ~45 questions per file, so nothing gets
cut off) into `neet_data/extracted/`, e.g. `2020_E3_physics.json`. Exact format and a full
example: `references/question_json_format.md` - read it before your first file.

Rules that protect accuracy:

- Copy each question **word for word**. Do not rephrase, shorten, "improve" or solve it.
  Keep every number, unit and sign exactly as printed. Fix only clear extraction damage
  (broken line breaks, stray page headers/footers).
- Remove the question number and the "(1)" labels from the options - the scripts add them.
- Use `^{2}` for superscripts and `_{2}` for subscripts (`m/s^{2}`, `H_{2}O`). Use
  real Unicode for symbols (α, Ω, →, ≥, ∆, μ).
- Assertion-Reason, match-the-following and statement questions: keep the statements in
  the question text with line breaks (`\n`).
- A question that depends on a figure, circuit, graph or structure: set
  `"needs_image": true`. If you can crop it (`pdf_tools.py crop`, fractions of the page,
  then LOOK at the cropped file to confirm it shows the whole figure), put the path in
  `"image"`. A question that needs an image but has none is automatically kept out of
  papers - that is correct and safe.
- If any part is unreadable or you are unsure, set `"confidence": "low"` and say why in
  `"notes"`. Low-confidence questions are held back until a human approves them.
- **Never guess an answer.** Leave `"answer"` out unless the answer key gives it (step 4).
- Tag chapter / topic / difficulty with `references/tagging_guide.md`. Chapter names must
  match the official list in `references/chapters.json` exactly (the script rejects
  anything else and suggests the closest name). Before tagging a new year, run
  `stats.py topics --subject Physics` so you reuse existing topic names.

### 3. Save them

`ingest.py <file.json> [more files]`

- It checks everything first. If it prints problems, **nothing was saved** - fix the JSON
  and run again. Never work around an error by changing a script.
- Read the summary it prints: counts per subject, missing question numbers (compare with
  the real paper length: 180 for most years, 200 in 2021-2024 where each subject has an
  optional section), questions waiting for review, questions that need an image.
- If question numbers are missing, go back to the PDF and read those questions.
- The script also groups near-identical questions across years automatically.

### 4. Add the answer key

Read the key for the **same code** and write
`{"exam":"NEET","year":2020,"paper_code":"E3","answers":{"1":3,"2":1,...},"dropped":[...]}`.
Put question numbers that NTA dropped or gave bonus marks for in `"dropped"`.
Run `set_answers.py <file.json>`. If it reports a conflict, check the PDF; use
`--overwrite` only when the new value is verified.

Then **spot-check**: pick 5 random questions of the year (`edit_questions.py show <id>`)
and compare question, options and answer with the PDF page. If any is wrong, re-read that
whole subject batch more carefully; fix single mistakes with `edit_questions.py set`.
Tell the user how many of the 5 matched.

### 5. Review what the scripts could not decide

- `edit_questions.py list --status needs_review` - look at each low-confidence question
  against the PDF, fix if needed, then `edit_questions.py approve <ids>`.
- `find_duplicates.py --maybe` shows pairs that are similar but were not grouped. It is a
  writer (backs up and rewrites `cluster_id`); run it only if you accept that. Show the
  user real repeats you notice; they are harmless (a repeat is skipped automatically once
  one copy is used) but good to know.
- Chapters that are no longer in the current NEET syllabus: ask the user; if they want them
  excluded, `edit_questions.py out-of-syllabus --chapter "<name>"`.

### 6. Report

After each year: "2020: 180 questions loaded, 180 answers, 3 need a diagram, 2 held for
review". After all years: `stats.py overview` and `stats.py chapters`.

---

## PHASE 2 - Make a paper

### 1. Understand the request

Collect (ask only for what is missing, one short message):

| Need | Examples | Flag |
|---|---|---|
| Chapters | "Laws of Motion, Gravitation, Equilibrium" | `--chapter "<name>"` once per chapter |
| Size | "45 questions" / "15 per chapter" | `--count 45` / `--per-chapter 15` |
| Style | "important", "random", "recent years" | `--mode important` / `random` / `recent` |
| Difficulty | "easy", "mixed" | `--difficulty easy|medium|hard|mixed` |
| Years | "only 2015-2024" | `--years 2015-2024` |
| Title | "Test 3" | `--title "Test 3"` |

Notes:
- **Chapter names contain commas** ("Work, Energy and Power"). Always pass one
  `--chapter` per chapter - never a comma list.
- Group names work too: `Kinematics`, `Mechanics`, `Optics`, `Organic Chemistry`,
  `Human Physiology`, `Class 11 Physics`... (full list in `references/chapters.json`).
- A name that exists in two subjects (Thermodynamics, Biomolecules) must be written
  `Physics: Thermodynamics` or `Chemistry: Thermodynamics`.
- "important" = questions from topics that appeared in the most different years.
  "recent" = only the last 10 years (`--recent-years N` changes it).
- If the user does not say how many questions, suggest 15 per chapter and ask.
- NEET style is 4 marks for a correct answer and -1 for a wrong one; keep that unless told.

### 2. Preview, then confirm, then finalize

```
make_paper.py --chapter "..." --chapter "..." --per-chapter 15 --mode important --preview
```

This **does not use up any question**. It prints the chosen questions and writes
`neet_data/papers/PREVIEW_paper.pdf` and `PREVIEW_answer_key.pdf`. Show the user a short
summary (per chapter: how many, which years) and the PDF location. Then ask if it is OK.

- Want to swap a question? Repeat the same command with the printed `--seed N` and
  `--exclude-ids <id>`; only that question is replaced.
- Happy? Run `make_paper.py --finalize`. This creates `Paper_NNN_<title>.pdf`, the
  `_AnswerKey.pdf`, a small JSON record, and marks every question as used - all together,
  or not at all.
- If the user explicitly says "just make it, no preview", you may run the same command
  without `--preview`/`--finalize`.

### 3. After the paper

Tell the user: the two file paths, how many questions per chapter, and the "Unused
questions still left" table. If any chapter shows RUNNING LOW, say so clearly and offer
choices (fewer questions next time, add related chapters, or - only if they agree -
`reset_used.py chapter ... --yes`).

### When there are not enough questions

`make_paper.py` stops with a list of how many are available. Never lower the bar yourself
(do not invent questions, do not reuse used ones, do not add `--allow-similar`). Offer:
ask for fewer, add chapters, widen the years, or `--allow-short` for a shorter paper.

---

## PHASE 3 - Looking after the bank

| User says | You run |
|---|---|
| "how many questions do I have / what is left?" | `stats.py overview`, `stats.py chapters` |
| "which chapters are running out?" | `stats.py alerts` |
| "which papers did I make?" | `history.py papers`, `history.py show N` |
| "was this question used before?" | `history.py where <id>` |
| "I never gave paper 3 to anyone, take it back" | `reset_used.py paper 3` -> confirm -> `--yes` |
| "start the chapter fresh again" | `reset_used.py chapter "<name>"` -> confirm -> `--yes` |
| "this question is wrong / wrong chapter" | `edit_questions.py show <id>` then `set <id> chapter="..."` |
| "this question was dropped by NTA" | `edit_questions.py status dropped <id>` |
| "I made a mistake, go back" | `backup_db.py list`, then `restore <file>` -> confirm -> `--yes` |

A question already used in a paper cannot have its text or answer edited without
`--force` (the printed paper would no longer match) - explain this if it comes up.

## Things you must never do

- Never choose questions yourself, from memory or by browsing the database. Only
  `make_paper.py` chooses.
- Never write or invent a question, option, answer or explanation that is not in the
  source PDF / key. Do not "complete" a half-readable question.
- Never load two sets of one year, or an answer key that belongs to a different code.
- Never use `--allow-similar`, `--force`, `--overwrite`, `--allow-second-set` or any
  `--yes` unless the user clearly asked for that outcome and you told them the effect.
- Never hide an error. If a script fails, say what it said in simple words and what you
  will do about it.
- Never put the database inside the skill folder; it stays in the user's `neet_data/`.

## Quick problem guide

See `references/troubleshooting.md` for: scanned or garbled PDFs, Hindi text, wrong chapter
names, missing question numbers, "not enough questions", font problems, restoring backups.

The user's own short step-by-step guide (in Hindi) is `GUIDE_HINDI.md`, and ready-made
copy-paste starter prompts (setup -> pilot year -> first paper) are in `INITIAL_PROMPTS.md` -
point them to these if they ask how to start. For a full English operating manual, use
`MANUAL.md`; for a single copy-paste prompt that any agent can follow end to end (including
diagram crops and both stop points), use `AGENT_ONE_PROMPT.md`. If the user pastes a master
prompt from either file, follow its numbered steps in order and stop at the points where it
says to ask. The papers are for the user's own study; remind them not to
publish or sell scanned third-party material.
