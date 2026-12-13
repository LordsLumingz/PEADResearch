"""Build the full thesis (Front Matter, BAB I-V, DAFTAR PUSTAKA, Appendix A) as one Word document.

Sources (all in Drafts/):
  BAB_I_III.md               cover, abstracts, list pages, glossary, Chapters I-III ('---' separates blocks)
  BAB_IV.md, BAB_V.md        Chapters IV-V
  DAFTAR_PUSTAKA_MERGED.md   33 APA 7th references
  APPENDIX_AND_REFERENCES.md only the part from '# APPENDIX A' onward is used

Layout follows the proposal PDF: A4, margins top 4 / left 4 / bottom 3 / right 3 cm,
Times New Roman 12 pt, 1.5 line spacing. Cover has no page number, front matter uses
roman numerals, BAB I restarts at arabic 1. DAFTAR ISI / TABEL / GAMBAR are Word TOC
fields (TC fields for tables and figures); finalize_word.ps1 updates them through Word
and exports the PDF.

Usage:  python Drafts/build_full_thesis.py            (DOCX + Word finalize + PDF)
        python Drafts/build_full_thesis.py --no-word  (DOCX only, fields not updated)
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

DRAFTS = Path(__file__).resolve().parent
OUT_DOCX = DRAFTS / "Full_Thesis_PEAD_LQ45.docx"
OUT_PDF = DRAFTS / "Full_Thesis_PEAD_LQ45.pdf"

FONT = "Times New Roman"
BLACK = RGBColor(0, 0, 0)
PAGE_W, PAGE_H = Cm(21.0), Cm(29.7)
MARGIN_TOP, MARGIN_LEFT, MARGIN_BOTTOM, MARGIN_RIGHT = Cm(4), Cm(4), Cm(3), Cm(3)
TEXT_W = PAGE_W - MARGIN_LEFT - MARGIN_RIGHT
FIG_W = Cm(14)
INDENT = Cm(1.27)

CAPTION_RE = re.compile(r"^\*\*(Table|Figure) ([0-9A]+\.[0-9]+)\.")
LIST_RE = re.compile(r"^(?:\d+|[a-z])\.\s+")
BULLET_RE = re.compile(r"^-\s+")
EQ_RE = re.compile(r'^<div class="equation" data-no="(\d+)">(.*)</div>$')
IMG_RE = re.compile(r"^!\[([^\]]*)\]\(([^)]+)\)$")


# --------------------------------------------------------------------------- low-level helpers
def set_font(run_or_style, size=None, bold=None, italic=None, name=FONT):
    f = run_or_style.font
    f.name = name
    if size is not None:
        f.size = size
    if bold is not None:
        f.bold = bold
    if italic is not None:
        f.italic = italic
    f.color.rgb = BLACK
    el = run_or_style.element if hasattr(run_or_style, "element") else run_or_style._element
    rPr = el.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rFonts.get(qn(attr)) is not None:
            del rFonts.attrib[qn(attr)]
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rFonts.set(qn(attr), name)


def add_field(paragraph, instr: str, placeholder: str = "", hidden: bool = False):
    def _run():
        r = paragraph.add_run()
        set_font(r, size=Pt(12))
        if hidden:
            r.font.hidden = True
        return r

    r = _run()
    fc = OxmlElement("w:fldChar")
    fc.set(qn("w:fldCharType"), "begin")
    r._r.append(fc)
    r = _run()
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f" {instr} "
    r._r.append(it)
    if placeholder:
        r = _run()
        fc = OxmlElement("w:fldChar")
        fc.set(qn("w:fldCharType"), "separate")
        r._r.append(fc)
        r = _run()
        r.text = placeholder
    r = _run()
    fc = OxmlElement("w:fldChar")
    fc.set(qn("w:fldCharType"), "end")
    r._r.append(fc)


def set_cell_borders(cell, top=None, bottom=None):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for side, spec in (("top", top), ("left", None), ("bottom", bottom), ("right", None)):
        el = OxmlElement(f"w:{side}")
        if spec is None:
            el.set(qn("w:val"), "nil")
        else:
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), str(spec))
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), "000000")
        borders.append(el)
    tcPr.append(borders)


def row_flag(row, tag):
    row._tr.get_or_add_trPr().append(OxmlElement(f"w:{tag}"))


def set_page_numbering(section, fmt: str | None, start: int | None):
    sectPr = section._sectPr
    pg = OxmlElement("w:pgNumType")
    if fmt:
        pg.set(qn("w:fmt"), fmt)
    if start is not None:
        pg.set(qn("w:start"), str(start))
    cols = sectPr.find(qn("w:cols"))
    if cols is not None:
        cols.addprevious(pg)
    else:
        sectPr.append(pg)


def strip_md(text: str) -> str:
    text = text.replace(r"\*", "\x00")
    text = re.sub(r"</?su[bp]>", "", text)
    text = text.replace("**", "").replace("`", "")
    text = re.sub(r"(?<!\w)\*([^*]+)\*", r"\1", text)
    return text.replace("\x00", "*").strip()


TOKEN_RE = re.compile(r"(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`|<sub>[^<]+</sub>|<sup>[^<]+</sup>)")


def add_inline(p, text: str, size=Pt(12), bold=False, italic=False):
    """Render a markdown inline string (bold, italic, code, sub/sup, '\\n' line breaks)."""
    text = text.replace(r"\*", "\x00")
    for li, line in enumerate(text.split("\n")):
        if li:
            p.add_run().add_break(WD_BREAK.LINE)
        for part in TOKEN_RE.split(line):
            if not part:
                continue
            b, it, name, sz, sub, sup, val = bold, italic, FONT, size, False, False, part
            if part.startswith("**") and part.endswith("**") and len(part) > 4:
                val, b = part[2:-2], True
            elif part.startswith("*") and part.endswith("*") and len(part) > 2:
                val, it = part[1:-1], True
            elif part.startswith("`") and part.endswith("`"):
                val, name, sz = part[1:-1], "Consolas", Pt(size.pt - 1.5)
            elif part.startswith("<sub>"):
                val, sub = part[5:-6], True
            elif part.startswith("<sup>"):
                val, sup = part[5:-6], True
            r = p.add_run(val.replace("\x00", "*"))
            set_font(r, size=sz, bold=b, italic=it, name=name)
            if sub:
                r.font.subscript = True
            if sup:
                r.font.superscript = True


# --------------------------------------------------------------------------- document builder
class ThesisBuilder:
    def __init__(self):
        self.doc = Document()
        self._setup_styles()
        sec = self.doc.sections[0]
        self._setup_section(sec)
        self._first_heading_in_section = True

    # styles / sections ---------------------------------------------------
    def _setup_styles(self):
        st = self.doc.styles
        normal = st["Normal"]
        set_font(normal, size=Pt(12))
        pf = normal.paragraph_format
        pf.line_spacing = 1.5
        pf.space_before = Pt(0)
        pf.space_after = Pt(6)

        for name, size, align, before, after in (
            ("Heading 1", Pt(14), WD_ALIGN_PARAGRAPH.CENTER, Pt(0), Pt(18)),
            ("Heading 2", Pt(12), WD_ALIGN_PARAGRAPH.LEFT, Pt(12), Pt(6)),
            ("Heading 3", Pt(12), WD_ALIGN_PARAGRAPH.LEFT, Pt(10), Pt(4)),
        ):
            s = st[name]
            set_font(s, size=size, bold=True, italic=False)
            s.paragraph_format.alignment = align
            s.paragraph_format.space_before = before
            s.paragraph_format.space_after = after
            s.paragraph_format.line_spacing = 1.5
            s.paragraph_format.keep_with_next = True
            s.paragraph_format.first_line_indent = Cm(0)

        for name in ("List Bullet",):
            set_font(st[name], size=Pt(12))

        def para_style(name, size, align, bold=False, italic=False, spacing=1.0, before=0, after=0):
            s = st.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            s.base_style = normal
            set_font(s, size=size, bold=bold, italic=italic)
            s.paragraph_format.alignment = align
            s.paragraph_format.line_spacing = spacing
            s.paragraph_format.space_before = Pt(before)
            s.paragraph_format.space_after = Pt(after)
            s.paragraph_format.first_line_indent = Cm(0)
            return s

        cap = para_style("Table Caption", Pt(12), WD_ALIGN_PARAGRAPH.CENTER, bold=True, before=12, after=6)
        cap.paragraph_format.keep_with_next = True
        para_style("Figure Caption", Pt(12), WD_ALIGN_PARAGRAPH.CENTER, bold=True, before=6, after=2)
        para_style("Source Note", Pt(10), WD_ALIGN_PARAGRAPH.LEFT, after=10)
        para_style("Table Text", Pt(10), WD_ALIGN_PARAGRAPH.LEFT, spacing=1.0)
        para_style("Reference", Pt(12), WD_ALIGN_PARAGRAPH.LEFT, after=12)
        para_style("Cover", Pt(12), WD_ALIGN_PARAGRAPH.CENTER, spacing=1.15, after=12)
        para_style("TOC Heading Custom", Pt(14), WD_ALIGN_PARAGRAPH.CENTER, bold=True, spacing=1.5, after=18)

    def _setup_section(self, sec):
        sec.page_width, sec.page_height = PAGE_W, PAGE_H
        sec.top_margin, sec.left_margin = MARGIN_TOP, MARGIN_LEFT
        sec.bottom_margin, sec.right_margin = MARGIN_BOTTOM, MARGIN_RIGHT
        sec.header_distance = Cm(1.5)
        sec.footer_distance = Cm(1.25)

    def new_section(self, fmt: str, start: int, add_page_number: bool, header_text: str | None = None):
        sec = self.doc.add_section(WD_SECTION.NEW_PAGE)
        self._setup_section(sec)
        set_page_numbering(sec, fmt, start)
        if header_text:
            sec.header.is_linked_to_previous = False
            hp = sec.header.paragraphs[0]
            hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            hp.paragraph_format.space_before = Pt(0)
            hp.paragraph_format.space_after = Pt(0)
            hr = hp.add_run(header_text)
            set_font(hr, size=Pt(8))
            hr.font.color.rgb = RGBColor(0x88, 0x88, 0x88)
        if add_page_number:
            sec.footer.is_linked_to_previous = False
            fp = sec.footer.paragraphs[0]
            fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_field(fp, "PAGE", "1")
        self._first_heading_in_section = True
        return sec

    # block renderers ------------------------------------------------------
    def heading(self, text: str, level: int):
        p = self.doc.add_paragraph(style=f"Heading {level}")
        if level == 1:
            p.paragraph_format.page_break_before = not self._first_heading_in_section
            self._first_heading_in_section = False
        add_inline(p, text, size=Pt(14 if level == 1 else 12), bold=True)
        return p

    def paragraph(self, text: str, indent=True, style=None, size=Pt(12), align=WD_ALIGN_PARAGRAPH.JUSTIFY):
        p = self.doc.add_paragraph(style=style)
        if style is None:
            p.alignment = align
            p.paragraph_format.first_line_indent = INDENT if indent else Cm(0)
        add_inline(p, text, size=size)
        return p

    def caption(self, text: str, kind: str):
        style = "Table Caption" if kind == "Table" else "Figure Caption"
        p = self.doc.add_paragraph(style=style)
        inner = text.strip()
        if inner.startswith("**") and inner.endswith("**"):
            inner = inner[2:-2]
        add_inline(p, inner, bold=True)

    def image(self, rel: str, base: Path, width=FIG_W):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.line_spacing = 1.0
        p.add_run().add_picture(str((base / rel).resolve()), width=width)

    def equation(self, no: str, body: str):
        p = self.doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(6)
        tabs = p.paragraph_format.tab_stops
        tabs.add_tab_stop(int(TEXT_W / 2), WD_TAB_ALIGNMENT.CENTER)
        tabs.add_tab_stop(int(TEXT_W), WD_TAB_ALIGNMENT.RIGHT)
        add_inline(p, "\t" + body + f"\t({no})")

    def table(self, header: list[str], aligns_raw: list[str], rows: list[list[str]]):
        ncol = len(header)
        size = Pt(9) if ncol >= 7 else Pt(10)
        aligns = []
        for a in aligns_raw:
            if a.startswith(":") and a.endswith(":"):
                aligns.append(WD_ALIGN_PARAGRAPH.CENTER)
            elif a.endswith(":"):
                aligns.append(WD_ALIGN_PARAGRAPH.RIGHT)
            else:
                aligns.append(WD_ALIGN_PARAGRAPH.LEFT)
        tbl = self.doc.add_table(rows=1 + len(rows), cols=ncol)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = True

        def fill(cell, txt, align, bold):
            p = cell.paragraphs[0]
            p.style = self.doc.styles["Table Text"]
            p.alignment = align
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            add_inline(p, txt, size=size, bold=bold)

        hdr = tbl.rows[0]
        row_flag(hdr, "tblHeader")
        row_flag(hdr, "cantSplit")
        for c, h in enumerate(header):
            set_cell_borders(hdr.cells[c], top=12, bottom=6)
            fill(hdr.cells[c], h, aligns[c] if c < len(aligns) else WD_ALIGN_PARAGRAPH.LEFT, True)
        for r_i, cells in enumerate(rows):
            row = tbl.rows[1 + r_i]
            row_flag(row, "cantSplit")
            last = r_i == len(rows) - 1
            for c in range(ncol):
                set_cell_borders(row.cells[c], top=None, bottom=12 if last else None)
                txt = cells[c] if c < len(cells) else ""
                fill(row.cells[c], txt, aligns[c] if c < len(aligns) else WD_ALIGN_PARAGRAPH.LEFT, False)

    def page_break(self):
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    # markdown walker --------------------------------------------------------
    def render_markdown(self, md: str, base: Path, mode: str = "chapter"):
        """mode: 'chapter' | 'front' (## -> Heading 1) | 'references'."""
        md = re.sub(r"<!--.*?-->", "", md, flags=re.DOTALL)
        lines = md.splitlines()
        i, n = 0, len(lines)
        pending_h1: list[str] = []

        def flush_h1():
            if pending_h1:
                self.heading("\n".join(pending_h1), 1)
                pending_h1.clear()

        while i < n:
            raw = lines[i]
            s = raw.strip()
            if not s:
                i += 1
                continue

            m_h = re.match(r"^(#{1,3})\s+(.*)$", s)
            if m_h:
                lvl = len(m_h.group(1))
                if mode == "front" and lvl == 2:
                    lvl = 1
                if lvl == 1:
                    pending_h1.append(m_h.group(2))
                else:
                    flush_h1()
                    self.heading(m_h.group(2), lvl)
                i += 1
                continue
            flush_h1()

            if s == "---":
                i += 1
                continue

            m_img = IMG_RE.match(s)
            if m_img:
                self.image(m_img.group(2), base)
                i += 1
                continue

            m_eq = EQ_RE.match(s)
            if m_eq:
                self.equation(m_eq.group(1), m_eq.group(2))
                i += 1
                continue

            m_cap = CAPTION_RE.match(s)
            if m_cap:
                self.caption(s, m_cap.group(1))
                i += 1
                continue

            if s.startswith("|") and i + 1 < n and re.match(r"^\|[\s\-:|]+\|$", lines[i + 1].strip()):
                header = [c.strip() for c in s.strip("|").split("|")]
                aligns = [c.strip() for c in lines[i + 1].strip().strip("|").split("|")]
                rows = []
                i += 2
                while i < n and lines[i].strip().startswith("|"):
                    rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                    i += 1
                self.table(header, aligns, rows)
                continue

            if BULLET_RE.match(s):
                while i < n and BULLET_RE.match(lines[i].strip()):
                    p = self.doc.add_paragraph(style="List Bullet")
                    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                    p.paragraph_format.space_after = Pt(4)
                    add_inline(p, BULLET_RE.sub("", lines[i].strip()))
                    i += 1
                continue

            if LIST_RE.match(s):
                while i < n and LIST_RE.match(lines[i].strip()):
                    p = self.doc.add_paragraph()
                    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                    p.paragraph_format.left_indent = Cm(0.75)
                    p.paragraph_format.first_line_indent = Cm(-0.75)
                    p.paragraph_format.space_after = Pt(4)
                    p.paragraph_format.tab_stops.add_tab_stop(Cm(0.75))
                    item = lines[i].strip()
                    m = LIST_RE.match(item)
                    add_inline(p, m.group(0).strip() + "\t" + item[m.end():])
                    i += 1
                continue

            # plain paragraph (merge soft-wrapped lines; two trailing spaces = line break)
            buf = s
            prev_raw = raw
            i += 1
            while i < n:
                nxt_raw = lines[i]
                nxt = nxt_raw.strip()
                if (not nxt or nxt == "---" or nxt.startswith("#") or nxt.startswith("|")
                        or BULLET_RE.match(nxt) or LIST_RE.match(nxt) or IMG_RE.match(nxt)
                        or EQ_RE.match(nxt) or CAPTION_RE.match(nxt)):
                    break
                buf += ("\n" if prev_raw.endswith("  ") else " ") + nxt
                prev_raw = nxt_raw
                i += 1

            if mode == "references":
                p = self.doc.add_paragraph(style="Reference")
                p.paragraph_format.left_indent = INDENT
                p.paragraph_format.first_line_indent = -INDENT
                add_inline(p, buf)
            elif buf.startswith("Source:"):
                self.paragraph(buf, style="Source Note", size=Pt(10))
            elif buf.startswith(r"\*"):
                self.paragraph(buf, indent=False, size=Pt(10), align=WD_ALIGN_PARAGRAPH.JUSTIFY)
            elif (buf.startswith("*") and buf.endswith("*")) or re.match(r"^\*\*(H\d|Keywords|Kata kunci)", buf):
                p = self.paragraph(buf, indent=False)
                if mode == "front":
                    p.paragraph_format.line_spacing = 1.15
            else:
                p = self.paragraph(buf)
                if mode == "front":
                    p.paragraph_format.line_spacing = 1.15
        flush_h1()

    # special blocks ---------------------------------------------------------
    def cover(self, md_block: str, base: Path):
        lines = [l for l in re.sub(r"<!--.*?-->", "", md_block, flags=re.DOTALL).splitlines()]
        paras: list[str] = []
        buf: list[str] = []
        for raw in lines + [""]:
            if not raw.strip():
                if buf:
                    paras.append("".join(buf))
                    buf = []
                continue
            buf.append(raw.strip() + ("\n" if raw.endswith("  ") else " "))
        for txt in paras:
            txt = txt.strip()
            m_img = IMG_RE.match(txt)
            if m_img:
                p = self.doc.add_paragraph(style="Cover")
                p.paragraph_format.space_before = Pt(18)
                p.paragraph_format.space_after = Pt(24)
                p.add_run().add_picture(str((base / m_img.group(2)).resolve()), width=Cm(4.5))
                continue
            p = self.doc.add_paragraph(style="Cover")
            if txt.startswith("# "):
                add_inline(p, txt[2:], size=Pt(14), bold=True)
                p.paragraph_format.space_after = Pt(18)
            else:
                add_inline(p, txt, size=Pt(13) if txt.startswith("**THE EFFECT") else Pt(12))

    def toc_page(self, title: str, instr: str, as_heading: bool):
        if as_heading:
            self.heading(title, 1)
        else:
            p = self.doc.add_paragraph(style="TOC Heading Custom")
            p.paragraph_format.page_break_before = not self._first_heading_in_section
            self._first_heading_in_section = False
            add_inline(p, title, size=Pt(14), bold=True)
        p = self.doc.add_paragraph()
        add_field(p, instr, "Right-click and select Update Field to build this list.")


def split_blocks(md: str) -> list[str]:
    blocks, cur = [], []
    for line in md.splitlines():
        if line.strip() == "---":
            blocks.append("\n".join(cur))
            cur = []
        else:
            cur.append(line)
    blocks.append("\n".join(cur))
    return [b for b in blocks if b.strip()]


def first_heading(block: str) -> str:
    for line in block.splitlines():
        m = re.match(r"^#{1,3}\s+(.*)$", line.strip())
        if m:
            return m.group(1).strip()
    return ""


def build_docx() -> Path:
    tb = ThesisBuilder()
    blocks = split_blocks((DRAFTS / "BAB_I_III.md").read_text(encoding="utf-8"))

    # 1. Cover (section 1, no page number)
    tb.cover(blocks[0], DRAFTS)

    # 2. Front matter (section 2, roman numerals)
    tb.new_section("lowerRoman", 1, add_page_number=True)
    chapter_blocks = []
    for blk in blocks[1:]:
        h = first_heading(blk)
        if h == "TABLE OF CONTENTS":
            tb.toc_page("TABLE OF CONTENTS", 'TOC \\o "1-2" \\h \\z', as_heading=False)
        elif h == "LIST OF TABLES":
            tb.toc_page("LIST OF TABLES", 'TOC \\h \\z \\t "Table Caption,1"', as_heading=True)
        elif h == "LIST OF FIGURES":
            tb.toc_page("LIST OF FIGURES", 'TOC \\h \\z \\t "Figure Caption,1"', as_heading=True)
        elif h.startswith("CHAPTER"):
            chapter_blocks.append(blk)
        else:
            tb.render_markdown(blk, DRAFTS, mode="front")

    # 3. Chapters I-V, references, appendix (section 3, arabic from 1, subtle running header)
    tb.new_section(
        "decimal",
        1,
        add_page_number=False,
        header_text="Azim Muzakki Hasnan — 24/539405/SV/24597",
    )
    for blk in chapter_blocks:
        tb.render_markdown(blk, DRAFTS, mode="chapter")
    tb.render_markdown((DRAFTS / "BAB_IV.md").read_text(encoding="utf-8"), DRAFTS, mode="chapter")
    tb.render_markdown((DRAFTS / "BAB_V.md").read_text(encoding="utf-8"), DRAFTS, mode="chapter")
    tb.render_markdown((DRAFTS / "DAFTAR_PUSTAKA_MERGED.md").read_text(encoding="utf-8"), DRAFTS, mode="references")
    app = (DRAFTS / "APPENDIX_AND_REFERENCES.md").read_text(encoding="utf-8")
    idx = app.find("# APPENDIX A")
    if idx < 0:
        raise SystemExit("APPENDIX_AND_REFERENCES.md has no '# APPENDIX A' heading")
    tb.render_markdown(app[idx:], DRAFTS, mode="chapter")

    cp = tb.doc.core_properties
    cp.title = ("The Effect of Earnings Surprise on Post-Earnings Announcement Drift: "
                "Evidence from LQ45 Stocks on the Indonesia Stock Exchange")
    cp.author = "Azim Muzakki Hasnan"
    cp.subject = "Post-Earnings Announcement Drift (PEAD); LQ45; Indonesia Stock Exchange (Q1 2016 - Q4 2025)"
    cp.keywords = "PEAD, earnings surprise, SUE, LQ45, Indonesia Stock Exchange, market efficiency, asymmetric drift"
    cp.comments = ("Author: Azim Muzakki Hasnan | NIM: 24/539405/SV/24597 | "
                   "Banking Study Program, Vocational College, Universitas Gadjah Mada | 2026")
    tb.doc.save(str(OUT_DOCX))
    print(f"Saved {OUT_DOCX} ({OUT_DOCX.stat().st_size:,} bytes; {len(tb.doc.tables)} tables; "
          f"{len(tb.doc.inline_shapes)} images; {len(tb.doc.paragraphs)} paragraphs)")
    return OUT_DOCX


def finalize_with_word(docx: Path, pdf: Path) -> None:
    ps1 = DRAFTS / "finalize_word.ps1"
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1),
           "-Docx", str(docx), "-Pdf", str(pdf)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    print(res.stdout.strip())
    if res.returncode != 0:
        print(res.stderr.strip(), file=sys.stderr)
        raise SystemExit(f"Word finalize failed (exit {res.returncode})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-word", action="store_true", help="skip Word field update and PDF export")
    args = ap.parse_args()
    docx = build_docx()
    if not args.no_word:
        finalize_with_word(docx, OUT_PDF)


if __name__ == "__main__":
    main()
