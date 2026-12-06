#!/usr/bin/env python3
"""Tools for looking inside the old question-paper PDFs.

  check  FILE_OR_FOLDER          is each PDF real text, scanned, garbled or Hindi-heavy?
  text   FILE [--pages 1-5]      write the text of a PDF to extracted/<name>.txt
  render FILE --pages 3-5        turn pages into PNG pictures (so Claude can look at them)
  crop   FILE --page 12 --box x0 y0 x1 y1 --out images/x.png
                                 cut a diagram out of a page. The box is given as
                                 FRACTIONS of the page (0 = left/top, 1 = right/bottom).
"""

import argparse
import re
import sys
from pathlib import Path

import common

try:
    import pymupdf  # new name
except ImportError:  # pragma: no cover
    try:
        import fitz as pymupdf  # old name
    except ImportError:
        common.die("PyMuPDF is not installed. Run:  pip install pymupdf")

MIN_TEXT_CHARS = 150  # a page with fewer characters than this is "not text"
PUA = re.compile("[\ue000-\uf8ff\ufffd]")
DEVANAGARI = re.compile("[\u0900-\u097f]")


def page_numbers(spec, total):
    if not spec:
        return list(range(1, total + 1))
    pages = common.parse_range_list(spec)
    bad = [p for p in pages if p < 1 or p > total]
    if bad:
        common.die(f"Page(s) {bad} are outside this PDF (it has {total} pages).")
    return pages


def classify(path):
    doc = pymupdf.open(path)
    total = doc.page_count
    text_pages = 0
    picture_pages = 0
    total_chars = 0
    garbled_chars = 0
    devanagari_chars = 0
    letters = 0
    for page in doc:
        text = page.get_text()
        n = len(text.strip())
        total_chars += n
        if n >= MIN_TEXT_CHARS:
            text_pages += 1
        if page.get_images():
            picture_pages += 1
        garbled_chars += len(PUA.findall(text)) + text.count("(cid:")
        devanagari_chars += len(DEVANAGARI.findall(text))
        letters += sum(1 for ch in text if ch.isalpha())
    doc.close()
    return {
        "pages": total,
        "text_pages": text_pages,
        "picture_pages": picture_pages,
        "chars": total_chars,
        "garbled_pct": (100 * garbled_chars / total_chars) if total_chars else 0,
        "devanagari_pct": (100 * devanagari_chars / letters) if letters else 0,
    }


def verdict(info):
    if info["pages"] == 0:
        return "EMPTY", "The PDF has no pages."
    share = info["text_pages"] / info["pages"]
    if share <= 0.2:
        return (
            "SCANNED",
            "Pages are pictures, there is no selectable text. Read it by rendering pages "
            "to images (render command) and looking at them. Slower; double-check numbers.",
        )
    if info["garbled_pct"] > 3:
        return (
            "GARBLED",
            "Text exists but many characters are broken (usually an old Hindi/maths font). "
            "Do NOT trust the text; render pages to images and read them visually, "
            "or use the English-medium PDF.",
        )
    if share < 0.9:
        return (
            "MIXED",
            "Some pages are text, some are pictures. Use text for the text pages and "
            "render the picture pages to images.",
        )
    if info["devanagari_pct"] > 10:
        return (
            "TEXT_BILINGUAL",
            "Good text, but lots of Hindi. Only the English questions should be stored. "
            "Prefer an English-only PDF if you have one.",
        )
    return "TEXT_OK", "Real text. Safe to read the text directly (best quality)."


def cmd_check(args):
    target = Path(args.path).expanduser()
    files = sorted(target.glob("*.pdf")) if target.is_dir() else [target]
    files = [f for f in files if f.suffix.lower() == ".pdf"]
    if not files:
        common.die(f"No PDF files found at {target}")
    print(f"{'FILE':<42} {'PAGES':>5} {'TEXT':>5}  VERDICT")
    for f in files:
        try:
            info = classify(f)
        except Exception as exc:  # noqa: BLE001
            print(f"{f.name[:42]:<42} {'-':>5} {'-':>5}  UNREADABLE ({exc})")
            continue
        label, advice = verdict(info)
        print(f"{f.name[:42]:<42} {info['pages']:>5} {info['text_pages']:>5}  {label}")
        print(f"    -> {advice}")


def cmd_text(args):
    path = Path(args.file).expanduser()
    home = common.home_dir(args.home)
    common.ensure_home(home)
    doc = pymupdf.open(path)
    pages = page_numbers(args.pages, doc.page_count)
    out_path = Path(args.out) if args.out else home / "extracted" / f"{path.stem}.txt"
    chunks = []
    for number in pages:
        text = doc[number - 1].get_text("text", sort=True)
        chunks.append(f"\n=== PAGE {number} ===\n{text}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("".join(chunks), encoding="utf-8")
    print(f"Wrote text of {len(pages)} page(s) to: {out_path}")
    print(f"Characters: {sum(len(c) for c in chunks)}")


def cmd_render(args):
    path = Path(args.file).expanduser()
    home = common.home_dir(args.home)
    common.ensure_home(home)
    doc = pymupdf.open(path)
    pages = page_numbers(args.pages, doc.page_count)
    out_dir = Path(args.out_dir) if args.out_dir else home / "extracted" / "pages"
    out_dir.mkdir(parents=True, exist_ok=True)
    zoom = args.dpi / 72.0
    for number in pages:
        pix = doc[number - 1].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
        target = out_dir / f"{path.stem}_p{number:03d}.png"
        pix.save(target)
        print(f"Page {number} -> {target}  ({pix.width}x{pix.height})")


def cmd_crop(args):
    path = Path(args.file).expanduser()
    doc = pymupdf.open(path)
    if args.page < 1 or args.page > doc.page_count:
        common.die(f"Page {args.page} is outside this PDF ({doc.page_count} pages).")
    x0, y0, x1, y1 = args.box
    if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
        common.die("--box must be four numbers between 0 and 1 with x0<x1 and y0<y1.")
    page = doc[args.page - 1]
    rect = page.rect
    clip = pymupdf.Rect(
        rect.x0 + x0 * rect.width,
        rect.y0 + y0 * rect.height,
        rect.x0 + x1 * rect.width,
        rect.y0 + y1 * rect.height,
    )
    zoom = args.dpi / 72.0
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=clip)
    out = Path(args.out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    pix.save(out)
    print(f"Saved diagram to {out} ({pix.width}x{pix.height}). Open it and check it "
          f"shows the whole figure and nothing else.")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    common.add_home_arg(parser)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("check")
    p.add_argument("path")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("text")
    p.add_argument("file")
    p.add_argument("--pages", help="e.g. 1-5 or 2,4,7")
    p.add_argument("--out")
    p.set_defaults(func=cmd_text)

    p = sub.add_parser("render")
    p.add_argument("file")
    p.add_argument("--pages", help="e.g. 3-5")
    p.add_argument("--dpi", type=int, default=110)
    p.add_argument("--out-dir")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser("crop")
    p.add_argument("file")
    p.add_argument("--page", type=int, required=True)
    p.add_argument("--box", type=float, nargs=4, required=True,
                   metavar=("X0", "Y0", "X1", "Y1"))
    p.add_argument("--out", required=True)
    p.add_argument("--dpi", type=int, default=200)
    p.set_defaults(func=cmd_crop)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
