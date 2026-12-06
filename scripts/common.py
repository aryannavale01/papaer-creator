"""Shared helpers for the neet-paper-maker skill.

Everything the other scripts need lives here: where the data folder is, the
database layout, text clean-up, chapter-name matching, duplicate clustering and
automatic backups.

Only the Python standard library is needed in this file.
"""

import datetime
import difflib
import json
import os
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

# Windows consoles often default to a legacy encoding; force UTF-8 output so
# chapter names / symbols never crash a script.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # pragma: no cover
        pass

SKILL_DIR = Path(__file__).resolve().parent.parent
REF_DIR = SKILL_DIR / "references"
FONT_DIR = SKILL_DIR / "assets" / "fonts"

SUBJECTS = ["Physics", "Chemistry", "Biology"]
SUBJECT_ALIASES = {
    "physics": "Physics",
    "phy": "Physics",
    "chemistry": "Chemistry",
    "chem": "Chemistry",
    "biology": "Biology",
    "bio": "Biology",
    "botany": "Biology",
    "zoology": "Biology",
}
DIFFICULTIES = ["easy", "medium", "hard"]
STATUSES = ["active", "needs_review", "dropped", "out_of_syllabus"]

# Two questions whose words overlap this much are treated as the same question.
DUP_THRESHOLD = 0.85
MAYBE_THRESHOLD = 0.60


# --------------------------------------------------------------------------
# Small utilities
# --------------------------------------------------------------------------
def die(message, code=1):
    print(f"ERROR: {message}", file=sys.stderr)
    sys.exit(code)


def now_iso():
    return datetime.datetime.now().replace(microsecond=0).isoformat(sep=" ")


def stamp():
    return datetime.datetime.now().strftime("%Y%m%d_%H%M%S")


def slugify(text, max_len=40):
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    text = re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")
    return (text or "paper")[:max_len]


def key_of(text):
    """Loose key for name matching: lower-case letters/digits only."""
    return re.sub(r"[^a-z0-9]+", "", unicodedata.normalize("NFKC", str(text)).lower())


def normalize_text(text):
    text = unicodedata.normalize("NFKC", str(text)).lower()
    return re.sub(r"\s+", " ", text).strip()


def word_set(text):
    return set(re.findall(r"[a-z0-9]+", normalize_text(text)))


def canonical_subject(value):
    if value is None:
        return None
    return SUBJECT_ALIASES.get(str(value).strip().lower())


def parse_range_list(text):
    """'1-3,7' -> [1,2,3,7]"""
    out = []
    for part in str(text).split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return out


# --------------------------------------------------------------------------
# Data folder + database
# --------------------------------------------------------------------------
def add_home_arg(parser):
    parser.add_argument(
        "--home",
        default=None,
        help="Data folder (default: $NEET_HOME or ./neet_data)",
    )


def home_dir(arg=None):
    chosen = arg or os.environ.get("NEET_HOME") or os.path.join(os.getcwd(), "neet_data")
    return Path(chosen).expanduser().resolve()


SUBFOLDERS = ["pdfs", "extracted", "images", "papers", "backups"]


def ensure_home(home):
    home.mkdir(parents=True, exist_ok=True)
    for name in SUBFOLDERS:
        (home / name).mkdir(exist_ok=True)


def db_path(home):
    return home / "questions.db"


SCHEMA = """
CREATE TABLE IF NOT EXISTS questions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    exam          TEXT    NOT NULL DEFAULT 'NEET',
    year          INTEGER NOT NULL,
    paper_code    TEXT    NOT NULL DEFAULT '',
    q_no          INTEGER NOT NULL,
    subject       TEXT    NOT NULL,
    chapter       TEXT    NOT NULL,
    topic         TEXT,
    difficulty    TEXT,
    question_text TEXT    NOT NULL,
    option1       TEXT    NOT NULL,
    option2       TEXT    NOT NULL,
    option3       TEXT    NOT NULL,
    option4       TEXT    NOT NULL,
    answer        INTEGER,
    explanation   TEXT,
    image_path    TEXT,
    needs_image   INTEGER NOT NULL DEFAULT 0,
    status        TEXT    NOT NULL DEFAULT 'active',
    notes         TEXT,
    cluster_id    INTEGER,
    norm_text     TEXT    NOT NULL,
    source_file   TEXT,
    created_at    TEXT    NOT NULL,
    UNIQUE (exam, year, paper_code, q_no),
    CHECK (answer IS NULL OR answer BETWEEN 1 AND 4)
);
CREATE INDEX IF NOT EXISTS idx_q_chapter ON questions (subject, chapter, status);
CREATE INDEX IF NOT EXISTS idx_q_year    ON questions (year);
CREATE INDEX IF NOT EXISTS idx_q_cluster ON questions (cluster_id);

CREATE TABLE IF NOT EXISTS papers (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    title          TEXT    NOT NULL,
    created_at     TEXT    NOT NULL,
    chapters       TEXT,
    mode           TEXT,
    question_count INTEGER NOT NULL,
    params         TEXT,
    pdf_path       TEXT,
    key_path       TEXT
);

-- question_id is the PRIMARY KEY, so the database itself refuses to record the
-- same question as used twice.
CREATE TABLE IF NOT EXISTS used (
    question_id INTEGER PRIMARY KEY REFERENCES questions (id),
    paper_id    INTEGER NOT NULL REFERENCES papers (id),
    position    INTEGER,
    used_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS used_history (
    question_id INTEGER NOT NULL,
    paper_id    INTEGER,
    used_at     TEXT,
    released_at TEXT NOT NULL,
    reason      TEXT
);

CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT
);
"""


def init_db(home):
    ensure_home(home)
    conn = sqlite3.connect(db_path(home), timeout=30)
    conn.executescript(SCHEMA)
    conn.execute(
        "INSERT OR IGNORE INTO meta (key, value) VALUES ('schema_version', '1')"
    )
    conn.commit()
    conn.close()


def connect(home, must_exist=True):
    path = db_path(home)
    if must_exist and not path.exists():
        die(
            f"No database found at {path}. Run: python setup_check.py "
            f"(from the skill's scripts folder) first."
        )
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# --------------------------------------------------------------------------
# Backups
# --------------------------------------------------------------------------
def backup_db(home, reason="manual", keep=40):
    """Copy the database into backups/. Returns the backup path (or None)."""
    src = db_path(home)
    if not src.exists():
        return None
    ensure_home(home)
    unique = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    dest = home / "backups" / f"questions_{unique}_{slugify(reason, 20)}.db"
    source = sqlite3.connect(src)
    target = sqlite3.connect(dest)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()
    files = sorted((home / "backups").glob("questions_*.db"))
    for old in files[:-keep]:
        try:
            old.unlink()
        except OSError:
            pass
    return dest


# --------------------------------------------------------------------------
# Chapters
# --------------------------------------------------------------------------
_CHAPTERS_CACHE = None


def load_chapters(home=None):
    """Chapter list. A copy named chapters.json inside the data folder (if the
    user edited it) wins over the one shipped with the skill."""
    global _CHAPTERS_CACHE
    if _CHAPTERS_CACHE is not None and home is None:
        return _CHAPTERS_CACHE
    path = REF_DIR / "chapters.json"
    if home is not None and (home / "chapters.json").exists():
        path = home / "chapters.json"
    with open(path, encoding="utf-8-sig") as fh:
        data = json.load(fh)
    if home is None:
        _CHAPTERS_CACHE = data
    return data


def resolve_chapter(subject, name, home=None):
    """Return the official chapter name, or None if it is not recognised."""
    chapters = load_chapters(home)["subjects"].get(subject, [])
    wanted = key_of(name)
    for chapter in chapters:
        if key_of(chapter) == wanted:
            return chapter
    return None


def suggest_chapters(subject, name, home=None, n=3):
    chapters = load_chapters(home)["subjects"].get(subject, [])
    return difflib.get_close_matches(name, chapters, n=n, cutoff=0.4)


def resolve_bucket(name, subject_hint=None, home=None):
    """Turn what the user typed into a list of (subject, chapter) pairs.

    Accepts:  a chapter name            "Laws of Motion"
              a group name              "Kinematics", "Organic Chemistry"
              a qualified name          "Physics: Thermodynamics"
    Raises ValueError with a helpful message when it is unknown or ambiguous.
    """
    data = load_chapters(home)
    raw = name.strip()
    hint = canonical_subject(subject_hint) if subject_hint else None
    if ":" in raw:
        left, right = raw.split(":", 1)
        sub = canonical_subject(left.strip())
        if sub:
            hint, raw = sub, right.strip()
    wanted = key_of(raw)
    subjects = [hint] if hint else SUBJECTS
    matches = []  # (subject, [chapters])
    for sub in subjects:
        for chapter in data["subjects"].get(sub, []):
            if key_of(chapter) == wanted:
                matches.append((sub, [chapter]))
        for group, members in data.get("groups", {}).get(sub, {}).items():
            if key_of(group) == wanted:
                matches.append((sub, list(members)))
    if not matches:
        pool = []
        for sub in subjects:
            pool += data["subjects"].get(sub, [])
            pool += list(data.get("groups", {}).get(sub, {}).keys())
        close = difflib.get_close_matches(raw, pool, n=4, cutoff=0.4)
        hint_txt = f" Did you mean: {', '.join(close)}?" if close else ""
        raise ValueError(f"'{name}' is not a known chapter or group.{hint_txt}")
    if len({m[0] for m in matches}) > 1:
        options = ", ".join(f"{s}: {c[0] if len(c) == 1 else '(group)'}" for s, c in matches)
        raise ValueError(
            f"'{name}' exists in more than one subject ({options}). "
            f"Write it as 'Physics: {raw}' or 'Chemistry: {raw}'."
        )
    pairs = []
    for sub, chapters in matches:
        for chapter in chapters:
            if (sub, chapter) not in pairs:
                pairs.append((sub, chapter))
    return pairs


# --------------------------------------------------------------------------
# Duplicate / similar question detection
# --------------------------------------------------------------------------
def question_signature(question_text, options):
    return word_set(question_text + " " + " ".join(options))


def rebuild_clusters(conn, threshold=DUP_THRESHOLD, maybe_threshold=MAYBE_THRESHOLD):
    """Group near-identical questions (within the same subject) under one
    cluster_id. Returns (clusters_made, maybe_pairs).

    maybe_pairs = list of (id_a, id_b, similarity) that are similar but below
    the automatic threshold, for a human to glance at.
    """
    rows = conn.execute(
        "SELECT id, subject, question_text, option1, option2, option3, option4 "
        "FROM questions ORDER BY id"
    ).fetchall()
    parent = {r["id"]: r["id"] for r in rows}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    maybe = []
    by_subject = {}
    for r in rows:
        sig = question_signature(
            r["question_text"], [r["option1"], r["option2"], r["option3"], r["option4"]]
        )
        by_subject.setdefault(r["subject"], []).append((r["id"], sig))

    for items in by_subject.values():
        for i in range(len(items)):
            id_a, sig_a = items[i]
            if not sig_a:
                continue
            for j in range(i + 1, len(items)):
                id_b, sig_b = items[j]
                if not sig_b:
                    continue
                small, large = sorted((len(sig_a), len(sig_b)))
                if small / large < maybe_threshold:  # cheap length pre-check
                    continue
                inter = len(sig_a & sig_b)
                if inter == 0:
                    continue
                sim = inter / len(sig_a | sig_b)
                if sim >= threshold:
                    union(id_a, id_b)
                elif sim >= maybe_threshold:
                    maybe.append((id_a, id_b, round(sim, 2)))

    groups = {}
    for r in rows:
        groups.setdefault(find(r["id"]), []).append(r["id"])
    conn.execute("UPDATE questions SET cluster_id = NULL")
    made = 0
    for root, members in groups.items():
        if len(members) > 1:
            made += 1
            conn.executemany(
                "UPDATE questions SET cluster_id = ? WHERE id = ?",
                [(root, m) for m in members],
            )
    return made, maybe


# --------------------------------------------------------------------------
# Answer helpers
# --------------------------------------------------------------------------
def parse_answer(value):
    """Accept 1-4, '1', '(3)', 'A'-'D' -> int 1..4, or None for empty. Raises
    ValueError for anything else."""
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError(f"bad answer {value!r}")
    if isinstance(value, int):
        if 1 <= value <= 4:
            return value
        raise ValueError(f"answer {value} is not between 1 and 4")
    text = str(value).strip().strip("()[]. ").upper()
    if text == "":
        return None
    if text in {"1", "2", "3", "4"}:
        return int(text)
    if text in {"A", "B", "C", "D"}:
        return "ABCD".index(text) + 1
    raise ValueError(f"cannot understand answer {value!r}")


def fmt_table(headers, rows):
    """Plain-text table for terminal output."""
    rows = [[("" if c is None else str(c)) for c in row] for row in rows]
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))
    line = "  ".join(h.ljust(widths[i]) for i, h in enumerate(headers))
    out = [line, "  ".join("-" * w for w in widths)]
    for row in rows:
        out.append("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)))
    return "\n".join(out)
