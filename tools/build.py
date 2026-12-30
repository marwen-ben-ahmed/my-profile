#!/usr/bin/env python3
"""Construit dist/ : une page complète par langue. Python 3 seul, sans dépendance."""
import html, json, os, re, shutil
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


def load(name):
    try:
        return json.loads((ROOT / "content" / name).read_text("utf-8"))
    except json.JSONDecodeError as e:
        raise SystemExit(f"content/{name}, ligne {e.lineno} : JSON invalide ({e.msg})")


def main():
    site = load("site.json")
    default = site.get("default_lang", "fr")
    other = {"fr": "en", "en": "fr"}
    base = (site.get("url") or os.environ.get("SITE_URL") or "").rstrip("/")
    tree = parse((ROOT / "src/template.html").read_text("utf-8"))
    dist = ROOT / "dist"
    shutil.rmtree(dist, ignore_errors=True)
    dist.mkdir()
    shutil.copytree(ROOT / "src/assets", dist / "assets")
    public = ROOT / "src/public"  # fichiers copiés à la racine : CNAME, favicon...
    if public.exists():
        shutil.copytree(public, dist, dirs_exist_ok=True)
    path = {l: "" if l == default else f"{l}/" for l in LANGS}
    for lang in LANGS:
        text = load(f"{lang}.json")
        person = {"@context": "https://schema.org", "@type": "Person", "name": site["name"],
                  "jobTitle": text["meta"]["job_title"], "description": text["meta"]["description"],
                  "sameAs": [l["href"] for l in site.get("links", [])]}
        if base:
            person["url"] = f"{base}/"
        alternates = [{"hreflang": l, "href": f"{base}/{path[l]}"} for l in LANGS] if base else []
        if base:
            alternates.append({"hreflang": "x-default", "href": f"{base}/"})
        root = "" if lang == default else "../"
        o = other[lang]
        ctx = {"site": site, "lang": lang, "other_lang": o, "root": root, "og_locale": LANGS[lang],
               "other_href": f"{root}{path[o]}index.html", "page_url": f"{base}/{path[lang]}" if base else "",
               "alternates": alternates,
               "jsonld": json.dumps(person, ensure_ascii=False).replace("<", "\\u003c")}
        folder = dist / path[lang]
        folder.mkdir(exist_ok=True)
        (folder / "index.html").write_text(render(tree, [ctx, text]), "utf-8")
    if base:
        urls = "".join(f"<url><loc>{html.escape(base)}/{path[l]}</loc></url>" for l in LANGS)
        (dist / "sitemap.xml").write_text(
            f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>', "utf-8")
    print("dist/ construit : français et anglais")


if __name__ == "__main__":
    main()
