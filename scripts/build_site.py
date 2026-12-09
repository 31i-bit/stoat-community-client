#!/usr/bin/env python3
"""Build static localized pages from a common template; standard library only."""
import html
import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "site-src"
config = json.loads((SOURCE / "config.json").read_text(encoding="utf-8"))
template = (SOURCE / "template.html").read_text(encoding="utf-8")
active = config["active"]
base = config["base"]
token = re.compile(r"\[\[([a-z0-9_]+)\]\]")
dynamic = {"lang", "direction", "canonical", "alternates", "language_links", "asset_prefix", "current_language"}
required = set(token.findall(template)) - dynamic

def url(lang):
    return base if lang == "de" else base + lang.lower() + "/"

def load(lang):
    data = json.loads((SOURCE / "locales" / (lang + ".json")).read_text(encoding="utf-8"))
    if set(data) != required or any(not isinstance(v, str) or not v.strip() for v in data.values()):
        raise ValueError(f"{lang}: invalid translation keys; missing {required - set(data)}, extra {set(data) - required}")
    return data

def build():
    if len(set(active)) != len(active) or "de" not in active or not set(active) <= set(config["languages"]):
        raise ValueError("Invalid active language configuration")
    translations = {lang: load(lang) for lang in active}
    alternates = "\n".join(f'<link rel="alternate" hreflang="{lang}" href="{url(lang)}">' for lang in active)
    alternates += f'\n<link rel="alternate" hreflang="x-default" href="{base}">'
    for lang, data in translations.items():
        values = {k: html.escape(v, quote=True) for k,v in data.items()}
        links = " ".join(f'<a href="{url(other)}" lang="{other}" hreflang="{other}"' + (' aria-current="page"' if other == lang else '') + f'>{html.escape(config["languages"][other])}</a>' for other in active)
        values.update(lang=lang, direction="rtl" if lang == "ar" else "ltr", canonical=url(lang), alternates=alternates, language_links=links, current_language=html.escape(config["languages"][lang], quote=True), asset_prefix="" if lang == "de" else "../")
        page = token.sub(lambda m: values[m.group(1)], template)
        if token.search(page):
            raise ValueError(f"{lang}: unresolved token")
        path = ROOT / ("index.html" if lang == "de" else lang.lower() + "/index.html")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(page, encoding="utf-8")
    ns = "http://www.sitemaps.org/schemas/sitemap/0.9"
    ET.register_namespace("", ns)
    root = ET.Element(f"{{{ns}}}urlset")
    for lang in active:
        entry = ET.SubElement(root, f"{{{ns}}}url")
        ET.SubElement(entry, f"{{{ns}}}loc").text = url(lang)
    ET.ElementTree(root).write(ROOT / "sitemap.xml", encoding="utf-8", xml_declaration=True)

if __name__ == "__main__":
    build()
