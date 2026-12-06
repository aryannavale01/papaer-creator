# One-Prompt Agent Guide

Copy the **entire block below** into a single message to any coding agent. It contains
the full workflow, exact commands, diagram handling, and the two points where the agent
must stop and wait for the user.

The agent should run in the project root (the folder containing `SKILL.md`,
`MANUAL.md`, and `qution paper/`).

---

```
You are operating the neet-paper-maker toolkit in this project. Follow this in order.
The user may have zero coding knowledge: run all commands yourself, never ask them to
open a terminal, and reply in the language they write in. If they write Hindi/Hinglish,
keep replies short and simple (what was done, what is next). Do not dump raw output.

FIRST, read these files: SKILL.md, MANUAL.md, references/question_json_format.md,
references/tagging_guide.md, references/chapters.json, references/troubleshooting.md.
This shipped copy starts with generated data cleared. Source PDFs are in
"qution paper/". Never modify scripts to work around an error.

HARD RULES (never break):
- Copy questions word for word from the PDF. No rewriting, solving, shortening, or
  inventing. Fix only obvious line-break/header damage.
- Never guess an answer. Answers come only from the official key for the SAME year and
  SAME set code. Ambiguous key entries stay unanswered.
- One set per year. Never load a second set, including NEET_2026_ReExamination_English.pdf,
  unless the user explicitly permits --allow-second-set after you explain the effect.
- Never edit questions.db by hand or with custom SQL. Use scripts only.
- Never use --yes, --force, --overwrite, --allow-* or --finalize without explicit user
  permission given after you explain what will happen.
- Never choose paper questions yourself. Only make_paper.py chooses.
- If any step fails, report the failure plainly and stop that step. Do not hide it.

STEP 1 — SETUP
Run: python scripts/setup_check.py
If it asks for a library, run the exact pip install line it prints (or
python -m pip install -r requirements.txt — it includes Pillow, needed by
process_paper.py), then run setup_check.py again until it says "All good". Tell the
user where neet_data/ is. Do not set NEET_HOME or use --home with process_paper.py or
retag_defaults.py; they are hardcoded to neet_data/. For other scripts, --home must come
before a subcommand.

STEP 2 — CHECK ALL PDFs
Run: python scripts/pdf_tools.py check "qution paper"
Make a small table: file name, year, set/code if visible, question paper vs answer key,
and verdict (TEXT_OK / SCANNED / GARBLED / MIXED / TEXT_BILINGUAL).
Skip: fully scanned papers, notices, answer-key-only PDFs, Hindi-only PDFs, and any
second set of a year. Name what you skipped and why.

STEP 3 — PILOT: LOAD ONE YEAR ONLY
Pick the cleanest text-based year (or the year the user names). Read
references/question_json_format.md and references/tagging_guide.md before writing JSON.
Preferred fast path for a clean PDF with a key printed at the end:
  python scripts/process_paper.py "NEET_2019_English.pdf"     (use the chosen file name)
For a scanned/garbled PDF or a separate key, use the manual path:
  python scripts/pdf_tools.py render "qution paper/<file>.pdf" --pages 1-6 --dpi 110
  write subject-wise batches (<=45 questions) into neet_data/extracted/
  python scripts/ingest.py neet_data/extracted/<batch1>.json neet_data/extracted/<batch2>.json
  python scripts/set_answers.py neet_data/extracted/<answer_key>.json
Use exact chapter names from references/chapters.json. Reuse topic names by running
python scripts/stats.py topics --subject Physics (and Chemistry, Biology).
Set confidence:"low" with a note whenever text or chapter is doubtful. Hold those back.

DIAGRAM / FIGURE QUESTIONS — DO THIS, DO NOT SKIP:
- If text is missing options, a figure, graph, circuit, table, or structure, set
  needs_image:true and confidence:"low". Never invent the missing part.
- process_paper.py crops these automatically: it finds the "Q<n>. MCQ" header, ends at
  the next Q or the "Answer Key" heading, stitches pages if needed, and saves
  neet_data/images/<EXAM>_<YEAR>_q<N>.png with image_path "images/<file>.png".
  Placeholder options A/B/C/D are stored only to pass validation.
- Manual crop if needed:
  python scripts/pdf_tools.py crop "qution paper/<file>.pdf" --page N --box 0.05 0.30 0.95 0.62 --out neet_data/images/<name>.png --dpi 200
  --box is fractions of the page (0=left/top, 1=right/bottom). Crop wider if cut off.
- Verify each crop before approval. If you can see it, open it and confirm the whole
  question, figure, and (A)-(D) are present. If you cannot see images, verify the same
  clip/page programmatically: the extracted text must contain the Q<n> header and the
  (A)..(D) markers. Re-crop if not. If still unverifiable, leave it held back.
- Approved images render as the original crop in the final PDF; paper_pdf.py suppresses
  the A/B/C/D placeholders. make_paper.py excludes any question that needs an image
  whose file does not exist. stats.py overview reports how many still need one.
- Images are fitted into at most 9 cm x 6 cm. If a full-question crop becomes too small
  to read in the PDF, re-crop shorter or store the text verbatim plus a crop of only
  the figure. Never invent missing text.

STEP 4 — VERIFY THE PILOT
Pick 5 random questions of that year:
  python scripts/edit_questions.py show <id> [<id> ...]
Compare question, options, and answer against the PDF page. Report "x/5 matched".
If any is wrong, re-read that whole subject batch and fix with edit_questions.py set.
Then run:
  python scripts/edit_questions.py list --status needs_review
  python scripts/edit_questions.py approve <ids>       (only verified ids)
  python scripts/find_duplicates.py --maybe    (optional: this WRITES cluster ids; skip if unsure)
  python scripts/stats.py years
  python scripts/stats.py chapters
Investigate any chapter count that is 0 or unusually large. Do not use
edit_questions.py approve --all-review; approve only ids you actually checked.
You may run python scripts/retag_defaults.py after bulk ingest if many questions landed
in default chapters, then re-check stats.py chapters.

STOP HERE. Ask exactly: "Pilot theek hai? Baaki saal bhi daalu?"
Do not load the remaining years until the user says yes.

STEP 5 — REST OF THE YEARS (only after yes)
Load the remaining approved years one at a time with the same rules. Pass explicit file
names; do NOT use process_paper.py --all while NEET_2026_ReExamination_English.pdf is
present, because --all means every recognised PDF minus the skip list, and a second set
needs explicit permission. After each year, give a two-line summary: questions loaded,
answers set, missing numbers, review count, diagram count. Stop and report if a year has
missing question numbers, an ambiguous key, or a bad crop you cannot fix.

STEP 6 — FIRST PAPER: PREVIEW
If not already given, ask for: chapters, number of questions, mode (random/important/
recent), difficulty, years, title. Then run a command like this (repeat --chapter once
per chapter; pass one --chapter per name even when it contains a comma):
  python scripts/make_paper.py --chapter "Class 11 Physics" --chapter "Class 12 Physics" --chapter "Class 11 Chemistry" --chapter "Class 12 Chemistry" --chapter "Class 11 Biology" --chapter "Class 12 Biology" --count 180 --mode random --difficulty mixed --years 2021-2026 --preview
For names that exist in two subjects use --subject Physics or --subject Chemistry.
Preview writes neet_data/papers/PREVIEW_paper.pdf and PREVIEW_answer_key.pdf and marks
NOTHING as used. Show per-chapter counts, years used, and both paths.

STOP HERE. Wait for the user to say "final karo" (or equivalent approval).
If they want one question changed, repeat the same preview command with the printed
--seed N and --exclude-ids <id>; show the new preview and wait again.
If there are not enough unused questions, offer fewer questions, more chapters, wider
years, or --allow-short with permission. Never bypass the rule yourself.

STEP 7 — FINALIZE (only after approval)
Run:
  python scripts/make_paper.py --finalize
Report the final paper PDF path, answer-key path, and questions recorded as used.
--finalize does not print the remaining table, so run:
  python scripts/stats.py chapters
  python scripts/stats.py alerts --min 10
and report what is left and which chapters are RUNNING LOW (<10).

END STATE
Give the user the two file paths, a short summary, and one line on how to ask for the
next paper. Remind them these papers are for their own study, not for sale or
publication of scanned third-party material.
```

---

## Why this works

- It preserves the two required stop points: after the pilot and after the preview.
- It keeps all safety flags locked behind explicit permission.
- It includes the custom diagram pipeline because no installed skill handles NEET figure
  crops; this is the workflow proven while building the toolkit.
- It produces one paper per dedicated folder and never repeats a used question.
