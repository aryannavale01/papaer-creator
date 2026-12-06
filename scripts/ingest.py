#!/usr/bin/env python3
"""Load extracted questions (JSON files) into the database.

Safety rules built into this script:
  * Everything in the file is checked FIRST. If anything is wrong, NOTHING is
    saved and every problem is listed (so it can be fixed and re-run).
  * A backup of the database is taken before anything is written.
  * Chapter names must match the official chapter list (chapters.json).
  * A question that is already in the database (same exam/year/paper code/Q number)
    is skipped, never overwritten.
  * Loading a SECOND set (different paper code) of a year that is already loaded
    is refused unless --allow-second-set is given (the sets contain the same
    questions, so it would only create duplicates).

JSON layout: see references/question_json_format.md
"""

import argparse
import json
import re
import sys
from pathlib import Path

import common

OPTION_LABEL = re.compile(r"^\s*\(\s*[1-4A-Da-d]\s*\)\s*")
LEADING_QNO = re.compile(r"^\s*(?:Q\.?\s*)?\d{1,3}\s*[.)]\s+")
DEVANAGARI = re.compile("[\u0900-\u097f]")
BROKEN = re.compile("[\ue000-\uf8ff\ufffd]|\\(cid:")


def load_json(path):
    try:
        with open(path, encoding="utf-8-sig") as fh:
            return json.load(fh)
    except json.JSONDecodeError as exc:
        common.die(f"{path} is not valid JSON: {exc}")
    except OSError as exc:
        common.die(f"Cannot open {path}: {exc}")


def clean_str(value):
    if value is None:
        return ""
    return re.sub(r"[ \t]+", " ", str(value)).strip()


def validate_file(path, data, home, chapters_home):
    """Return (paper_info, rows, errors, warnings)."""
    errors, warnings = [], []
    if not isinstance(data, dict) or "paper" not in data or "questions" not in data:
        return None, [], [f"{path.name}: file must have 'paper' and 'questions'."], []
    paper = data["paper"]
    exam = clean_str(paper.get("exam") or "NEET").upper()
    try:
        year = int(paper.get("year"))
        if not 1990 <= year <= 2100:
            raise ValueError
    except (TypeError, ValueError):
        return None, [], [f"{path.name}: paper.year must be a 4-digit year."], []
    paper_code = clean_str(paper.get("paper_code"))
    expected = paper.get("expected_questions")
    source_file = clean_str(paper.get("source_file"))
    info = {
        "exam": exam, "year": year, "paper_code": paper_code,
        "expected": int(expected) if expected else None, "source_file": source_file,
    }
    questions = data["questions"]
    if not isinstance(questions, list) or not questions:
        return info, [], [f"{path.name}: 'questions' must be a non-empty list."], []

    rows, seen = [], set()
    for idx, q in enumerate(questions, start=1):
        label = f"{path.name} item #{idx}"
        if not isinstance(q, dict):
            errors.append(f"{label}: not an object.")
            continue
        q_no = q.get("q_no")
        if not isinstance(q_no, int) or isinstance(q_no, bool) or q_no < 1:
            errors.append(f"{label}: q_no must be a whole number >= 1 (got {q_no!r}).")
            continue
        label = f"{path.name} Q{q_no}"
        if q_no in seen:
            errors.append(f"{label}: q_no appears twice in this file.")
            continue
        seen.add(q_no)

        subject = common.canonical_subject(q.get("subject"))
        if not subject:
            errors.append(f"{label}: subject must be Physics, Chemistry or Biology "
                          f"(got {q.get('subject')!r}).")
            continue
        chapter_raw = clean_str(q.get("chapter"))
        chapter = common.resolve_chapter(subject, chapter_raw, chapters_home)
        if not chapter:
            close = common.suggest_chapters(subject, chapter_raw, chapters_home)
            tip = f" Closest: {', '.join(close)}." if close else ""
            errors.append(f"{label}: chapter {chapter_raw!r} is not in the {subject} "
                          f"chapter list.{tip}")
            continue

        text = clean_str(q.get("question"))
        if len(text) < 8:
            errors.append(f"{label}: question text is empty or too short.")
            continue
        if LEADING_QNO.match(text):
            warnings.append(f"{label}: question text starts with a number like '12.' "
                            f"- remove the question number.")
        options = q.get("options")
        if not isinstance(options, list) or len(options) != 4:
            errors.append(f"{label}: options must be a list of exactly 4 items.")
            continue
        cleaned = []
        for number, opt in enumerate(options, start=1):
            opt = clean_str(opt)
            if OPTION_LABEL.match(opt):
                opt = OPTION_LABEL.sub("", opt).strip()
                warnings.append(f"{label}: removed '(n)' label from option {number}.")
            cleaned.append(opt)
        if any(not o for o in cleaned):
            errors.append(f"{label}: one of the 4 options is empty.")
            continue
        if len({common.normalize_text(o) for o in cleaned}) < 4:
            warnings.append(f"{label}: two options look identical - check the extraction.")

        try:
            answer = common.parse_answer(q.get("answer"))
        except ValueError as exc:
            errors.append(f"{label}: {exc}.")
            continue

        difficulty = q.get("difficulty")
        difficulty = clean_str(difficulty).lower() if difficulty else None
        if difficulty and difficulty not in common.DIFFICULTIES:
            errors.append(f"{label}: difficulty must be easy, medium or hard "
                          f"(got {difficulty!r}).")
            continue

        topic = clean_str(q.get("topic")).lower() or None

        needs_image = bool(q.get("needs_image", False))
        image = clean_str(q.get("image")) or None
        if image:
            image_file = (home / image) if not Path(image).is_absolute() else Path(image)
            if not image_file.exists():
                errors.append(f"{label}: image file not found: {image}")
                continue
            needs_image = True

        confidence = clean_str(q.get("confidence") or "high").lower()
        if confidence not in ("high", "low"):
            errors.append(f"{label}: confidence must be 'high' or 'low'.")
            continue
        status = "needs_review" if confidence == "low" else "active"
        notes = clean_str(q.get("notes")) or None

        blob = " ".join([text] + cleaned)
        if BROKEN.search(blob):
            errors.append(f"{label}: contains broken characters (font problem). "
                          f"Re-read this question from the page image.")
            continue
        if DEVANAGARI.search(blob):
            warnings.append(f"{label}: contains Hindi text - store only the English "
                            f"version.")
        opened = len(re.findall(r"[\^_]\{", blob))
        closed = len(re.findall(r"[\^_]\{[^{}]*\}", blob))
        if opened != closed:
            warnings.append(f"{label}: unbalanced ^{{ }} or _{{ }} markup.")

        rows.append({
            "exam": exam, "year": year, "paper_code": paper_code, "q_no": q_no,
            "subject": subject, "chapter": chapter, "topic": topic,
            "difficulty": difficulty, "question_text": text,
            "options": cleaned, "answer": answer, "image_path": image,
            "needs_image": int(needs_image), "status": status, "notes": notes,
            "norm_text": common.normalize_text(text), "source_file": source_file,
        })
    return info, rows, errors, warnings


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    common.add_home_arg(parser)
    parser.add_argument("files", nargs="+", help="one or more JSON files")
    parser.add_argument("--check-only", action="store_true",
                        help="validate and report, but save nothing")
    parser.add_argument("--allow-second-set", action="store_true",
                        help="allow loading a different paper code of a year that is "
                             "already loaded (normally a mistake)")
    args = parser.parse_args()
    home = common.home_dir(args.home)
    chapters_home = home if (home / "chapters.json").exists() else None
    conn = common.connect(home)

    all_errors, all_warnings, batches = [], [], []
    for name in args.files:
        path = Path(name).expanduser()
        data = load_json(path)
        info, rows, errors, warnings = validate_file(path, data, home, chapters_home)
        all_errors += errors
        all_warnings += warnings
        if info and rows:
            batches.append((path, info, rows))

    # second-set guard
    for path, info, _rows in batches:
        other = conn.execute(
            "SELECT DISTINCT paper_code FROM questions WHERE exam=? AND year=? "
            "AND paper_code<>?", (info["exam"], info["year"], info["paper_code"])
        ).fetchall()
        if other and not args.allow_second_set:
            codes = ", ".join(r["paper_code"] or "(blank)" for r in other)
            all_errors.append(
                f"{path.name}: {info['exam']} {info['year']} is already loaded from "
                f"paper code(s) {codes}. All sets of a year contain the same questions "
                f"in a different order, so loading code '{info['paper_code']}' would "
                f"create duplicates. Use --allow-second-set only if you are sure."
            )

    for w in all_warnings:
        print(f"WARNING: {w}")
    if all_errors:
        print(f"\n{len(all_errors)} PROBLEM(S) FOUND - nothing was saved:")
        for e in all_errors:
            print(f"  - {e}")
        sys.exit(1)

    total_new = total_skipped = 0
    touched = set()
    if args.check_only:
        print("\nCheck only: no problems found, nothing saved.")
        return

    backup = common.backup_db(home, "before_ingest")
    try:
        conn.execute("BEGIN")
        for path, info, rows in batches:
            new = skipped = 0
            for r in rows:
                exists = conn.execute(
                    "SELECT 1 FROM questions WHERE exam=? AND year=? AND paper_code=? "
                    "AND q_no=?", (r["exam"], r["year"], r["paper_code"], r["q_no"])
                ).fetchone()
                if exists:
                    skipped += 1
                    continue
                conn.execute(
                    """INSERT INTO questions
                       (exam, year, paper_code, q_no, subject, chapter, topic, difficulty,
                        question_text, option1, option2, option3, option4, answer,
                        image_path, needs_image, status, notes, norm_text, source_file,
                        created_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (r["exam"], r["year"], r["paper_code"], r["q_no"], r["subject"],
                     r["chapter"], r["topic"], r["difficulty"], r["question_text"],
                     *r["options"], r["answer"], r["image_path"], r["needs_image"],
                     r["status"], r["notes"], r["norm_text"], r["source_file"],
                     common.now_iso()),
                )
                new += 1
            total_new += new
            total_skipped += skipped
            touched.add((info["exam"], info["year"], info["paper_code"], info["expected"]))
            print(f"{path.name}: {new} saved, {skipped} skipped (already present)")
        clusters, maybe = common.rebuild_clusters(conn)
        conn.commit()
    except Exception as exc:  # noqa: BLE001
        conn.rollback()
        common.die(f"Saving failed, nothing was changed: {exc}")

    print(f"\nTOTAL: {total_new} new question(s) saved, {total_skipped} skipped.")
    if backup:
        print(f"Backup of the previous database: {backup.name}")
    print(f"Groups of near-identical questions in the whole database: {clusters}")
    if maybe:
        print(f"Possibly-similar pairs (for a human glance): {len(maybe)} "
              f"(run: find_duplicates.py)")

    for exam, year, code, expected in sorted(touched, key=lambda t: (t[1], t[2])):
        rows = conn.execute(
            "SELECT q_no, subject, answer, status, needs_image, image_path FROM questions "
            "WHERE exam=? AND year=? AND paper_code=?", (exam, year, code)
        ).fetchall()
        have = {r["q_no"] for r in rows}
        top = expected or max(have)
        missing = [n for n in range(1, top + 1) if n not in have]
        by_subject = {}
        for r in rows:
            by_subject[r["subject"]] = by_subject.get(r["subject"], 0) + 1
        no_answer = sum(1 for r in rows if r["answer"] is None)
        review = sum(1 for r in rows if r["status"] == "needs_review")
        no_img = sum(1 for r in rows if r["needs_image"] and not r["image_path"])
        print(f"\n--- {exam} {year} (code {code or '-'}) now in database ---")
        print("Questions: " + ", ".join(f"{s} {n}" for s, n in sorted(by_subject.items()))
              + f"  (total {len(rows)})")
        if expected:
            if missing:
                print(f"MISSING question numbers (expected {expected}): {missing}")
            else:
                print(f"All {expected} question numbers are present.")
        else:
            print(f"Highest question number: {top}. Numbers missing below that: "
                  f"{missing if missing else 'none'}")
        print(f"Still without an answer: {no_answer} | waiting for review: {review} | "
              f"need a diagram image: {no_img}")


if __name__ == "__main__":
    main()
