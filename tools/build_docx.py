#!/usr/bin/env python3
"""Build printable Word files for The Fun Drawer.

Writes print/letter/*.docx and print/a4/*.docx:
  <category>--<activity>.docx   one activity
  <category>--all.docx          a whole category booklet
  fun-drawer-everything.docx    everything
  starter-12.docx + .pdf        the "Best 12" PRINT ME pack (needs LibreOffice for the PDF)

Rebuild just the Best 12 pack:  python3 tools/build_docx.py --starter

Needs: pandoc, python-docx.   Run:  python3 tools/build_docx.py
Category pictures come from img/png/*.png (make them with: node tools/render_png.js).
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ROW_HEIGHT_RULE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Mm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
CATALOG = json.loads((ROOT / "catalog.json").read_text())

PAPERS = {
    "letter": dict(w=Inches(8.5), h=Inches(11), margin=Inches(0.6)),
    "a4": dict(w=Mm(210), h=Mm(297), margin=Mm(15)),
}
INK = RGBColor(0x1F, 0x2A, 0x44)
BOX_HEIGHT = {"small": 1.6, "": 2.6, "big": 4.6}  # inches

DRAW_BOX = re.compile(r'<div class="draw-box(?: (\w+))?"(?: data-label="([^"]*)")?></div>')
IMG = re.compile(r'<img [^>]*src="([^"]+)"[^>]*data-in="([\d.]+)"[^>]*>')
PAGE_BREAK = '<div class="page-break"></div>'
PANELS = re.compile(r'<div class="panels">\s*((?:<div class="draw-box[^>]*></div>\s*)+)</div>')


# ---------- markdown prep ----------

SC = CATALOG["scales"]


def age_text(n):
    return "11+" if n >= 11 else str(n)


def badges(act):
    """The same badges the web app shows, as plain text."""
    m = act["minutes"]
    bucket = "short" if m <= SC["time"]["short"] else "medium" if m <= SC["time"]["medium"] else "long"
    time = act.get("time") or f"{m} min"
    cleanup = SC["cleanup"][act["cleanup"]] + (f' ({"$" * act["cleanup"]})' if act["cleanup"] else "")
    where = "🏠🌳 In or out" if len(act["where"]) > 1 else SC["where"][act["where"][0]]
    players = "👤👥 Solo or group" if len(act["players"]) > 1 else SC["players"][act["players"][0]]
    lo, hi = act["ages"]
    out = dict(time=f'{SC["timeLabels"][bucket]} · {time}', cleanup=cleanup, noise=SC["noise"][act["noise"]],
               where=where, players=players, ages=f"🎂 Ages {lo}–{age_text(hi)}")
    return {"grownup": "🧑‍🔧 Grown-up help", **out} if act.get("grownup") else out


def facts_line(act):
    return " · ".join(f"**{v}**" if k == "time" else v for k, v in badges(act).items())


def prep(text):
    """Swap web-only HTML for placeholders that post-processing turns into boxes."""
    def panels(m):
        labels = [lbl or "" for _, lbl in DRAW_BOX.findall(m.group(1))]
        return "DRAWGRID::" + "|".join(labels)
    text = PANELS.sub(panels, text)
    text = IMG.sub(lambda m: f"IMAGE::{m.group(1)}::{m.group(2)}", text)
    text = text.replace(PAGE_BREAK, "PAGEBREAK::")
    return DRAW_BOX.sub(lambda m: f"DRAWBOX::{m.group(1) or ''}::{m.group(2) or ''}", text)


def activity_md(cat, act):
    text = (ROOT / "activities" / cat["id"] / f'{act["id"]}.md').read_text()
    first, _, rest = text.partition("\n")
    return f"{first}\n\n{facts_line(act)}\n{rest}"


def category_md(cat):
    rows = "\n".join("| {} {} | {} |".format(a["emoji"], a["name"], " · ".join(badges(a).values()))
                     for a in cat["activities"])
    cover = (f'# {cat["emoji"]} {cat["name"]}\n\n'
             f'IMAGE::img/png/{cat["id"]}.png\n\n'
             f'**{cat["tagline"]}**\n\n{cat["intro"]}\n\n'
             f'## 📂 What\'s inside\n\n| Activity | Badges |\n|---|---|\n{rows}\n')
    return "\n\n".join([cover] + [activity_md(cat, a) for a in cat["activities"]])


def everything_md():
    cover = (f'# 🗄️ {CATALOG["title"]}\n\nPick a thing from the drawer. Find a fun thing to do! 🎉\n\n'
             + "\n".join(f'- {c["emoji"]} **{c["name"]}** — {c["tagline"]}' for c in CATALOG["categories"])
             + "\n\n### 🏷️ Badges\n"
             + f'- ⏱️ **Time:** {SC["timeLabels"]["short"]} ≤{SC["time"]["short"]} min · '
               f'{SC["timeLabels"]["medium"]} ≤{SC["time"]["medium"]} min · {SC["timeLabels"]["long"]} longer\n'
             + f'- 🧽 **Cleanup:** {" · ".join(SC["cleanup"])}\n'
             + f'- 🔊 **Noise:** {" · ".join(SC["noise"])}\n'
             + f'- 📍 **Where:** {" · ".join(SC["where"].values())}\n'
             + f'- 👥 **Players:** {" · ".join(SC["players"].values())}\n'
             + "- 🎂 **Ages:** every activity has a 🎚️ By Age section for ages 6 to 11+\n")
    return "\n\n".join([cover] + [category_md(c) for c in CATALOG["categories"]])


SITE = "adamborecki.github.io/kids"
STARTER_DROP = ("Why It Works", "Cleanup")  # the PRINT ME pack keeps it short; the website has everything


def starter_md():
    st = CATALOG["starter"]
    picks = []
    for pick in st["picks"]:
        c_id, a_id = pick.split("/")
        cat = next(c for c in CATALOG["categories"] if c["id"] == c_id)
        picks.append((cat, next(a for a in cat["activities"] if a["id"] == a_id)))
    def short(a):
        b = badges(a)
        return f'⏱️ {a.get("time") or str(a["minutes"]) + " min"} · {b["players"]} · {b["ages"]}'
    rows = "\n".join(f'| {i} | {a["emoji"]} **{a["name"]}** | {short(a)} | ⬜ |'
                     for i, (_, a) in enumerate(picks, 1))
    cover = (f'# ⭐ {st["title"]}\n\n{st["intro"]}\n\n'
             f'## 📋 The 12\n\n| # | Activity | Quick facts | Tried it |\n|---|---|---|---|\n{rows}\n\n'
             f'🌐 Science facts, grown-up notes and 188 more activities: **{SITE}**\n')
    parts = [cover]
    for i, (cat, act) in enumerate(picks, 1):
        text = activity_md(cat, act)
        text = text.replace(f'# {act["emoji"]} {act["name"]}', f'# {i}. {act["emoji"]} {act["name"]}', 1)
        chunks = re.split(r"(?m)^(?=## )", text)
        parts.append("".join(ch for ch in chunks if not any(ch.startswith(f"## ") and d in ch.split("\n", 1)[0] for d in STARTER_DROP)))
    return "\n\n".join(parts)


def to_pdf(docx_path):
    """Convert with LibreOffice; the PDF lands next to the .docx."""
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(docx_path.parent), str(docx_path)],
                   check=True, capture_output=True)


# ---------- docx helpers ----------

def set_borders(tbl, color="9AA3B2", size=8, style="single"):
    tblPr = tbl._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), style)
        el.set(qn("w:sz"), str(size))
        el.set(qn("w:color"), color)
        borders.append(el)
    for old in tblPr.findall(qn("w:tblBorders")):
        tblPr.remove(old)
    tblPr.append(borders)


def shade(cell, fill="F3EEFF"):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def box_table(doc, para, labels, cols, height):
    rows = (len(labels) + cols - 1) // cols
    tbl = doc.add_table(rows=rows, cols=cols)
    set_borders(tbl, color="B8B0A2", size=12, style="dashed")
    for i, label in enumerate(labels):
        cell = tbl.cell(i // cols, i % cols)
        run = cell.paragraphs[0].add_run(label)
        run.font.size = Pt(11)
        run.font.color.rgb = RGBColor(0x55, 0x60, 0x7A)
        run.bold = True
    for row in tbl.rows:
        row.height = Inches(height)
        row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
        no_split = OxmlElement("w:cantSplit")  # never cut a drawing box across two pages
        row._tr.get_or_add_trPr().append(no_split)
    para._p.addprevious(tbl._tbl)
    para._p.getparent().remove(para._p)


def reference_doc(paper, path):
    subprocess.run(["pandoc", "-o", str(path), "--print-default-data-file", "reference.docx"], check=True)
    doc = Document(str(path))
    p = PAPERS[paper]
    for s in doc.sections:
        s.page_width, s.page_height = p["w"], p["h"]
        s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = p["margin"]
    sizes = {"Normal": 12.5, "Body Text": 12.5, "First Paragraph": 12.5, "Compact": 12.5,
             "Title": 28, "Heading 1": 26, "Heading 2": 18, "Heading 3": 14}
    colors = {"Heading 1": INK, "Heading 2": RGBColor(0xE8, 0x61, 0x2B), "Heading 3": RGBColor(0x4B, 0x3F, 0xB8)}
    for name, size in sizes.items():
        try:
            st = doc.styles[name]
        except KeyError:
            continue
        st.font.name = "Arial"
        st.font.size = Pt(size)
        st.font.color.rgb = colors.get(name, INK)
        rpr = st.element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = OxmlElement("w:rFonts")
            rpr.append(rfonts)
        for attr in ("w:ascii", "w:hAnsi", "w:cs"):
            rfonts.set(qn(attr), "Arial")
        for a in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme"):
            rfonts.attrib.pop(qn(a), None)
        if name.startswith("Heading"):
            st.font.bold = True
            st.paragraph_format.space_before = Pt(14 if name != "Heading 3" else 10)
            st.paragraph_format.space_after = Pt(4)
    doc.save(str(path))


COLUMN_PCTS = {  # tables whose columns shouldn't be split evenly, keyed by header row
    ("Activity", "Badges"): [30, 70],
    ("#", "Activity", "Quick facts", "Tried it"): [6, 38, 44, 12],
}


def full_width(tbl, pcts=None):
    """Stretch a table across the page (worksheets get more writing room)."""
    tblPr = tbl._tbl.tblPr
    for old in tblPr.findall(qn("w:tblW")):
        tblPr.remove(old)
    w = OxmlElement("w:tblW")
    w.set(qn("w:type"), "pct")
    w.set(qn("w:w"), "5000")  # 5000 = 100%
    tblPr.append(w)
    grid = tbl._tbl.tblGrid
    cols = grid.findall(qn("w:gridCol"))
    if cols:
        page = 10000  # twentieths of a point; only the ratio matters with pct width
        widths = [page // len(cols)] * len(cols)
        if pcts and len(pcts) == len(cols):
            widths = [page * pct // 100 for pct in pcts]
        for col, wd in zip(cols, widths):
            col.set(qn("w:w"), str(wd))
        for row in tbl.rows:
            for cell, wd in zip(row.cells, widths):
                tcPr = cell._tc.get_or_add_tcPr()
                for old in tcPr.findall(qn("w:tcW")):
                    tcPr.remove(old)
                tcW = OxmlElement("w:tcW")
                tcW.set(qn("w:type"), "pct")
                tcW.set(qn("w:w"), str(5000 * wd // page))
                tcPr.insert(0, tcW)


def finish(path, printable_break=True):
    doc = Document(str(path))
    for tbl in doc.tables:
        set_borders(tbl)
        for cell in tbl.rows[0].cells:
            shade(cell)
        header = [c.text.strip() for c in tbl.rows[0].cells]
        full_width(tbl, COLUMN_PCTS.get(tuple(header)))
    first_h1 = True
    break_next = False
    for para in list(doc.paragraphs):
        text = para.text.strip()
        style = para.style.name if para.style is not None else ""
        if text == "PAGEBREAK::":
            # Break before the *next* paragraph instead, so a full page never spills into a blank one.
            para._p.getparent().remove(para._p)
            break_next = True
            continue
        if break_next:
            para.paragraph_format.page_break_before = True
            break_next = False
        if style == "Heading 1":
            if not first_h1:
                para.paragraph_format.page_break_before = True
            first_h1 = False
        elif style == "Heading 2" and "Printable" in text and printable_break:
            para.paragraph_format.page_break_before = True
        elif text.startswith("DRAWBOX::"):
            _, size, label = text.split("::", 2)
            box_table(doc, para, [label], 1, BOX_HEIGHT.get(size, 2.6))
        elif text.startswith("DRAWGRID::"):
            box_table(doc, para, text.split("::", 1)[1].split("|"), 2, 3.9)
        elif text.startswith("IMAGE::"):
            _, src, *size = text.split("::")
            img = ROOT / src
            for r in list(para.runs):
                r._r.getparent().remove(r._r)
            if img.exists():
                para.alignment = 1  # centered
                para.paragraph_format.keep_together = True
                para.add_run().add_picture(str(img), width=Inches(float(size[0]) if size else 2.4))

    doc.save(str(path))


def build(md_text, out, ref, printable_break=True):
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
        f.write(prep(md_text))
    subprocess.run(["pandoc", f.name, "-f", "gfm+hard_line_breaks", "-t", "docx",
                    "--reference-doc", str(ref), "-o", str(out)], check=True)
    Path(f.name).unlink()
    finish(out, printable_break)


def main(starter_only=False):
    with tempfile.TemporaryDirectory() as tmp:
        for paper in PAPERS:
            ref = Path(tmp) / f"ref-{paper}.docx"
            reference_doc(paper, ref)
            outdir = ROOT / "print" / paper
            if "starter" in CATALOG:
                build(starter_md(), outdir / "starter-12.docx", ref, printable_break=False)
                to_pdf(outdir / "starter-12.docx")
            if starter_only:
                print(f"✅ {paper}: starter-12.docx + .pdf")
                continue
            for cat in CATALOG["categories"]:
                for act in cat["activities"]:
                    build(activity_md(cat, act), outdir / f'{cat["id"]}--{act["id"]}.docx', ref)
                build(category_md(cat), outdir / f'{cat["id"]}--all.docx', ref)
            build(everything_md(), outdir / "fun-drawer-everything.docx", ref)
            print(f"✅ {paper}: {len(list(outdir.glob('*.docx')))} files")


if __name__ == "__main__":
    main(starter_only="--starter" in sys.argv)
