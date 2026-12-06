#!/usr/bin/env python3
"""Attach the official answer key to a paper that is already loaded.

Input (JSON):
  {
    "exam": "NEET", "year": 2020, "paper_code": "E3",
    "answers": {"1": 3, "2": 1, "3": "B", ...},
    "dropped": [57, 112]          # optional: questions NTA dropped / gave bonus marks
  }
or a CSV with the columns  q_no,answer .  For CSV also pass --exam --year --paper-code.

IMPORTANT: the answer key must be the key of the SAME paper code that was loaded.
Keys for different sets list the answers in a different order.
"""

import argparse
import csv
import json
import sys
from pathlib import Path

import common


def read_input(args):
    path = Path(args.file).expanduser()
    if not path.exists():
        common.die(f"File not found: {path}")
    if path.suffix.lower() == ".csv":
        if args.year is None:
            common.die("For a CSV file you must also pass --year (and --paper-code).")
        answers, dropped = {}, []
        with open(path, encoding="utf-8-sig", newline="") as fh:
            for row in csv.DictReader(fh):
                row = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
                if "q_no" not in row or "answer" not in row:
                    common.die("CSV needs the columns: q_no,answer")
                answers[row["q_no"]] = row["answer"]
        return args.exam, args.year, args.paper_code or "", answers, dropped
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        common.die(f"{path} is not valid JSON: {exc}")
    try:
        year = int(data["year"])
        answers = data["answers"]
    except (KeyError, TypeError, ValueError):
        common.die("JSON needs 'year' and 'answers'.")
    return (
        str(data.get("exam", "NEET")).upper(),
        year,
        str(data.get("paper_code", "")),
        answers,
        data.get("dropped", []) or [],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    common.add_home_arg(parser)
    parser.add_argument("file")
    parser.add_argument("--exam", default="NEET")
    parser.add_argument("--year", type=int)
    parser.add_argument("--paper-code", default=None)
    parser.add_argument("--overwrite", action="store_true",
                        help="replace answers that are already stored and differ")
    args = parser.parse_args()
    home = common.home_dir(args.home)
    conn = common.connect(home)

    exam, year, code, answers, dropped = read_input(args)
    rows = conn.execute(
        "SELECT id, q_no, answer, status FROM questions "
        "WHERE exam=? AND year=? AND paper_code=?", (exam, year, code)
    ).fetchall()
    if not rows:
        codes = conn.execute(
            "SELECT DISTINCT paper_code FROM questions WHERE exam=? AND year=?",
            (exam, year)).fetchall()
        hint = (f" Loaded code(s) for that year: "
                f"{', '.join(r['paper_code'] or '(blank)' for r in codes)}.") if codes else ""
        common.die(f"No loaded questions for {exam} {year} code '{code}'.{hint}")
    by_q = {r["q_no"]: r for r in rows}

    errors, updates, same, conflicts, missing_q = [], [], 0, [], []
    for raw_no, raw_ans in answers.items():
        try:
            q_no = int(raw_no)
            ans = common.parse_answer(raw_ans)
        except ValueError as exc:
            errors.append(f"Q{raw_no}: {exc}")
            continue
        if ans is None:
            errors.append(f"Q{q_no}: empty answer")
            continue
        row = by_q.get(q_no)
        if row is None:
            missing_q.append(q_no)
            continue
        if row["answer"] is None:
            updates.append((ans, row["id"]))
        elif row["answer"] == ans:
            same += 1
        else:
            conflicts.append((q_no, row["answer"], ans, row["id"]))

    drop_ids = []
    for raw in dropped:
        try:
            q_no = int(raw)
        except (TypeError, ValueError):
            errors.append(f"dropped: bad question number {raw!r}")
            continue
        if q_no in by_q:
            drop_ids.append(by_q[q_no]["id"])
        else:
            missing_q.append(q_no)

    if errors:
        print(f"{len(errors)} PROBLEM(S) - nothing was saved:")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)

    if conflicts and not args.overwrite:
        print("CONFLICT: these questions already have a DIFFERENT answer stored:")
        for q_no, old, new, _ in conflicts:
            print(f"  Q{q_no}: stored {old}, new file says {new}")
        print("Nothing was saved. Check which one is right. If the new file is "
              "correct, run again with --overwrite.")
        sys.exit(1)

    backup = common.backup_db(home, "before_answers")
    conn.execute("BEGIN")
    try:
        conn.executemany("UPDATE questions SET answer=? WHERE id=?", updates)
        for _q, _old, new, qid in conflicts:
            conn.execute("UPDATE questions SET answer=? WHERE id=?", (new, qid))
        for qid in drop_ids:
            conn.execute(
                "UPDATE questions SET status='dropped', "
                "notes=COALESCE(notes || ' | ', '') || 'dropped by NTA / bonus' "
                "WHERE id=?", (qid,))
        conn.commit()
    except Exception as exc:  # noqa: BLE001
        conn.rollback()
        common.die(f"Saving failed, nothing was changed: {exc}")

    left = conn.execute(
        "SELECT q_no FROM questions WHERE exam=? AND year=? AND paper_code=? "
        "AND answer IS NULL AND status<>'dropped' ORDER BY q_no", (exam, year, code)
    ).fetchall()
    print(f"{exam} {year} (code {code or '-'}): {len(updates)} answers added, "
          f"{same} already matched, {len(conflicts) if args.overwrite else 0} replaced, "
          f"{len(drop_ids)} marked dropped.")
    if missing_q:
        print(f"WARNING: the key mentions question numbers that are not loaded: "
              f"{sorted(set(missing_q))}")
    if left:
        print(f"Still WITHOUT an answer (will not be used in papers): "
              f"{[r['q_no'] for r in left]}")
    else:
        print("Every question of this paper now has an answer.")
    if backup:
        print(f"Backup: {backup.name}")


if __name__ == "__main__":
    main()
