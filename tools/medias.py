#!/usr/bin/env python3
"""Régénère les CV PDF et les images de partage à partir de content/. À lancer après un changement de parcours.
Demande Playwright : pip install playwright pypdf && playwright install chromium"""
from build import LANGS, ROOT, load, render, studies, template
from playwright.sync_api import sync_playwright
from pypdf import PdfReader, PdfWriter

PORTFOLIO = "https://marwen-ben-ahmed.github.io/my-profile/"
site, public = load("site.json"), ROOT / "src/public"
(public / "cv").mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch()
    for lang in LANGS:
        text = load(f"{lang}.json")
        text["path"]["main"][0]["ai"] = True
        cases = [{"role_line": [c["cv"]]} for c in studies(lang)]
        ctx = [{"site": site, "lang": lang, "portfolio": PORTFOLIO + ("" if lang == "fr" else "en/"), "cases": cases}, text]
        for name in ("cv", "partage"):
            tmp = ROOT / "src" / f".{name}.tmp.html"
            tmp.write_text(render(template(f"{name}.html"), ctx), "utf-8")
            page = browser.new_page(viewport={"width": 1200, "height": 630})
            page.goto(tmp.as_uri())
            page.evaluate("document.fonts.ready.then(() => 1)")
            if name == "partage":
                page.screenshot(path=str(public / f"partage-{lang}.png"))
            else:
                out = public / "cv" / f"CV-Marwen-Ben-Ahmed-{lang.upper()}.pdf"
                page.pdf(path=str(out), prefer_css_page_size=True, print_background=True, tagged=True)
                w = PdfWriter(clone_from=PdfReader(str(out)))
                w.add_metadata({"/Author": site["name"], "/Title": f"CV {site['name']}, {text['meta']['job_title']}",
                                "/Subject": text["hero"]["position"], "/Creator": site["name"], "/Producer": ""})
                w.write(str(out))
                print(out.name, len(w.pages), "pages")
            page.close()
            tmp.unlink()
    browser.close()
