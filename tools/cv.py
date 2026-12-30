#!/usr/bin/env python3
"""Génère les CV Word et PDF, en français et en anglais, depuis content/cv.fr.json et content/cv.en.json.

  python3 tools/cv.py                               met à jour les PDF publics du site
  python3 tools/cv.py --word DOSSIER [--tel NUMERO] écrit aussi les versions Word (le numéro n'est jamais enregistré ici)

Demande python-docx et LibreOffice."""
import argparse, json, subprocess, tempfile
from pathlib import Path
from docx import Document
from docx.enum.text import WD_TAB_ALIGNMENT
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
INK, ACCENT, MUTED = RGBColor(0x1B, 0x2B, 0x31), RGBColor(0x0F, 0x5E, 0x6B), RGBColor(0x4C, 0x5F, 0x66)
FONT, WIDTH = "Calibri", Mm(174)


def style(doc, name, size, color=INK, bold=False, before=0, after=0, keep=False, base=None):
    st = doc.styles[name] if name in [s.name for s in doc.styles] else doc.styles.add_style(name, 1)
    if base:
        st.base_style = doc.styles[base]
    st.font.name, st.font.size, st.font.bold, st.font.italic = FONT, Pt(size), bold, False
    st.font.color.rgb = color
    fonts = st.element.get_or_add_rPr().get_or_add_rFonts()
    for k in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        fonts.attrib.pop(qn(k), None)
    for k in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonts.set(qn(k), FONT)
    pf = st.paragraph_format
    pf.space_before, pf.space_after, pf.line_spacing, pf.keep_with_next = Pt(before), Pt(after), 1.04, keep
    return st


def link(p, text, url):
    rel = p.part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    h = OxmlElement("w:hyperlink")
    h.set(qn("r:id"), rel)
    r = p.add_run(text)
    r.font.color.rgb = ACCENT
    h.append(r._r)
    p._p.append(h)


def build(cv, site, lang, out, tel=""):
    d = Document()
    s = d.sections[0]
    s.page_width, s.page_height = Mm(210), Mm(297)
    s.left_margin = s.right_margin = Mm(18)
    s.top_margin = s.bottom_margin = Mm(15)
    style(d, "Normal", SIZE, after=2)
    style(d, "Title", 25, ACCENT, True)
    pb = d.styles["Title"].element.pPr.find(qn("w:pBdr"))
    if pb is not None:
        d.styles["Title"].element.pPr.remove(pb)
    style(d, "Subtitle", 14, INK, True, after=1)
    h1 = style(d, "Heading 1", 13, ACCENT, True, 9, 4, True)
    border = OxmlElement("w:pBdr")
    b = OxmlElement("w:bottom")
    for k, v in (("val", "single"), ("sz", "8"), ("space", "2"), ("color", "0F5E6B")):
        b.set(qn(f"w:{k}"), v)
    border.append(b)
    ppr = h1.element.get_or_add_pPr()
    ppr.insert_element_before(border, "w:shd", "w:tabs", "w:suppressAutoHyphens", "w:spacing", "w:ind", "w:jc", "w:outlineLvl")
    h2 = style(d, "Heading 2", 11.5, INK, True, 6, 0, True)
    h2.paragraph_format.tab_stops.add_tab_stop(WIDTH, WD_TAB_ALIGNMENT.RIGHT)
    bl = style(d, "List Bullet", SIZE, after=1.5)
    bl.paragraph_format.left_indent, bl.paragraph_format.first_line_indent = Mm(4.5), Mm(-4.5)
    language = d.styles["Normal"].element.get_or_add_rPr()
    lg = OxmlElement("w:lang")
    lg.set(qn("w:val"), {"fr": "fr-FR", "en": "en-GB"}[lang])
    language.append(lg)

    def dated(left, right):
        p = d.add_paragraph(style="Heading 2")
        p.add_run(left)
        r = p.add_run("\t" + right)
        r.bold, r.font.size, r.font.color.rgb = False, Pt(SIZE), MUTED

    d.add_paragraph(site["name"], style="Title")
    d.add_paragraph(cv["title"], style="Subtitle")
    p = d.add_paragraph()
    r = p.add_run(cv["tagline"])
    r.font.color.rgb = ACCENT
    p = d.add_paragraph()
    p.add_run(cv["place"] + "  |  " + (tel + "  |  " if tel else ""))
    link(p, site["email"], "mailto:" + site["email"])
    p = d.add_paragraph()
    li = site["links"][0]["href"]
    link(p, li.split("www.")[-1].rstrip("/"), li)
    p.add_run("  |  ")
    link(p, cv["portfolio"].split("//")[1].rstrip("/"), cv["portfolio"])

    h = cv["h"]
    d.add_heading(h["profile"], 1)
    d.add_paragraph(cv["profile"])
    d.add_heading(h["skills"], 1)
    colon = "\u00a0: " if lang == "fr" else ": "
    for k, v in cv["skills"]:
        p = d.add_paragraph()
        p.paragraph_format.space_after = Pt(1)
        p.add_run(k + colon).bold = True
        p.add_run(v)
    d.add_heading(h["xp"], 1)
    for x in cv["xp"]:
        dated(x["role"], x["date"])
        p = d.add_paragraph()
        p.paragraph_format.keep_with_next = True
        r = p.add_run(x["org"])
        r.font.color.rgb, r.bold = ACCENT, True
        if x["context"]:
            p.add_run(". " + x["context"])
        for lead, body in x["points"]:
            p = d.add_paragraph(style="List Bullet")
            p.paragraph_format.keep_together = True
            p.add_run(lead + " ").bold = True
            p.add_run(body)
        if x["env"]:
            p = d.add_paragraph()
            r = p.add_run(h["env"] + colon + x["env"])
            r.font.color.rgb = MUTED
    d.add_heading(h["certs"], 1)
    for c in cv["certs"]:
        d.add_paragraph(c, style="List Bullet").paragraph_format.space_after = Pt(0)
    d.add_heading(h["edu"], 1)
    for what, where, when in cv["edu"]:
        dated(what, when)
        p = d.add_paragraph(where)
        p.runs[0].font.color.rgb = MUTED
        p.paragraph_format.space_after = Pt(0)
    zoom = d.settings.element.find(qn("w:zoom"))
    if zoom is not None:
        zoom.set(qn("w:percent"), "100")
    d.add_heading(h["langs"], 1)
    d.add_paragraph(cv["langs"])
    cp = d.core_properties
    cp.author = cp.last_modified_by = site["name"]
    cp.title, cp.subject, cp.language, cp.comments = f"CV {site['name']}, {cv['title']}", cv["tagline"], lang, ""
    cp.keywords = ", ".join(v for _, v in cv["skills"])[:250]
    d.save(out)


SIZE = 11
if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--word")
    a.add_argument("--tel", default="")
    o = a.parse_args()
    site = json.loads((ROOT / "content/site.json").read_text("utf-8"))
    public = ROOT / "src/public/cv"
    public.mkdir(parents=True, exist_ok=True)
    for lang in ("fr", "en"):
        cv = json.loads((ROOT / f"content/cv.{lang}.json").read_text("utf-8"))
        name = f"CV-Marwen-Ben-Ahmed-{lang.upper()}"
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / f"{name}.docx"
            build(cv, site, lang, f)
            subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(public), str(f)], check=True, capture_output=True)
        if o.word:
            Path(o.word).mkdir(parents=True, exist_ok=True)
            build(cv, site, lang, Path(o.word) / f"{name}.docx", o.tel)
        print(name)
