#!/usr/bin/env python3
"""Régénère les images de partage à partir de content/. À lancer après un changement d'accroche.
Demande Playwright : pip install playwright && playwright install chromium"""
from build import LANGS, ROOT, load, render, template
from playwright.sync_api import sync_playwright

site = load("site.json")
with sync_playwright() as p:
    browser = p.chromium.launch()
    for lang in LANGS:
        tmp = ROOT / "src/.partage.tmp.html"
        tmp.write_text(render(template("partage.html"), [{"site": site, "lang": lang}, load(f"{lang}.json")]), "utf-8")
        page = browser.new_page(viewport={"width": 1200, "height": 630})
        page.goto(tmp.as_uri())
        page.evaluate("document.fonts.ready.then(() => 1)")
        page.screenshot(path=str(ROOT / f"src/public/partage-{lang}.png"))
        page.close()
        tmp.unlink()
    browser.close()
