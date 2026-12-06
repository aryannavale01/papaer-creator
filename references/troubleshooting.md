# Troubleshooting

## Setup

**`setup_check.py` says a library is missing** - run the `pip install ...` line it prints,
then run `setup_check.py` again. If `pip` is not found, try `python -m pip install ...`
(or `python3 -m pip ...`). On some Linux systems add `--break-system-packages`.

**`PIL` / `Pillow` missing during `process_paper.py`** - run
`python -m pip install -r requirements.txt`. `setup_check.py` now checks `Pillow` too.

**"No database found"** - run `setup_check.py` from the project folder. The data folder is
`./neet_data` unless `NEET_HOME` or `--home` says otherwise. Make sure every command is run
from the same project folder. `--home` is a global flag and must come **before** a
subcommand (`pdf_tools.py --home D:\data text FILE`). Do **not** use `NEET_HOME`/`--home`
with `process_paper.py` or `retag_defaults.py`; they are hardcoded to `neet_data/`.

## Reading PDFs

**`pdf_tools.py check` says SCANNED** - the pages are pictures. Render pages
(`pdf_tools.py render FILE --pages 1-4 --dpi 110`) and read them visually, 3-4 pages at a
time. Read numbers, units and signs twice. Mark anything doubtful `"confidence": "low"`.
A text version of the same paper (many coaching sites publish one) is always better.

**GARBLED** - the PDF has text but the font mapping is broken (squares, `(cid:12)`, random
symbols). Do not trust the text. Use the page images, or find another copy.

**Hindi and English together** - store only the English question. Ask for an English-only
PDF if the English text is hard to separate.

**Two columns / question numbers jumbled in the extracted text** - `pdf_tools.py text` sorts
text by position, but columns can still mix. If a question looks mixed up, render that page
and read it visually.

**A figure is cut off in the crop** - the crop box is in fractions of the page
(`--box x0 y0 x1 y1`, 0 = left/top, 1 = right/bottom). Crop again with a larger box and look
at the saved image before using it.

## Ingest

**"chapter ... is not in the ... chapter list"** - use the suggested name. If the chapter is
genuinely missing from the list, copy `references/chapters.json` to `neet_data/chapters.json`,
add the chapter there (and to a group if useful), then run again. The copy in `neet_data`
takes priority.

**"... is already loaded from paper code(s) ..."** - a different set of that year is
already in the bank. Do not load another set. If the earlier load was the wrong set or
had bad extraction, restore a backup from before it (`backup_db.py list`) and load again.

**Missing question numbers in the summary** - read those questions from the PDF and ingest a
small extra file with just them (same `paper` block).

**"question text starts with a number"** warning - remove the leading "12." from the text
(`edit_questions.py set <id> question="..."`).

## Answer keys

**Conflict** - the stored answer differs from the new file. Open the PDF key, decide which is
right, then either leave it or run again with `--overwrite`.

**Still without an answer** - these questions stay out of papers until an answer is set.
Common reasons: the key lists them as dropped (put them in `dropped`), or the key was read
incompletely.

## Making papers

**"Not enough unused questions"** - the message lists how many are available per chapter.
Options: fewer questions, more chapters, wider years, `--allow-short`. Never bypass.

**A chapter gives fewer questions than planned** - other chapters fill the gap (the table
shows planned vs chosen). Near-identical questions are never put in the same paper, and a
near-copy of an already used question counts as used.

**"'Thermodynamics' exists in more than one subject"** - write `Physics: Thermodynamics`.

**"The preview is out of date"** - something changed between preview and finalize (another
paper used some of the questions, or a question was edited). Make a new preview.

**`--finalize` did not print the remaining-question table** - that table is printed only in
one-go mode. Run `stats.py chapters` and `stats.py alerts --min 10` yourself.

**`find_duplicates.py` changed something** - it is a writer: it backs up and rewrites
`cluster_id` values. Use `--maybe` only when you accept that; never treat it as read-only.

**Subscripts or symbols look wrong in the PDF** - use `^{ }` / `_{ }` in the stored text and
real Unicode symbols. Fix with `edit_questions.py set <id> question="..."`.

**Preview file will not open** - close it in the PDF viewer before running the command
again (Windows locks open files).

## Mistakes and recovery

- Every change makes an automatic backup in `neet_data/backups/`.
- Wrong paper made: `reset_used.py paper N --yes` gives its questions back (the printed
  files stay on disk; delete them by hand if you do not want them).
- Bank damaged or wrong data loaded: `backup_db.py list`, pick the backup from just before,
  `backup_db.py restore <file> --yes`.
- Never copy `questions.db` while a script is running.
