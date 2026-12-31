#!/usr/bin/env python3
"""Construit dist/ : accueil et études de cas, en français et en anglais. Python 3 seul.

  python3 tools/build.py              version publique
  python3 tools/build.py --brouillon  affiche aussi les rubriques encore vides (ne se publie pas)"""
import html, json, os, re, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANGS = {"fr": "fr_FR", "en": "en_GB"}
TAG = re.compile(r"\{\{\{\s*([\w.]+)\s*\}\}\}|\{\{\s*([#^/]?)\s*([\w.]+)\s*\}\}")


def parse(src):
    top = []
    stack = [(None, top)]
    pos = 0
    for m in TAG.finditer(src):
        stack[-1][1].append(("text", src[pos:m.start()]))
        pos = m.end()
        raw, kind, key = m.groups()
        if raw:
            stack[-1][1].append(("raw", raw))
        elif kind in ("#", "^"):
            body = []
            stack[-1][1].append((kind, key, body))
            stack.append((key, body))
        elif kind == "/":
            if stack[-1][0] != key:
                raise SystemExit(f"Gabarit : {{{{/{key}}}}} ferme {stack[-1][0]!r}")
            stack.pop()
        else:
            stack[-1][1].append(("var", key))
    if len(stack) > 1:
        raise SystemExit(f"Gabarit : bloc {stack[-1][0]!r} non fermé")
    top.append(("text", src[pos:]))
    return top


def lookup(scopes, key):
    if key == ".":
        return scopes[-1]
    first, *rest = key.split(".")
    for scope in reversed(scopes):
        if isinstance(scope, dict) and first in scope:
            value = scope[first]
            for part in rest:
                value = value.get(part) if isinstance(value, dict) else None
            return value
    return None


def render(nodes, scopes):
    out = []
    for node in nodes:
        kind, key = node[0], node[1]
        if kind == "text":
            out.append(key)
            continue
        value = lookup(scopes, key)
        if kind == "#":
            if value:
                for item in value if isinstance(value, list) else [value]:
                    out.append(render(node[2], scopes + [item]))
        elif kind == "^":
            if not value:
                out.append(render(node[2], scopes))
        elif value is None:
            raise SystemExit(f"Gabarit : la clé {key!r} n'existe pas dans le contenu")
        else:
            out.append(str(value) if kind == "raw" else html.escape(str(value)))
    return "".join(out)


def template(name):
    """Lit un gabarit de src/ et y insère les morceaux communs : {{>nom}} -> src/partials/nom.html"""
    src = (ROOT / "src" / name).read_text("utf-8")
    return parse(re.sub(r"\{\{>\s*([\w-]+)\s*\}\}", lambda m: (ROOT / f"src/partials/{m[1]}.html").read_text("utf-8"), src))


def studies(lang):
    """Études de cas, avec un indicateur has_xxx pour n'afficher une rubrique que si elle est remplie."""
    items = load(f"etudes.{lang}.json")
    for c in items:
        c.update({f"has_{k}": bool(v) for k, v in list(c.items()) if isinstance(v, list)})
        c[f"is_{c['id']}"] = True  # choisit le schéma : src/partials/schemas.html
    return items


def load(name):
    try:
        return json.loads((ROOT / "content" / name).read_text("utf-8"))
    except json.JSONDecodeError as e:
        raise SystemExit(f"content/{name}, ligne {e.lineno} : JSON invalide ({e.msg})")


def main():
    draft = "--brouillon" in sys.argv
    site = load("site.json")
    default = site.get("default_lang", "fr")
    other = {"fr": "en", "en": "fr"}
    base = (site.get("url") or os.environ.get("SITE_URL") or "").rstrip("/")
    home_tree, case_tree = template("template.html"), template("etude.html")
    dist = ROOT / "dist"
    shutil.rmtree(dist, ignore_errors=True)
    dist.mkdir()
    shutil.copytree(ROOT / "src/assets", dist / "assets")
    public = ROOT / "src/public"  # fichiers copiés à la racine : CNAME, favicon, CV...
    if public.exists():
        shutil.copytree(public, dist, dirs_exist_ok=True)
    prefix = {l: "" if l == default else f"{l}/" for l in LANGS}
    folder = {"fr": "projets", "en": "projects"}
    text = {l: load(f"{l}.json") for l in LANGS}
    cases = {l: studies(l) for l in LANGS}
    by_id = {l: {c["id"]: c for c in cases[l]} for l in LANGS}
    for l in LANGS:
        for c in cases[l]:
            c["path"] = f"{prefix[l]}{folder[l]}/{c['slug']}/"
    urls = []

    def write(tree, lang, path, other_path, meta, extra):
        """path : adresse de la page depuis la racine du site, par exemple « en/projects/xxx/ »."""
        root = "../" * path.count("/")
        o = other[lang]
        person = {"@type": "Person", "name": site["name"], "jobTitle": text[lang]["meta"]["job_title"],
                  "description": text[lang]["meta"]["description"], "sameAs": [l["href"] for l in site.get("links", [])]}
        if base:
            person["url"] = f"{base}/"
        data = {"@context": "https://schema.org", **person}
        if extra.get("case"):
            data = {"@context": "https://schema.org", "@type": "TechArticle", "headline": extra["case"]["title"],
                    "description": meta["description"], "inLanguage": lang, "author": person}
        pair = {lang: path, o: other_path}
        alternates = [{"hreflang": l, "href": f"{base}/{pair[l]}"} for l in LANGS] if base else []
        if base:
            alternates.append({"hreflang": "x-default", "href": f"{base}/{pair[default]}"})
            urls.append(f"{base}/{path}")
        ctx = {"site": site, "lang": lang, "other_lang": o, "root": root, "og_locale": LANGS[lang], "og_other": LANGS[o],
               "other_href": f"{root}{other_path}index.html", "page_url": f"{base}/{path}" if base else "",
               "share_url": f"{base}/partage-{lang}.png" if base else "", "alternates": alternates, "draft": draft,
               "home": "" if path == prefix[lang] else f"{root}{prefix[lang]}index.html",
               "cv_href": f"{root}cv/CV-Marwen-Ben-Ahmed-{lang.upper()}.pdf",
               "jsonld": json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")}
        target = dist / path
        target.mkdir(parents=True, exist_ok=True)
        (target / "index.html").write_text(render(tree, [ctx, text[lang], {"meta": meta}, extra]), "utf-8")

    for lang in LANGS:
        o = other[lang]
        write(home_tree, lang, prefix[lang], prefix[o], text[lang]["meta"], {"cases": cases[lang]})
        for c in cases[lang]:
            meta = {"title": f"{c['title']} | {site['name']}", "description": c["description"]}
            write(case_tree, lang, c["path"], by_id[o][c["id"]]["path"], meta,
                  {"case": {**text[lang]["case"], "title": c["title"]}, "c": c,
                   "others": [x for x in cases[lang] if x is not c]})
    if base:
        body = "".join(f"<url><loc>{html.escape(u)}</loc></url>" for u in urls)
        (dist / "sitemap.xml").write_text(
            f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>', "utf-8")
    print(f"dist/ construit : {len(LANGS)} langues, {len(cases[default])} études de cas" + (", MODE BROUILLON" if draft else ""))


if __name__ == "__main__":
    main()
