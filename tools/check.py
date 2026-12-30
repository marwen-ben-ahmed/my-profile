#!/usr/bin/env python3
"""Contrôle le contenu, les couleurs et les pages de dist/. Code 1 s'il y a une erreur."""
import json, re, sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
errors, warnings = [], []
err, warn = errors.append, warnings.append

CLICHES = {
    "fr": ["passionné", "dynamique et", "motivé", "solutions innovantes", "bienvenue sur", "force de proposition",
           "esprit d'équipe", "rigoureux", "polyvalent"],
    "en": ["passionate", "highly motivated", "innovative solutions", "welcome to my", "team player", "hard-working",
           "results-driven", "detail-oriented", "cutting-edge"],
}

# Une liste de technologies est normalement identique ; une phrase ne l'est pas.
COMMON = re.compile(r"\b(le|la|les|des|du|une|et|avec|pour|je|dans|the|of|and|with|for|in|to|my)\b", re.I)


def flat(v, p=""):
    if isinstance(v, dict):
        for k, x in v.items():
            yield from flat(x, f"{p}.{k}" if p else k)
    elif isinstance(v, list):
        for i, x in enumerate(v):
            yield from flat(x, f"{p}[{i}]")
    else:
        yield p, v


def content():
    site, fr, en = (json.loads((ROOT / f"content/{n}.json").read_text("utf-8")) for n in ("site", "fr", "en"))
    cases = [json.loads((ROOT / f"content/etudes.{n}.json").read_text("utf-8")) for n in ("fr", "en")]
    if [c["id"] for c in cases[0]] != [c["id"] for c in cases[1]]:
        err("études de cas : identifiants ou ordre différents entre les deux langues")
    empty = [f"{c['id']} : {k}" for c in cases[0] for k, v in c.items() if v == []]
    if empty:
        print("À COMPLÉTER (rubriques vides, masquées en ligne) :", ", ".join(empty))
    fr["etudes"], en["etudes"] = cases
    a, b = dict(flat(fr)), dict(flat(en))
    for k in a.keys() - b.keys():
        err(f"{k} : présent en français, absent en anglais")
    for k in b.keys() - a.keys():
        err(f"{k} : présent en anglais, absent en français")
    same = set(site.get("same_in_both_languages", []))
    for k in a.keys() & b.keys():
        if isinstance(a[k], str) and a[k] == b[k] and COMMON.search(a[k]) and a[k] not in same:
            warn(f"{k} : texte identique dans les deux langues, traduction oubliée ?")
    for lang, texts in (("site", dict(flat(site))), ("fr", a), ("en", b)):
        for k, v in texts.items():
            if not isinstance(v, str):
                continue
            low = v.lower().replace("’", "'")
            if re.search(r"à compléter|à confirmer|lorem ipsum|\bTODO\b|example\.com", v, re.I):
                err(f"{lang}/{k} : texte provisoire « {v[:50]} »")
            for c in CLICHES.get(lang, []):
                if c in low:
                    warn(f"{lang}/{k} : formule passe-partout « {c} »")
            is_url = v.startswith(("http", "mailto:"))
            digits = re.search(r"(?:\+|\b00)\d[\d\s().-]{7,}\d|\b0\d(?:[\s.-]?\d{2}){4}\b", v)
            if digits and not is_url and not site.get("publish_phone"):
                err(f"{lang}/{k} : numéro de téléphone visible alors que publish_phone vaut false")
            if re.search(r"\bnée? le\b|date de naissance|date of birth|célibataire|\bmariée?\b", low):
                err(f"{lang}/{k} : donnée d'état civil à retirer d'un site public")


def lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def ratio(a, b):
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + .05) / (y + .05)


def colours():
    css = re.sub(r"/\*.*?\*/", "", (ROOT / "src/assets/style.css").read_text("utf-8"), flags=re.S)
    themes = {}
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        sel = sel.strip()
        names = {":root": "clair", ':root[data-theme="dark"]': "sombre", ':root:not([data-theme="light"])': "sombre (système)"}
        if sel in names:
            themes.setdefault(names[sel], {}).update(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})\b", body))
    for t in ("clair", "sombre", "sombre (système)"):
        c = themes.get(t, {})
        missing = {"bg", "surface", "text", "muted", "accent", "on-accent"} - c.keys()
        if missing:
            err(f"thème {t} : variables absentes ou non écrites en #RRGGBB : {', '.join(sorted(missing))}")
            continue
        for fg, bg, lo in (("text", "bg", 7), ("text", "surface", 7), ("muted", "bg", 4.5), ("muted", "surface", 4.5),
                           ("accent", "bg", 4.5), ("accent", "surface", 4.5), ("on-accent", "accent", 4.5)):
            r = ratio(c[fg], c[bg])
            if r < lo:
                err(f"thème {t} : {fg} sur {bg} = {r:.1f}:1, minimum {lo}:1")
            elif fg == "text" and r > 15.5:
                warn(f"thème {t} : {fg} sur {bg} = {r:.1f}:1, éblouissant ; viser moins de 15:1")
    if themes.get("sombre") != themes.get("sombre (système)"):
        err("les deux blocs du thème sombre ont des couleurs différentes")


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.refs, self.h1, self.lang, self.levels = set(), [], 0, None, []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            if a["id"] in self.ids:
                err(f"id en double : {a['id']}")
            self.ids.add(a["id"])
        if tag == "html":
            self.lang = a.get("lang")
        if re.fullmatch("h[1-6]", tag):
            self.levels.append(int(tag[1]))
        if tag == "img" and "alt" not in a:
            err(f"image sans alt : {a.get('src')}")
        if tag == "a" and a.get("target") == "_blank" and "noopener" not in (a.get("rel") or ""):
            warn(f"lien _blank sans rel=noopener : {a.get('href')}")
        for k in ("href", "src"):
            if k in a and not (tag == "link" and a.get("rel") in ("canonical", "alternate")):
                self.refs.append((tag, a[k] or ""))


def pages():
    dist = ROOT / "dist"
    files = sorted(dist.rglob("index.html"))
    expected = 2 + 2 * len(json.loads((ROOT / "content/etudes.fr.json").read_text("utf-8")))
    if len(files) != expected:
        err(f"dist/ doit contenir {expected} pages : lancez tools/build.py")
    parsed = {}
    for f in files:
        text = f.read_text("utf-8")
        p = parsed[f.resolve()] = Page()
        p.feed(text)
        if 'class="draft"' in text:
            err(f"{f.relative_to(dist)} : version brouillon, relancez tools/build.py sans --brouillon")
        if "{{" in text:
            err(f"{f.relative_to(dist)} : balise de gabarit non remplacée")
    for f, p in parsed.items():
        name = f.relative_to(dist.resolve())
        if p.levels.count(1) != 1:
            err(f"{name} : {p.levels.count(1)} titre h1, il en faut un")
        for x, y in zip(p.levels, p.levels[1:]):
            if y > x + 1:
                warn(f"{name} : un titre h{y} suit directement un h{x}")
        for tag, ref in p.refs:
            u = urlsplit(ref)
            if not ref or ref == "#":
                err(f"{name} : lien vide")
            elif u.scheme or ref.startswith("//"):
                if tag != "a":
                    warn(f"{name} : ressource chargée chez un tiers : {ref}")
            elif ref.startswith("/"):
                err(f"{name} : chemin absolu {ref}, cassé si le site est dans un sous-dossier")
            else:
                target = (f.parent / unquote(u.path)).resolve() if u.path else f
                if target.is_dir():
                    target /= "index.html"
                if not target.exists():
                    err(f"{name} : fichier introuvable {ref}")
                elif u.fragment and target in parsed and unquote(u.fragment) not in parsed[target].ids:
                    err(f"{name} : ancre introuvable {ref}")
    size = sum(f.stat().st_size for f in dist.rglob("*") if f.is_file()) / 1024
    if size > 1500:
        warn(f"site de {size:.0f} ko : alléger images et polices")


content()
colours()
pages()
for w in warnings:
    print("AVERTISSEMENT", w)
for e in errors:
    print("ERREUR", e)
print(f"{len(errors)} erreur(s), {len(warnings)} avertissement(s)")
sys.exit(bool(errors))
