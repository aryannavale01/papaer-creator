#!/usr/bin/env python3
"""Find questions that are repeats of each other (same question asked in
different years, or loaded twice by mistake).

  find_duplicates.py              rebuild the groups and print a summary
  find_duplicates.py --show       also print every group
  find_duplicates.py --maybe      also print pairs that are similar but not
                                  similar enough to be grouped automatically

Questions in one group are never put in the same paper, and once one of them
has been used, the rest of the group is treated as used too.
"""

import argparse

import common


def short(row):
    return (f"id {row['id']} ({row['exam']} {row['year']} Q{row['q_no']}, "
            f"{row['chapter']}): {row['question_text'][:80]!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    common.add_home_arg(parser)
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--maybe", action="store_true")
    parser.add_argument("--threshold", type=float, default=common.DUP_THRESHOLD,
                        help="similarity (0-1) at which two questions are grouped "
                             f"(default {common.DUP_THRESHOLD})")
    args = parser.parse_args()
    if not 0.3 <= args.threshold <= 1:
        common.die("--threshold must be between 0.3 and 1")
    home = common.home_dir(args.home)
    conn = common.connect(home)
    common.backup_db(home, "before_dupes")
    made, maybe = common.rebuild_clusters(conn, threshold=args.threshold)
    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
    in_groups = conn.execute(
        "SELECT COUNT(*) FROM questions WHERE cluster_id IS NOT NULL").fetchone()[0]
    print(f"Questions checked: {total}")
    print(f"Groups of near-identical questions: {made} (covering {in_groups} questions)")
    if args.show:
        ids = [r[0] for r in conn.execute(
            "SELECT DISTINCT cluster_id FROM questions WHERE cluster_id IS NOT NULL "
            "ORDER BY cluster_id")]
        for cid in ids:
            print(f"\nGroup {cid}:")
            for r in conn.execute("SELECT * FROM questions WHERE cluster_id=? ORDER BY year",
                                  (cid,)):
                print("  " + short(r))
    if args.maybe:
        print(f"\nSimilar but not grouped ({len(maybe)} pair(s)):")
        for a, b, sim in sorted(maybe, key=lambda t: -t[2])[:60]:
            ra = conn.execute("SELECT * FROM questions WHERE id=?", (a,)).fetchone()
            rb = conn.execute("SELECT * FROM questions WHERE id=?", (b,)).fetchone()
            print(f"\n  similarity {sim}")
            print("    " + short(ra))
            print("    " + short(rb))
        if len(maybe) > 60:
            print(f"\n  ... and {len(maybe) - 60} more.")


if __name__ == "__main__":
    main()
