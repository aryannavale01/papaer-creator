#!/usr/bin/env python3
"""See which papers were made and which questions went into them.

  history.py papers          list every paper made so far
  history.py show 3          the questions inside paper number 3
  history.py where 120       in which paper (if any) question id 120 was used
"""

import argparse

import common


def cmd_papers(conn, args):
    rows = conn.execute("SELECT * FROM papers ORDER BY id").fetchall()
    if not rows:
        print("No papers have been made yet.")
        return
    print(common.fmt_table(
        ["Paper", "Created", "Title", "Questions", "Chapters", "Mode"],
        [(r["id"], r["created_at"], r["title"][:34], r["question_count"],
          (r["chapters"] or "")[:40], r["mode"]) for r in rows]))


def cmd_show(conn, args):
    paper = conn.execute("SELECT * FROM papers WHERE id=?", (args.paper_id,)).fetchone()
    if not paper:
        common.die(f"There is no paper number {args.paper_id}.")
    print(f"Paper {paper['id']}: {paper['title']}  ({paper['created_at']})")
    print(f"Files: {paper['pdf_path']}  /  {paper['key_path']}\n")
    rows = conn.execute(
        "SELECT u.position, q.id, q.exam, q.year, q.q_no, q.subject, q.chapter, q.answer "
        "FROM used u JOIN questions q ON q.id = u.question_id "
        "WHERE u.paper_id=? ORDER BY u.position", (args.paper_id,)).fetchall()
    print(common.fmt_table(
        ["No.", "id", "Source", "Subject", "Chapter", "Ans"],
        [(r["position"], r["id"], f"{r['exam']} {r['year']} Q{r['q_no']}", r["subject"],
          r["chapter"][:36], r["answer"]) for r in rows]))


def cmd_where(conn, args):
    r = conn.execute(
        "SELECT u.paper_id, u.used_at, p.title FROM used u JOIN papers p ON p.id=u.paper_id "
        "WHERE u.question_id=?", (args.question_id,)).fetchone()
    if r:
        print(f"Question {args.question_id} was used in paper {r['paper_id']} "
              f"('{r['title']}') on {r['used_at']}.")
    else:
        exists = conn.execute("SELECT 1 FROM questions WHERE id=?",
                              (args.question_id,)).fetchone()
        print("This question has not been used yet." if exists
              else f"No question with id {args.question_id}.")
    past = conn.execute(
        "SELECT paper_id, released_at, reason FROM used_history WHERE question_id=?",
        (args.question_id,)).fetchall()
    for h in past:
        print(f"  (earlier use in paper {h['paper_id']} was released on "
              f"{h['released_at']}: {h['reason']})")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    common.add_home_arg(parser)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("papers")
    p.set_defaults(func=cmd_papers)
    p = sub.add_parser("show")
    p.add_argument("paper_id", type=int)
    p.set_defaults(func=cmd_show)
    p = sub.add_parser("where")
    p.add_argument("question_id", type=int)
    p.set_defaults(func=cmd_where)
    args = parser.parse_args()
    conn = common.connect(common.home_dir(args.home))
    args.func(conn, args)


if __name__ == "__main__":
    main()
