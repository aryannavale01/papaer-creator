#!/usr/bin/env python3
"""Read-only reports about what is in the database.

  stats.py overview             totals + how many questions are still unused
  stats.py chapters [--subject Physics]
                                per chapter: total / ready / used / still available
  stats.py years                per year: how many questions, missing numbers, no answer
  stats.py alerts [--min 15]    chapters that are running out of unused questions
  stats.py topics [--subject S --chapter C]
                                topic names already in use (reuse them when tagging)
"""

import argparse

import common

READY = "q.status = 'active' AND q.answer IS NOT NULL"


def available_sql():
    """Unused AND no similar question was used before AND ready."""
    return (
        f"{READY} AND q.id NOT IN (SELECT question_id FROM used) "
        "AND (q.cluster_id IS NULL OR q.cluster_id NOT IN ("
        "  SELECT q2.cluster_id FROM questions q2 JOIN used u ON u.question_id = q2.id "
        "  WHERE q2.cluster_id IS NOT NULL))"
    )


def cmd_overview(conn, args):
    total = conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
    if total == 0:
        print("The database is empty. No questions have been loaded yet.")
        return
    q = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
    print(f"Total questions stored      : {total}")
    print(f"Years covered               : "
          f"{q('SELECT COUNT(DISTINCT year) FROM questions')} "
          f"({q('SELECT MIN(year) FROM questions')}-{q('SELECT MAX(year) FROM questions')})")
    print(f"Ready to use (active+answer): {q(f'SELECT COUNT(*) FROM questions q WHERE {READY}')}")
    for status in common.STATUSES[1:]:
        n = q(f"SELECT COUNT(*) FROM questions WHERE status='{status}'")
        if n:
            print(f"  {status:<16}: {n}")
    no_ans = q("SELECT COUNT(*) FROM questions WHERE answer IS NULL AND status<>'dropped'")
    if no_ans:
        print(f"  without answer  : {no_ans}")
    img = q("SELECT COUNT(*) FROM questions WHERE needs_image=1 AND image_path IS NULL")
    if img:
        print(f"  need a diagram  : {img} (kept out of papers until an image is added)")
    print(f"Papers created so far       : {q('SELECT COUNT(*) FROM papers')}")
    print(f"Questions already used      : {q('SELECT COUNT(*) FROM used')}")
    print(f"Still available for papers  : "
          f"{q(f'SELECT COUNT(*) FROM questions q WHERE {available_sql()}')}")
    print()
    rows = conn.execute(
        f"SELECT q.subject, COUNT(*) total, "
        f"SUM(CASE WHEN {READY} THEN 1 ELSE 0 END) ready, "
        f"SUM(CASE WHEN {available_sql()} THEN 1 ELSE 0 END) avail "
        f"FROM questions q GROUP BY q.subject ORDER BY q.subject").fetchall()
    print(common.fmt_table(["Subject", "Total", "Ready", "Available"],
                           [(r[0], r[1], r[2], r[3]) for r in rows]))


def cmd_chapters(conn, args):
    where, params = "", []
    if args.subject:
        sub = common.canonical_subject(args.subject)
        if not sub:
            common.die("Subject must be Physics, Chemistry or Biology.")
        where, params = "WHERE q.subject = ?", [sub]
    rows = conn.execute(
        f"SELECT q.subject, q.chapter, COUNT(*) total, "
        f"SUM(CASE WHEN {READY} THEN 1 ELSE 0 END) ready, "
        f"SUM(CASE WHEN q.id IN (SELECT question_id FROM used) THEN 1 ELSE 0 END) used, "
        f"SUM(CASE WHEN {available_sql()} THEN 1 ELSE 0 END) avail "
        f"FROM questions q {where} GROUP BY q.subject, q.chapter "
        f"ORDER BY q.subject, q.chapter", params).fetchall()
    if not rows:
        print("No questions found.")
        return
    print(common.fmt_table(["Subject", "Chapter", "Total", "Ready", "Used", "Available"],
                           [tuple(r) for r in rows]))


def cmd_years(conn, args):
    rows = conn.execute(
        "SELECT exam, year, paper_code, COUNT(*) n, MAX(q_no) top, "
        "SUM(CASE WHEN answer IS NULL AND status<>'dropped' THEN 1 ELSE 0 END) no_ans, "
        "SUM(CASE WHEN status='needs_review' THEN 1 ELSE 0 END) review, "
        "SUM(CASE WHEN status='dropped' THEN 1 ELSE 0 END) dropped "
        "FROM questions GROUP BY exam, year, paper_code ORDER BY year").fetchall()
    if not rows:
        print("No questions found.")
        return
    out = []
    for r in rows:
        nums = {x[0] for x in conn.execute(
            "SELECT q_no FROM questions WHERE exam=? AND year=? AND paper_code=?",
            (r["exam"], r["year"], r["paper_code"]))}
        missing = [n for n in range(1, r["top"] + 1) if n not in nums]
        shown = (str(missing[:12]) + ("..." if len(missing) > 12 else "")) if missing else "-"
        out.append((r["exam"], r["year"], r["paper_code"] or "-", r["n"], r["top"],
                    shown, r["no_ans"], r["review"], r["dropped"]))
    print(common.fmt_table(
        ["Exam", "Year", "Code", "Stored", "Highest Q#", "Missing Q#", "No answer",
         "Review", "Dropped"], out))
    print("\n'Missing Q#' lists numbers absent below the highest stored number. Compare "
          "'Highest Q#' with the real paper length (180 or 200 for recent years).")


def cmd_alerts(conn, args):
    rows = conn.execute(
        f"SELECT q.subject, q.chapter, "
        f"SUM(CASE WHEN {available_sql()} THEN 1 ELSE 0 END) avail "
        f"FROM questions q GROUP BY q.subject, q.chapter ORDER BY avail, q.subject").fetchall()
    low = [tuple(r) for r in rows if r["avail"] < args.min]
    if not low:
        print(f"No chapter has fewer than {args.min} unused questions left.")
        return
    print(f"Chapters with fewer than {args.min} unused questions left:")
    print(common.fmt_table(["Subject", "Chapter", "Available"], low))
    data = common.load_chapters()
    have = {(r["subject"], r["chapter"]) for r in rows}
    empty = [(s, c) for s, chs in data["subjects"].items() for c in chs if (s, c) not in have]
    if empty:
        print(f"\n{len(empty)} chapter(s) have NO questions at all yet (never tagged).")


def cmd_topics(conn, args):
    sql = ("SELECT subject, chapter, topic, COUNT(*) n, COUNT(DISTINCT year) yrs "
           "FROM questions WHERE topic IS NOT NULL")
    params = []
    if args.subject:
        sub = common.canonical_subject(args.subject)
        if not sub:
            common.die("Subject must be Physics, Chemistry or Biology.")
        sql += " AND subject = ?"
        params.append(sub)
    if args.chapter:
        sql += " AND chapter = ?"
        params.append(args.chapter)
    sql += " GROUP BY subject, chapter, topic ORDER BY subject, chapter, n DESC"
    rows = conn.execute(sql, params).fetchall()
    if not rows:
        print("No topics stored yet.")
        return
    print(common.fmt_table(["Subject", "Chapter", "Topic", "Questions", "Years"],
                           [tuple(r) for r in rows]))


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    common.add_home_arg(parser)
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("overview")
    p = sub.add_parser("chapters")
    p.add_argument("--subject")
    sub.add_parser("years")
    p = sub.add_parser("alerts")
    p.add_argument("--min", type=int, default=15)
    p = sub.add_parser("topics")
    p.add_argument("--subject")
    p.add_argument("--chapter")
    args = parser.parse_args()
    conn = common.connect(common.home_dir(args.home))
    handlers = {"overview": cmd_overview, "chapters": cmd_chapters, "years": cmd_years,
                "alerts": cmd_alerts, "topics": cmd_topics}
    handlers[args.cmd or "overview"](conn, args)


if __name__ == "__main__":
    main()
