#!/usr/bin/env python3
"""Release questions so they can appear in papers again.

This is the ONLY way a used question becomes available again, and it needs
--yes so it can never happen by accident. A backup is taken first and the
released questions are remembered in the used_history table.

  reset_used.py paper 3 --yes            take paper 3 back (e.g. it was never
                                         given to the student) - its questions
                                         become available again
  reset_used.py chapter "Laws of Motion" --yes [--subject Physics]
                                         release all used questions of a chapter
  reset_used.py all --yes                release everything
"""

import argparse

import common


def release(conn, rows, reason):
    now = common.now_iso()
    conn.executemany(
        "INSERT INTO used_history (question_id, paper_id, used_at, released_at, reason) "
        "VALUES (?,?,?,?,?)",
        [(r["question_id"], r["paper_id"], r["used_at"], now, reason) for r in rows])
    conn.executemany("DELETE FROM used WHERE question_id=?",
                     [(r["question_id"],) for r in rows])


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    common.add_home_arg(parser)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("paper")
    p.add_argument("paper_id", type=int)
    p = sub.add_parser("chapter")
    p.add_argument("name")
    p.add_argument("--subject")
    sub.add_parser("all")
    parser.add_argument("--yes", action="store_true",
                        help="required: confirms you really want to release questions")
    for p in sub.choices.values():
        p.add_argument("--yes", action="store_true", dest="yes_sub")
    args = parser.parse_args()
    confirmed = args.yes or getattr(args, "yes_sub", False)

    home = common.home_dir(args.home)
    conn = common.connect(home)

    if args.cmd == "paper":
        paper = conn.execute("SELECT * FROM papers WHERE id=?", (args.paper_id,)).fetchone()
        if not paper:
            common.die(f"There is no paper number {args.paper_id}.")
        rows = conn.execute("SELECT * FROM used WHERE paper_id=?", (args.paper_id,)).fetchall()
        reason = f"paper {args.paper_id} taken back"
        what = f"paper {args.paper_id} ('{paper['title']}')"
    elif args.cmd == "chapter":
        sql = ("SELECT u.* FROM used u JOIN questions q ON q.id = u.question_id "
               "WHERE q.chapter = ?")
        params = [args.name]
        if args.subject:
            sub_name = common.canonical_subject(args.subject)
            if not sub_name:
                common.die("Subject must be Physics, Chemistry or Biology.")
            sql += " AND q.subject = ?"
            params.append(sub_name)
        rows = conn.execute(sql, params).fetchall()
        reason = f"chapter '{args.name}' reset"
        what = f"chapter '{args.name}'"
    else:
        rows = conn.execute("SELECT * FROM used").fetchall()
        reason = "full reset"
        what = "ALL papers"

    print(f"{len(rows)} used question(s) would be released from {what}.")
    if not rows:
        return
    if not confirmed:
        print("Nothing changed. To go ahead, run the same command again with --yes")
        return
    backup = common.backup_db(home, "before_reset")
    conn.execute("BEGIN")
    try:
        release(conn, rows, reason)
        conn.commit()
    except Exception as exc:  # noqa: BLE001
        conn.rollback()
        common.die(f"Failed, nothing was changed: {exc}")
    print(f"Done. {len(rows)} question(s) can be used in new papers again.")
    if args.cmd == "paper":
        print(f"(The printed files of paper {args.paper_id} are untouched. "
              f"The same questions may now appear in a new paper.)")
    if backup:
        print(f"Backup of the database before this change: {backup.name}")


if __name__ == "__main__":
    main()
