#!/usr/bin/env python3
"""Create a new question paper from the stored PYQs - without ever repeating one.

Typical use (two steps, so the person can look before anything is "used up"):

  1) preview   python make_paper.py --chapter "Laws of Motion" \\
                    --chapter "Work, Energy and Power" --chapter "Gravitation" \\
                    --per-chapter 15 --mode important --preview
     -> shows the chosen questions and writes a PREVIEW pdf. NOTHING is marked
        as used.
  2) finalize  python make_paper.py --finalize
     -> creates the real paper + answer key and records every question as used.

Or do both at once by leaving out --preview / --finalize.

Rules this script enforces (they cannot be switched off by accident):
  * a question that was used in an earlier paper is never chosen again
  * a question that is a near-copy of an earlier used question is not chosen either
    (unless --allow-similar)
  * two near-copies are never in the same paper
  * only questions that are active AND have an official answer AND (if they need a
    diagram) have the diagram image are eligible
  * the paper, the answer key and the "used" records are saved together: if making
    the PDF fails, nothing is marked as used
"""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import common
import paper_pdf

SUBJECT_ORDER = {s: i for i, s in enumerate(common.SUBJECTS)}
MIX = {"easy": 0.30, "medium": 0.50, "hard": 0.20}


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def uniform(seed, qid, salt=""):
    """Stable pseudo-random number in (0,1) for (seed, question). Because it
    depends only on the seed and the question id, removing one question from the
    pool never reshuffles the others."""
    digest = hashlib.sha256(f"{seed}:{salt}:{qid}".encode()).digest()
    return (int.from_bytes(digest[:8], "big") + 1) / (2 ** 64 + 2)


def row_dict(r):
    d = dict(r)
    d["options"] = [d["option1"], d["option2"], d["option3"], d["option4"]]
    return d


def used_sets(conn):
    used_ids = {r[0] for r in conn.execute("SELECT question_id FROM used")}
    used_clusters = {r[0] for r in conn.execute(
        "SELECT DISTINCT q.cluster_id FROM questions q JOIN used u ON u.question_id=q.id "
        "WHERE q.cluster_id IS NOT NULL")}
    return used_ids, used_clusters


def image_ok(q, home):
    if not q["needs_image"]:
        return True
    if not q["image_path"]:
        return False
    p = Path(q["image_path"])
    return (p if p.is_absolute() else home / p).exists()


def diff_of(q):
    return q["difficulty"] or "medium"


def allocate(total, avail):
    """Share `total` between buckets as evenly as possible, never giving a bucket
    more than it has. Returns (quota, still_missing)."""
    quota = {label: 0 for label in avail}
    remaining = total
    while remaining > 0:
        moved = False
        for label in avail:
            if remaining == 0:
                break
            if quota[label] < avail[label]:
                quota[label] += 1
                remaining -= 1
                moved = True
        if not moved:
            break
    return quota, remaining


def take(ranked, k, chosen_ids, chosen_clusters):
    out = []
    for q in ranked:
        if len(out) >= k:
            break
        if q["id"] in chosen_ids:
            continue
        c = q["cluster_id"]
        if c is not None and c in chosen_clusters:
            continue
        out.append(q)
        chosen_ids.add(q["id"])
        if c is not None:
            chosen_clusters.add(c)
    return out


def distinct_count(cands):
    clusters = {q["cluster_id"] for q in cands if q["cluster_id"] is not None}
    singles = sum(1 for q in cands if q["cluster_id"] is None)
    return singles + len(clusters)


# --------------------------------------------------------------------------
# selection
# --------------------------------------------------------------------------
def build_pools(conn, home, buckets, args, extra_used_ids=(), extra_used_clusters=()):
    """Return ({label: [candidate dicts]}, warnings)."""
    used_ids, used_clusters = used_sets(conn)
    used_ids |= set(extra_used_ids)
    used_clusters |= set(extra_used_clusters)
    exclude = set(args.exclude_ids)

    rows = [row_dict(r) for r in conn.execute(
        "SELECT * FROM questions WHERE status='active' AND answer IS NOT NULL "
        "ORDER BY id")]
    if args.years:
        wanted_years = set(args.years)
        rows = [q for q in rows if q["year"] in wanted_years]
    if args.mode == "recent" and rows:
        newest = max(q["year"] for q in rows)
        rows = [q for q in rows if q["year"] >= newest - args.recent_years + 1]

    by_pair = {}
    for q in rows:
        by_pair.setdefault((q["subject"], q["chapter"]), []).append(q)

    pools, warnings, taken_ids = {}, [], set()
    for label, pairs in buckets:
        pool = []
        for pair in pairs:
            for q in by_pair.get(pair, []):
                if q["id"] in taken_ids:
                    continue
                if q["id"] in used_ids or q["id"] in exclude:
                    continue
                if not args.allow_similar and q["cluster_id"] in used_clusters \
                        and q["cluster_id"] is not None:
                    continue
                if not image_ok(q, home):
                    continue
                if args.difficulty in common.DIFFICULTIES and diff_of(q) != args.difficulty:
                    continue
                pool.append(q)
                taken_ids.add(q["id"])
        pools[label] = pool
    return pools, warnings


def weights(conn):
    """importance weights for 'important' mode"""
    topic_years = {}
    for r in conn.execute(
            "SELECT subject, chapter, topic, COUNT(DISTINCT year) n FROM questions "
            "WHERE topic IS NOT NULL AND status IN ('active','needs_review') "
            "GROUP BY subject, chapter, topic"):
        topic_years[(r["subject"], r["chapter"], r["topic"])] = r["n"]
    cluster_years = {r["cluster_id"]: r["n"] for r in conn.execute(
        "SELECT cluster_id, COUNT(DISTINCT year) n FROM questions "
        "WHERE cluster_id IS NOT NULL GROUP BY cluster_id")}
    return topic_years, cluster_years


def select_questions(conn, home, buckets, args, total):
    pools, warnings = build_pools(conn, home, buckets, args)
    topic_years, cluster_years = weights(conn)

    def weight(q):
        if args.mode != "important":
            return 1.0
        w = topic_years.get((q["subject"], q["chapter"], q["topic"]), 1)
        if q["cluster_id"] is not None:
            w += 2 * (cluster_years.get(q["cluster_id"], 1) - 1)
        return float(max(w, 1))

    ranked = {}
    for label, pool in pools.items():
        scored = sorted(pool, key=lambda q: -(uniform(args.seed, q["id"]) ** (1.0 / weight(q))))
        ranked[label] = scored

    avail = {label: distinct_count(pool) for label, pool in pools.items()}
    quota, missing = allocate(total, avail)

    if missing and not args.allow_short:
        lines = [f"  - {label}: {avail[label]} unused question(s) available"
                 for label in avail]
        common.die(
            f"Not enough unused questions: you asked for {total} but only "
            f"{total - missing} are available.\n" + "\n".join(lines) +
            "\nOptions: ask for fewer questions, add more chapters, widen the years, "
            "or add --allow-short to make a shorter paper.")

    chosen_ids, chosen_clusters, picked = set(), set(), {}
    for label, _pairs in buckets:
        k = quota[label]
        pool = ranked[label]
        if args.difficulty == "mixed":
            groups = {d: [q for q in pool if diff_of(q) == d] for d in MIX}
            targets = {"easy": round(MIX["easy"] * k), "hard": round(MIX["hard"] * k)}
            targets["medium"] = k - targets["easy"] - targets["hard"]
            got = []
            for d in ("medium", "easy", "hard"):
                got += take(groups[d], targets[d], chosen_ids, chosen_clusters)
            if len(got) < k:
                got += take(pool, k - len(got), chosen_ids, chosen_clusters)
        else:
            got = take(pool, k, chosen_ids, chosen_clusters)
        picked[label] = got

    # fill pass: near-copies shared between chapters can leave a bucket short
    count = sum(len(v) for v in picked.values())
    guard = 0
    while count < total and guard < total * 3:
        guard += 1
        progressed = False
        for label, _pairs in buckets:
            if count >= total:
                break
            extra = take(ranked[label], 1, chosen_ids, chosen_clusters)
            if extra:
                picked[label] += extra
                count += 1
                progressed = True
        if not progressed:
            break
    if count < total:
        if not args.allow_short:
            common.die(f"Could only find {count} usable questions for {total} requested "
                       f"(near-identical questions were skipped). Use fewer questions or "
                       f"add --allow-short.")
        warnings.append(f"Paper is SHORT: {count} questions instead of {total}.")

    for label, _pairs in buckets:
        want = quota[label]
        got = len(picked[label])
        if got < want:
            warnings.append(f"'{label}' could give only {got} (planned {want}).")

    # order: subject order, then bucket order, then shuffled inside a bucket
    bucket_index = {label: i for i, (label, _p) in enumerate(buckets)}
    final = []
    for label, qs in picked.items():
        for q in qs:
            q["bucket"] = label
            final.append(q)
    if args.shuffle:
        final.sort(key=lambda q: (SUBJECT_ORDER[q["subject"]], uniform(args.seed, q["id"], "s")))
    else:
        final.sort(key=lambda q: (SUBJECT_ORDER[q["subject"]], bucket_index[q["bucket"]],
                                  uniform(args.seed, q["id"], "o")))
    requested_vs_got = [(label, (args.per_chapter if args.per_chapter else quota[label]),
                         len(picked[label]), avail[label]) for label, _ in buckets]
    return final, warnings, requested_vs_got


# --------------------------------------------------------------------------
# output
# --------------------------------------------------------------------------
def describe(final, warnings, requested_vs_got, seed, mode):
    print(f"Mode: {mode} | seed: {seed} | questions: {len(final)}")
    print()
    print(common.fmt_table(
        ["Chapter / group", "Planned", "Chosen", "Unused available before"],
        requested_vs_got))
    for w in warnings:
        print(f"WARNING: {w}")
    print()
    rows = []
    for i, q in enumerate(final, start=1):
        rows.append((i, q["id"], f"{q['exam']} {q['year']} Q{q['q_no']}", q["subject"][:4],
                     q["chapter"][:26], q["difficulty"] or "-",
                     q["question_text"][:58].replace("\n", " ")))
    print(common.fmt_table(["No.", "id", "Source", "Sub", "Chapter", "Diff", "Question"],
                           rows))
    years = {}
    for q in final:
        years[q["year"]] = years.get(q["year"], 0) + 1
    print("\nYears used: " + ", ".join(f"{y} x{n}" for y, n in sorted(years.items())))


def make_meta(args, final, title):
    minutes = args.time_minutes or max(10, int(math.ceil(len(final) * 200 / 180 / 5.0) * 5))
    return {
        "title": title, "time_minutes": minutes, "marks_correct": args.marks_correct,
        "marks_wrong": args.marks_wrong, "date": common.now_iso()[:10],
    }


def numbered(final):
    out = []
    for i, q in enumerate(final, start=1):
        d = dict(q)
        d["no"] = i
        out.append(d)
    return out


def save_preview(home, args, final, buckets_raw):
    folder = home / "papers"
    folder.mkdir(exist_ok=True)
    qs = numbered(final)
    meta = make_meta(args, final, (args.title or "Practice Paper") + " (PREVIEW - not final)")
    pdf = folder / "PREVIEW_paper.pdf"
    key = folder / "PREVIEW_answer_key.pdf"
    paper_pdf.build_question_paper(pdf, meta, qs, home, args.show_source)
    paper_pdf.build_answer_key(key, meta, qs, home)
    record = {
        "ids": [q["id"] for q in final],
        "seed": args.seed, "mode": args.mode, "title": args.title,
        "chapters": buckets_raw, "time_minutes": args.time_minutes,
        "marks_correct": args.marks_correct, "marks_wrong": args.marks_wrong,
        "show_source": args.show_source, "allow_similar": args.allow_similar,
        "created": common.now_iso(),
    }
    (folder / "_last_preview.json").write_text(
        json.dumps(record, indent=2), encoding="utf-8")
    return pdf, key


def finalize(conn, home, args, ids, record, buckets_raw):
    rows = []
    for qid in ids:
        r = conn.execute("SELECT * FROM questions WHERE id=?", (qid,)).fetchone()
        if r is None:
            common.die(f"Question {qid} no longer exists. Make a new preview.")
        rows.append(row_dict(r))

    used_ids, used_clusters = used_sets(conn)
    problems = []
    for q in rows:
        if q["id"] in used_ids:
            problems.append(f"id {q['id']} was used in another paper meanwhile")
        if q["status"] != "active":
            problems.append(f"id {q['id']} is now '{q['status']}'")
        if q["answer"] is None:
            problems.append(f"id {q['id']} has no answer")
        if not args.allow_similar and q["cluster_id"] is not None \
                and q["cluster_id"] in used_clusters:
            problems.append(f"id {q['id']} is a near-copy of an already used question")
        if not image_ok(q, home):
            problems.append(f"id {q['id']} needs a diagram that is missing")
    if problems:
        common.die("The preview is out of date:\n  - " + "\n  - ".join(problems) +
                   "\nMake a new preview.")

    seed = record["seed"]
    bucket_of = record.get("bucket_of", {})
    for q in rows:
        q["bucket"] = bucket_of.get(str(q["id"]), "")

    backup = common.backup_db(home, "before_paper")
    folder = home / "papers"
    folder.mkdir(exist_ok=True)
    created_files = []
    conn.execute("BEGIN IMMEDIATE")
    try:
        cur = conn.execute(
            "INSERT INTO papers (title, created_at, chapters, mode, question_count, params) "
            "VALUES (?,?,?,?,?,?)",
            ("(pending)", common.now_iso(), "; ".join(buckets_raw), record["mode"],
             len(rows), json.dumps({k: v for k, v in record.items() if k != "ids"})))
        paper_id = cur.lastrowid
        title = args.title or record.get("title") or f"Practice Paper {paper_id}"
        qs = numbered(rows)
        meta = make_meta(args, rows, title)
        slug = common.slugify(title)
        base = f"Paper_{paper_id:03d}_{slug}_{meta['date'].replace('-', '')}"
        folder = folder / base          # one dedicated folder per final paper
        folder.mkdir(parents=True, exist_ok=True)
        pdf = folder / f"{base}.pdf"
        key = folder / f"{base}_AnswerKey.pdf"
        record_json = folder / f"{base}.json"
        created_files = [pdf, key, record_json]
        paper_pdf.build_question_paper(pdf, meta, qs, home, record.get("show_source", False))
        paper_pdf.build_answer_key(key, meta, qs, home)
        record_json.write_text(json.dumps({
            "paper_id": paper_id, "title": title, "created": common.now_iso(),
            "questions": [{"no": q["no"], "id": q["id"], "exam": q["exam"],
                           "year": q["year"], "q_no": q["q_no"], "subject": q["subject"],
                           "chapter": q["chapter"], "answer": q["answer"]} for q in qs],
        }, indent=2), encoding="utf-8")
        for q in qs:
            conn.execute(
                "INSERT INTO used (question_id, paper_id, position, used_at) VALUES (?,?,?,?)",
                (q["id"], paper_id, q["no"], common.now_iso()))
        conn.execute("UPDATE papers SET title=?, pdf_path=?, key_path=? WHERE id=?",
                     (title, f"papers/{base}/{pdf.name}",
                      f"papers/{base}/{key.name}", paper_id))
        conn.commit()
    except Exception as exc:  # noqa: BLE001
        conn.rollback()
        for f in created_files:
            try:
                f.unlink()
            except OSError:
                pass
        common.die(f"Could not create the paper, nothing was marked as used: {exc}")
    return paper_id, title, pdf, key, qs, backup


def remaining_report(conn, home, buckets, args, chosen_rows):
    ids = {q["id"] for q in chosen_rows}
    clusters = {q["cluster_id"] for q in chosen_rows if q["cluster_id"] is not None}
    saved = (args.exclude_ids, args.mode, args.years, args.difficulty)
    # report the WHOLE unused pool, whatever filters this paper used
    args.exclude_ids, args.mode, args.years, args.difficulty = [], "random", None, "any"
    pools, _ = build_pools(conn, home, buckets, args)
    args.exclude_ids, args.mode, args.years, args.difficulty = saved
    out = []
    for label, pool in pools.items():
        left = [q for q in pool if q["id"] not in ids and not (
            q["cluster_id"] is not None and q["cluster_id"] in clusters
            and not args.allow_similar)]
        out.append((label, distinct_count(left)))
    return out


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def parse_years(text):
    try:
        return common.parse_range_list(text)
    except ValueError:
        raise argparse.ArgumentTypeError("years must look like 2015-2024 or 2019,2021-2023")


def parse_ids(text):
    try:
        return [int(x) for x in str(text).replace(";", ",").split(",") if x.strip()]
    except ValueError:
        raise argparse.ArgumentTypeError("ids must be numbers separated by commas")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    common.add_home_arg(parser)
    parser.add_argument("--chapter", action="append", default=[],
                        help="chapter or group name; repeat the option for each one")
    parser.add_argument("--chapters", help="several names separated by ';'")
    parser.add_argument("--subject", help="Physics/Chemistry/Biology (to settle names that "
                                          "exist in two subjects)")
    size = parser.add_mutually_exclusive_group()
    size.add_argument("--count", type=int, help="total questions in the paper")
    size.add_argument("--per-chapter", type=int, help="questions per chapter/group")
    parser.add_argument("--mode", choices=["random", "important", "recent"],
                        default="random")
    parser.add_argument("--recent-years", type=int, default=10)
    parser.add_argument("--difficulty", choices=["any", "easy", "medium", "hard", "mixed"],
                        default="any")
    parser.add_argument("--years", type=parse_years, default=None)
    parser.add_argument("--exclude-ids", type=parse_ids, default=[])
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--shuffle", action="store_true",
                        help="mix chapters inside each subject")
    parser.add_argument("--title")
    parser.add_argument("--time-minutes", type=int)
    parser.add_argument("--marks-correct", type=int, default=4)
    parser.add_argument("--marks-wrong", type=int, default=-1)
    parser.add_argument("--show-source", action="store_true",
                        help="print [NEET 2019] under each question")
    parser.add_argument("--allow-short", action="store_true")
    parser.add_argument("--allow-similar", action="store_true",
                        help="allow a question that is a near-copy of an already used one")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--finalize", action="store_true")
    args = parser.parse_args()

    home = common.home_dir(args.home)
    conn = common.connect(home)
    (home / "papers").mkdir(exist_ok=True)

    if args.preview and args.finalize:
        common.die("Use either --preview or --finalize, not both.")
    if args.marks_correct < 1 or args.marks_wrong > 0:
        common.die("--marks-correct must be 1 or more and --marks-wrong 0 or negative.")

    # ---------------- finalize a saved preview ----------------
    if args.finalize:
        path = home / "papers" / "_last_preview.json"
        if not path.exists():
            common.die("No preview found. Make one first with --preview.")
        record = json.loads(path.read_text(encoding="utf-8"))
        args.allow_similar = bool(record.get("allow_similar"))
        args.time_minutes = args.time_minutes or record.get("time_minutes")
        args.marks_correct = record.get("marks_correct", args.marks_correct)
        args.marks_wrong = record.get("marks_wrong", args.marks_wrong)
        record["bucket_of"] = record.get("bucket_of", {})
        paper_id, title, pdf, key, qs, backup = finalize(
            conn, home, args, record["ids"], record, record.get("chapters", []))
        path.unlink(missing_ok=True)
        print(f"PAPER {paper_id} CREATED: {title}")
        print(f"  Question paper : {pdf}")
        print(f"  Answer key     : {key}")
        print(f"  {len(qs)} questions recorded as used - they will never appear again.")
        if backup:
            print(f"  Database backup before this change: {backup.name}")
        return

    # ---------------- choose questions ----------------
    names = list(args.chapter)
    if args.chapters:
        names += [n.strip() for n in args.chapters.split(";") if n.strip()]
    if not names:
        common.die("Tell me which chapters: --chapter \"Laws of Motion\" "
                   "(repeat for each chapter).")
    if not args.count and not args.per_chapter:
        common.die("Tell me how many questions: --count 45  or  --per-chapter 15")

    chapters_home = home if (home / "chapters.json").exists() else None
    buckets, seen_labels = [], set()
    for name in names:
        try:
            pairs = common.resolve_bucket(name, args.subject, chapters_home)
        except ValueError as exc:
            common.die(str(exc))
        label = name.strip()
        if label in seen_labels:
            continue
        seen_labels.add(label)
        buckets.append((label, pairs))
    total = args.count if args.count else args.per_chapter * len(buckets)
    if total < 1 or total > 300:
        common.die("The number of questions must be between 1 and 300.")
    if args.seed is None:
        args.seed = int(hashlib.sha256(common.stamp().encode()).hexdigest()[:6], 16)

    final, warnings, rvg = select_questions(conn, home, buckets, args, total)
    if not final:
        common.die("No eligible questions found for these chapters. Run: "
                   "stats.py chapters  to see what is available.")
    describe(final, warnings, rvg, args.seed, args.mode)
    buckets_raw = [label for label, _ in buckets]

    if args.preview:
        pdf, key = save_preview(home, args, final, buckets_raw)
        record_path = home / "papers" / "_last_preview.json"
        rec = json.loads(record_path.read_text(encoding="utf-8"))
        rec["bucket_of"] = {str(q["id"]): q["bucket"] for q in final}
        record_path.write_text(json.dumps(rec, indent=2), encoding="utf-8")
        print(f"\nPREVIEW ONLY - nothing has been marked as used.")
        print(f"  Preview paper : {pdf}")
        print(f"  Preview key   : {key}")
        print("To create the real paper: make_paper.py --finalize")
        print("To drop a question and get the next best one instead: repeat the same "
              f"command with --seed {args.seed} --exclude-ids <id>")
        return

    # one-go mode: build the real paper right now
    record = {
        "ids": [q["id"] for q in final], "seed": args.seed, "mode": args.mode,
        "title": args.title, "chapters": buckets_raw, "time_minutes": args.time_minutes,
        "marks_correct": args.marks_correct, "marks_wrong": args.marks_wrong,
        "show_source": args.show_source, "allow_similar": args.allow_similar,
        "bucket_of": {str(q["id"]): q["bucket"] for q in final},
    }
    paper_id, title, pdf, key, qs, backup = finalize(conn, home, args, record["ids"],
                                                     record, buckets_raw)
    print(f"\nPAPER {paper_id} CREATED: {title}")
    print(f"  Question paper : {pdf}")
    print(f"  Answer key     : {key}")
    print(f"  {len(qs)} questions recorded as used - they will never appear again.")
    left = remaining_report(conn, home, buckets, args, qs)
    print("\nUnused questions still left:")
    print(common.fmt_table(["Chapter / group", "Left"], left))
    low = [f"{l} ({n})" for l, n in left if n < 10]
    if low:
        print("\nRUNNING LOW (fewer than 10 left): " + ", ".join(low))
    if backup:
        print(f"\nDatabase backup before this change: {backup.name}")


if __name__ == "__main__":
    main()
