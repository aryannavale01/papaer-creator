#!/usr/bin/env python3
"""Look at and correct stored questions.

  edit_questions.py show 12 15 40          full details of questions by id
  edit_questions.py list [filters]         short list; filters: --status --subject
                                           --chapter --year --no-answer --limit
  edit_questions.py search "some words"    find questions containing the words
  edit_questions.py set 12 chapter="Laws of Motion" topic="friction"
                                           change fields (see FIELDS below)
  edit_questions.py approve 12 15 | --all-review [--chapter C]
                                           mark needs_review questions as active
  edit_questions.py status dropped 12 15   set status: active / needs_review /
                                           dropped / out_of_syllabus
  edit_questions.py out-of-syllabus --chapter "Environmental Chemistry"
                                           mark a whole chapter out of syllabus

FIELDS you may change with `set`: chapter, subject, topic, difficulty, answer,
question, option1..option4, explanation, notes, image, status.
A question that was already used in a paper cannot have its text/options/answer
changed unless you add --force (the printed paper would no longer match).
"""

import argparse
import sys

import common

TEXT_FIELDS = {"question", "option1", "option2", "option3", "option4", "answer"}
ALL_FIELDS = {
    "chapter", "subject", "topic", "difficulty", "answer", "question", "option1",
    "option2", "option3", "option4", "explanation", "notes", "image", "status",
}


def show_row(conn, r):
    used = conn.execute("SELECT paper_id FROM used WHERE question_id=?", (r["id"],)).fetchone()
    print("=" * 70)
    print(f"id {r['id']} | {r['exam']} {r['year']} code {r['paper_code'] or '-'} "
          f"Q{r['q_no']} | status: {r['status']}"
          + (f" | USED in paper {used['paper_id']}" if used else ""))
    print(f"{r['subject']} > {r['chapter']} > {r['topic'] or '(no topic)'} | "
          f"difficulty: {r['difficulty'] or '-'} | cluster: {r['cluster_id'] or '-'}")
    print(f"\n{r['question_text']}")
    for n in range(1, 5):
        print(f"  ({n}) {r['option%d' % n]}")
    print(f"\nanswer: {r['answer'] if r['answer'] else '(none)'}"
          + (f" | image: {r['image_path']}" if r["image_path"] else "")
          + (" | NEEDS IMAGE" if r["needs_image"] and not r["image_path"] else ""))
    if r["explanation"]:
        print(f"explanation: {r['explanation']}")
    if r["notes"]:
        print(f"notes: {r['notes']}")


def get_rows(conn, ids):
    rows = []
    for i in ids:
        r = conn.execute("SELECT * FROM questions WHERE id=?", (i,)).fetchone()
        if r is None:
            common.die(f"No question with id {i}.")
        rows.append(r)
    return rows


def cmd_show(conn, home, args):
    for r in get_rows(conn, args.ids):
        show_row(conn, r)


def cmd_list(conn, home, args):
    sql, params = "SELECT * FROM questions WHERE 1=1", []
    if args.status:
        sql += " AND status=?"
        params.append(args.status)
    if args.subject:
        sub = common.canonical_subject(args.subject)
        if not sub:
            common.die("Subject must be Physics, Chemistry or Biology.")
        sql += " AND subject=?"
        params.append(sub)
    if args.chapter:
        sql += " AND chapter=?"
        params.append(args.chapter)
    if args.year:
        sql += " AND year=?"
        params.append(args.year)
    if args.no_answer:
        sql += " AND answer IS NULL AND status<>'dropped'"
    sql += " ORDER BY year, q_no LIMIT ?"
    params.append(args.limit)
    rows = conn.execute(sql, params).fetchall()
    if not rows:
        print("No matching questions.")
        return
    print(common.fmt_table(
        ["id", "year", "Q#", "subject", "chapter", "status", "ans", "question"],
        [(r["id"], r["year"], r["q_no"], r["subject"], r["chapter"][:28], r["status"],
          r["answer"] or "-", r["question_text"][:60].replace("\n", " ")) for r in rows]))
    print(f"\n{len(rows)} shown (limit {args.limit}).")


def cmd_search(conn, home, args):
    words = common.normalize_text(args.text)
    rows = conn.execute(
        "SELECT * FROM questions WHERE norm_text LIKE ? ORDER BY year, q_no LIMIT ?",
        (f"%{words}%", args.limit)).fetchall()
    if not rows:
        print("Nothing found.")
        return
    for r in rows:
        show_row(conn, r)


def used_ids(conn, ids):
    marks = ",".join("?" * len(ids))
    return {r[0] for r in conn.execute(
        f"SELECT question_id FROM used WHERE question_id IN ({marks})", ids)}


def cmd_set(conn, home, args):
    changes = {}
    for pair in args.assignments:
        if "=" not in pair:
            common.die(f"'{pair}' is not in the form field=value")
        field, value = pair.split("=", 1)
        field = field.strip().lower()
        if field not in ALL_FIELDS:
            common.die(f"Unknown field '{field}'. Allowed: {sorted(ALL_FIELDS)}")
        changes[field] = value
    rows = get_rows(conn, [args.id])
    row = rows[0]
    if used_ids(conn, [args.id]) and TEXT_FIELDS & set(changes) and not args.force:
        common.die("This question was already used in a paper. Changing its text, "
                   "options or answer would no longer match the printed paper. "
                   "Add --force if you really want that.")

    sets, params = {}, []
    subject = row["subject"]
    if "subject" in changes:
        subject = common.canonical_subject(changes["subject"])
        if not subject:
            common.die("Subject must be Physics, Chemistry or Biology.")
        sets["subject"] = subject
    chapters_home = home if (home / "chapters.json").exists() else None
    if "chapter" in changes or "subject" in changes:
        name = changes.get("chapter", row["chapter"])
        chapter = common.resolve_chapter(subject, name, chapters_home)
        if not chapter:
            close = common.suggest_chapters(subject, name, chapters_home)
            common.die(f"'{name}' is not a {subject} chapter. Closest: {close}")
        sets["chapter"] = chapter
    if "topic" in changes:
        sets["topic"] = changes["topic"].strip().lower() or None
    if "difficulty" in changes:
        d = changes["difficulty"].strip().lower()
        if d and d not in common.DIFFICULTIES:
            common.die("difficulty must be easy, medium or hard")
        sets["difficulty"] = d or None
    if "answer" in changes:
        try:
            sets["answer"] = common.parse_answer(changes["answer"])
        except ValueError as exc:
            common.die(str(exc))
    if "status" in changes:
        if changes["status"] not in common.STATUSES:
            common.die(f"status must be one of {common.STATUSES}")
        sets["status"] = changes["status"]
    for f in ("explanation", "notes", "option1", "option2", "option3", "option4"):
        if f in changes:
            if f.startswith("option") and not changes[f].strip():
                common.die(f"{f} cannot be empty")
            sets[f] = changes[f].strip() or None
    if "question" in changes:
        if len(changes["question"].strip()) < 8:
            common.die("question text is too short")
        sets["question_text"] = changes["question"].strip()
    if "image" in changes:
        img = changes["image"].strip()
        if img and not (home / img).exists() and not common.Path(img).exists():
            common.die(f"Image file not found: {img}")
        sets["image_path"] = img or None
        if img:
            sets["needs_image"] = 1

    if not sets:
        common.die("Nothing to change.")
    if {"question_text", "option1", "option2", "option3", "option4"} & set(sets):
        merged = dict(row)
        merged.update(sets)
        sets["norm_text"] = common.normalize_text(merged["question_text"])

    common.backup_db(home, "before_edit")
    cols = ", ".join(f"{k}=?" for k in sets)
    conn.execute(f"UPDATE questions SET {cols} WHERE id=?", list(sets.values()) + [args.id])
    if {"question_text", "option1", "option2", "option3", "option4"} & set(sets):
        common.rebuild_clusters(conn)
    conn.commit()
    print(f"Question {args.id} updated: {', '.join(sets)}")


def cmd_status(conn, home, args):
    if args.new_status not in common.STATUSES:
        common.die(f"status must be one of {common.STATUSES}")
    get_rows(conn, args.ids)
    common.backup_db(home, "before_status")
    conn.executemany("UPDATE questions SET status=? WHERE id=?",
                     [(args.new_status, i) for i in args.ids])
    conn.commit()
    print(f"{len(args.ids)} question(s) set to '{args.new_status}'.")


def cmd_approve(conn, home, args):
    if args.all_review:
        sql, params = "SELECT id FROM questions WHERE status='needs_review'", []
        if args.chapter:
            sql += " AND chapter=?"
            params.append(args.chapter)
        ids = [r[0] for r in conn.execute(sql, params)]
    else:
        ids = args.ids
        get_rows(conn, ids)
    if not ids:
        print("Nothing to approve.")
        return
    common.backup_db(home, "before_approve")
    conn.executemany("UPDATE questions SET status='active' WHERE id=? AND "
                     "status='needs_review'", [(i,) for i in ids])
    conn.commit()
    print(f"{len(ids)} question(s) approved (status = active).")


def cmd_out_of_syllabus(conn, home, args):
    sub = common.canonical_subject(args.subject) if args.subject else None
    sql, params = "SELECT id FROM questions WHERE chapter=? AND status IN ('active','needs_review')", [args.chapter]
    if sub:
        sql += " AND subject=?"
        params.append(sub)
    ids = [r[0] for r in conn.execute(sql, params)]
    if not ids:
        print("No active questions in that chapter.")
        return
    common.backup_db(home, "before_syllabus")
    conn.executemany("UPDATE questions SET status='out_of_syllabus' WHERE id=?",
                     [(i,) for i in ids])
    conn.commit()
    print(f"{len(ids)} question(s) of '{args.chapter}' marked out_of_syllabus.")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    common.add_home_arg(parser)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("show")
    p.add_argument("ids", nargs="+", type=int)
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("list")
    p.add_argument("--status", choices=common.STATUSES)
    p.add_argument("--subject")
    p.add_argument("--chapter")
    p.add_argument("--year", type=int)
    p.add_argument("--no-answer", action="store_true")
    p.add_argument("--limit", type=int, default=40)
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("search")
    p.add_argument("text")
    p.add_argument("--limit", type=int, default=10)
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("set")
    p.add_argument("id", type=int)
    p.add_argument("assignments", nargs="+")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_set)

    p = sub.add_parser("status")
    p.add_argument("new_status")
    p.add_argument("ids", nargs="+", type=int)
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("approve")
    p.add_argument("ids", nargs="*", type=int)
    p.add_argument("--all-review", action="store_true")
    p.add_argument("--chapter")
    p.set_defaults(func=cmd_approve)

    p = sub.add_parser("out-of-syllabus")
    p.add_argument("--chapter", required=True)
    p.add_argument("--subject")
    p.set_defaults(func=cmd_out_of_syllabus)

    args = parser.parse_args()
    home = common.home_dir(args.home)
    conn = common.connect(home)
    if args.cmd == "approve" and not args.ids and not args.all_review:
        common.die("Give question ids, or use --all-review.")
    args.func(conn, home, args)


if __name__ == "__main__":
    main()
