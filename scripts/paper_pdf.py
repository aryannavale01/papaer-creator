"""Builds the printable PDFs (question paper + answer key) with ReportLab.

Used by make_paper.py; not run directly.

Text markup used inside stored questions:
    ^{2}  -> superscript   (m/s^{2})
    _{2}  -> subscript     (H_{2}O)
Everything else is printed exactly as stored.
"""

import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

import common

_FONTS_READY = False
BASE = "DejaVu"


def register_fonts():
    global _FONTS_READY
    if _FONTS_READY:
        return
    pairs = {
        BASE: "DejaVuSans.ttf",
        BASE + "-Bold": "DejaVuSans-Bold.ttf",
        BASE + "-Italic": "DejaVuSans-Oblique.ttf",
    }
    for name, filename in pairs.items():
        path = common.FONT_DIR / filename
        if not path.exists():
            common.die(f"Font file missing: {path}")
        pdfmetrics.registerFont(TTFont(name, str(path)))
    pdfmetrics.registerFontFamily(
        BASE, normal=BASE, bold=BASE + "-Bold", italic=BASE + "-Italic",
        boldItalic=BASE + "-Bold")
    _FONTS_READY = True


def to_markup(text):
    """Escape for ReportLab, then turn ^{..} / _{..} and newlines into tags."""
    t = str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    t = re.sub(r"\^\{([^{}]*)\}", r"<super>\1</super>", t)
    t = re.sub(r"_\{([^{}]*)\}", r"<sub>\1</sub>", t)
    return t.replace("\n", "<br/>")


def styles():
    register_fonts()
    s = {}
    s["title"] = ParagraphStyle("title", fontName=BASE + "-Bold", fontSize=16,
                                leading=20, alignment=TA_CENTER, spaceAfter=4)
    s["sub"] = ParagraphStyle("sub", fontName=BASE, fontSize=9.5, leading=13,
                              alignment=TA_CENTER, textColor=colors.HexColor("#333333"))
    s["h"] = ParagraphStyle("h", fontName=BASE + "-Bold", fontSize=12, leading=16,
                            spaceBefore=10, spaceAfter=6)
    s["small"] = ParagraphStyle("small", fontName=BASE, fontSize=8.5, leading=11.5,
                                textColor=colors.HexColor("#444444"))
    s["q"] = ParagraphStyle("q", fontName=BASE, fontSize=10, leading=15,
                            leftIndent=24, firstLineIndent=-24, spaceBefore=7)
    s["opt"] = ParagraphStyle("opt", fontName=BASE, fontSize=10, leading=15,
                              leftIndent=44, firstLineIndent=-20)
    s["cell"] = ParagraphStyle("cell", fontName=BASE, fontSize=9.5, leading=12.5)
    s["src"] = ParagraphStyle("src", fontName=BASE + "-Italic", fontSize=7.5, leading=10,
                              textColor=colors.HexColor("#777777"), leftIndent=24)
    return s


def _image_flowable(rel_path, home, max_w=9 * cm, max_h=6 * cm):
    path = Path(rel_path)
    if not path.is_absolute():
        path = home / rel_path
    if not path.exists():
        return None
    iw, ih = ImageReader(str(path)).getSize()
    scale = min(max_w / iw, max_h / ih)
    img = Image(str(path), width=iw * scale, height=ih * scale)
    img.hAlign = "LEFT"
    return img


def _footer(title):
    def draw(canvas, doc):
        canvas.saveState()
        canvas.setFont(BASE, 8)
        canvas.setFillColor(colors.HexColor("#666666"))
        canvas.drawString(2 * cm, 1.2 * cm, title[:90])
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {doc.page}")
        canvas.restoreState()
    return draw


def build_question_paper(path, meta, questions, home, show_source=False):
    st = styles()
    story = [Paragraph(to_markup(meta["title"]), st["title"])]
    subline = (f"Time: {meta['time_minutes']} minutes &nbsp;|&nbsp; "
               f"Questions: {len(questions)} &nbsp;|&nbsp; "
               f"Maximum marks: {len(questions) * meta['marks_correct']}")
    story.append(Paragraph(subline, st["sub"]))
    story.append(Paragraph(
        f"Each question has four options and only one is correct. "
        f"Correct answer: +{meta['marks_correct']} marks &nbsp;|&nbsp; "
        f"Wrong answer: {meta['marks_wrong']:+d} mark &nbsp;|&nbsp; Unattempted: 0",
        st["sub"]))
    story.append(Spacer(1, 6))
    line = Table([[""]], colWidths=[A4[0] - 4 * cm], rowHeights=[2])
    line.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.8, colors.black)]))
    story.append(line)

    subjects_present = []
    for q in questions:
        if q["subject"] not in subjects_present:
            subjects_present.append(q["subject"])
    multi = len(subjects_present) > 1

    current = None
    for q in questions:
        if multi and q["subject"] != current:
            current = q["subject"]
            story.append(Paragraph(current.upper(), st["h"]))
        block = []
        opts = q["options"]
        # Cropped questions carry the whole original question (including all
        # four options) inside the image. Their stored options are only A/B/C/D
        # placeholders, so never print those placeholders in the paper.
        cropped = bool(q.get("image_path")) and len(opts) == 4 and all(
            re.fullmatch(r"[A-Da-d]", str(o).strip() or "") for o in opts)
        if cropped:
            block.append(Paragraph(
                f"<b>{q['no']}.</b>&nbsp;&nbsp;Question and options are shown "
                f"in the original paper image below.", st["q"]))
        else:
            block.append(Paragraph(
                f"<b>{q['no']}.</b>&nbsp;&nbsp;{to_markup(q['question_text'])}", st["q"]))
        if q.get("image_path"):
            img = _image_flowable(q["image_path"], home)
            if img is not None:
                block.append(Spacer(1, 3))
                row = Table([[img]], colWidths=[A4[0] - 4 * cm - 24])
                row.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 24)]))
                block.append(row)
        if cropped:
            if show_source:
                block.append(Paragraph(f"[{q['exam']} {q['year']}]", st["src"]))
            story.append(KeepTogether(block))
            continue
        if max(len(o) for o in opts) <= 26 and "\n" not in "".join(opts):
            cells = [[Paragraph(f"({i + 1}) {to_markup(opts[i])}", st["cell"])
                      for i in (0, 1)],
                     [Paragraph(f"({i + 1}) {to_markup(opts[i])}", st["cell"])
                      for i in (2, 3)]]
            table = Table(cells, colWidths=[(A4[0] - 4 * cm - 24) / 2] * 2)
            table.setStyle(TableStyle([
                ("LEFTPADDING", (0, 0), (0, -1), 24), ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
            block.append(Spacer(1, 2))
            block.append(table)
        else:
            for i, o in enumerate(opts, start=1):
                block.append(Paragraph(f"({i})&nbsp;&nbsp;{to_markup(o)}", st["opt"]))
        if show_source:
            block.append(Paragraph(f"[{q['exam']} {q['year']}]", st["src"]))
        story.append(KeepTogether(block))

    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=1.8 * cm, bottomMargin=2 * cm, title=meta["title"],
                            author="neet-paper-maker")
    footer = _footer(meta["title"])
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def build_answer_key(path, meta, questions, home):
    st = styles()
    story = [Paragraph(to_markup(meta["title"]) + " - Answer Key", st["title"])]
    story.append(Paragraph(f"{len(questions)} questions &nbsp;|&nbsp; {meta['date']}",
                           st["sub"]))
    story.append(Spacer(1, 8))

    head = ["Q.No", "Ans", "Subject", "Chapter", "Source"]
    rows = [head]
    for q in questions:
        rows.append([
            str(q["no"]), f"({q['answer']})", q["subject"],
            Paragraph(to_markup(q["chapter"]), st["cell"]),
            f"{q['exam']} {q['year']} Q{q['q_no']}",
        ])
    table = Table(rows, repeatRows=1,
                  colWidths=[1.4 * cm, 1.4 * cm, 2.6 * cm, 8.2 * cm, 3.4 * cm])
    style = [
        ("FONTNAME", (0, 0), (-1, -1), BASE), ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("FONTNAME", (0, 0), (-1, 0), BASE + "-Bold"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8E8E8")),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#BBBBBB")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("FONTNAME", (1, 1), (1, -1), BASE + "-Bold"),
    ]
    for i in range(1, len(rows)):
        if i % 2 == 0:
            style.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#F7F7F7")))
    table.setStyle(TableStyle(style))
    story.append(table)

    # chapter-wise summary
    story.append(Paragraph("Chapter-wise summary", st["h"]))
    counts = {}
    for q in questions:
        counts[(q["subject"], q["chapter"])] = counts.get((q["subject"], q["chapter"]), 0) + 1
    srows = [["Subject", "Chapter", "Questions"]] + [
        [s, Paragraph(to_markup(c), st["cell"]), str(n)] for (s, c), n in sorted(counts.items())]
    stable = Table(srows, repeatRows=1, colWidths=[3 * cm, 10 * cm, 3 * cm])
    stable.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), BASE), ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("FONTNAME", (0, 0), (-1, 0), BASE + "-Bold"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8E8E8")),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#BBBBBB")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(stable)

    explained = [q for q in questions if q.get("explanation")]
    if explained:
        story.append(PageBreak())
        story.append(Paragraph("Solutions / explanations", st["h"]))
        for q in explained:
            story.append(KeepTogether([
                Paragraph(f"<b>{q['no']}.</b> Answer ({q['answer']})", st["q"]),
                Paragraph(to_markup(q["explanation"]), st["opt"]),
            ]))

    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=1.8 * cm, bottomMargin=2 * cm,
                            title=meta["title"] + " - Answer Key", author="neet-paper-maker")
    footer = _footer(meta["title"] + " - Answer Key")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
