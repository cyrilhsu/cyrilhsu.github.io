#!/usr/bin/env python3
"""Build site publications section + CV HTML from data/site.json.

Single source of truth: data/site.json.
Outputs:
  1. Replaces the marked publications block inside index.html (in place).
  2. Writes cv/cv.html from cv/cv_template.html ($placeholders).

PDF step (run by Lucy via headless Chromium CDP Page.printToPDF):
  cv/cv.html -> assets/CV2026.pdf

Usage: python3 scripts/build.py [--check]
  --check: verify index.html is already in sync; exit 1 if not.
"""
import html
import json
import re
import sys
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parent.parent
DATA = json.loads((ROOT / "data" / "site.json").read_text(encoding="utf-8"))
CHECK = "--check" in sys.argv
EXTRAS = ""  # set to extra section HTML for extended CV variants (see cv-site-pipeline/build_long.py)

START = "<!-- PUBLICATIONS:BEGIN (generated from data/site.json by scripts/build.py; do not edit by hand) -->"
END = "<!-- PUBLICATIONS:END -->"


def zero_pad_period(period):
    """2021.7 - 2025.7 -> 2021.07 - 2025.07 (uniform date width in CV)."""
    return re.sub(r"(\d{4})\.(\d)(?!\d)", r"\1.0\2", period)


def authors(pub):
    return ", ".join(pub["authors"])


def authors_cv(pub):
    """CV rendering: own name in bold. Keeps the '&' outside the bold span."""
    me = DATA["profile"].get("cv_author_bold", "Hsu, C. S. H.")
    out = []
    for a in pub["authors"]:
        prefix, bare = ("& ", a[2:]) if a.startswith("& ") else ("", a)
        esc = html.escape(bare, quote=False)
        out.append(f"{prefix}<strong>{esc}</strong>" if bare == me else f"{prefix}{esc}")
    return ", ".join(out)


def venue_display(pub):
    v = pub["venue"]
    return f"{pub['year']} {v}" if pub.get("venue_year_prefix") else v


def render_site_section():
    pubs = DATA["publications"]
    out = ['<h2>Selected Publications</h2>', '']
    for kind, label in (("journal", "Journal Papers"), ("conference", "Conference Papers")):
        subset = [p for p in pubs if p["type"] == kind]
        out.append(f'      <h3>{label}</h3>')
        out.append('      <ul>')
        for p in subset:
            title = html.escape(p["title"], quote=False)
            link = html.escape(p["link"], quote=True)
            suffix = f", {p['year']}." if kind == "journal" else "."
            out.append("        <li>")
            out.append(f"          {authors(p)} ({p['year']}).")
            out.append(f"          <strong>{title}.</strong>")
            out.append(f"          <em>{venue_display(p)}{suffix}</em> [<a href=\"{link}\" target=\"_blank\">Link</a>]")
            out.append("        </li>")
        out.append('      </ul>')
    return "\n".join(out).rstrip()


def sync_index():
    idx = ROOT / "index.html"
    text = idx.read_text(encoding="utf-8")
    m = re.search(re.escape(START) + r"(.*?)" + re.escape(END), text, re.S)
    if not m:
        sys.exit("index.html has no PUBLICATIONS markers — add them around the section body")
    generated = "\n    " + render_site_section() + "\n    "
    new = text[:m.start(1)] + generated + text[m.end(1):]
    if CHECK:
        if new != text:
            sys.exit("index.html publications block is OUT OF SYNC with data/site.json")
        print("index.html in sync")
        return
    if new != text:
        idx.write_text(new, encoding="utf-8")
        print("index.html: publications block regenerated")
    else:
        print("index.html: no change")


def render_pubs_cv():
    labels = {"journal": "Journal Papers", "conference": "Conference Papers"}
    parts = []
    for kind in ("journal", "conference"):
        subset = [p for p in DATA["publications"] if p["type"] == kind]
        if not subset:
            continue
        parts.append(f'<div class="pubgroup">{labels[kind]}</div>')
        for p in subset:
            # venues that already carry their year (e.g. "Proceedings of the SC '25 ...")
            # must not get a second prepended year
            in_ = f"In {p['venue']}." if "Proceedings" in p["venue"] else f"In {p['year']} {p['venue']}."
            parts.append(
                f'<div class="pub">{authors_cv(p)} ({p["year"]}). '
                f'{html.escape(p["title"], quote=False)}. {in_}</div>'
            )
    return "\n".join(parts)


def render_cv():
    tpl = Template((ROOT / "cv" / "cv_template.html").read_text(encoding="utf-8"))
    prof = DATA["profile"]
    edu = "\n".join(
        f'<div class="row"><div class="l"><strong>{html.escape(e["degree"], quote=False)}</strong><br>'
        f'<span class="sub">{html.escape(e["award"], quote=False)}</span></div>'
        f'<div class="c">{html.escape(e["institution"], quote=False)}</div>'
        f'<div class="r">{html.escape(zero_pad_period(e["period"]), quote=False)}</div></div>'
        for e in DATA["education"])
    exp = []
    for x in DATA["experience"]:
        bullets = ""
        if x["bullets"]:
            bullets = "<ul>" + "".join(f"<li>{html.escape(b, quote=False)}</li>" for b in x["bullets"]) + "</ul>"
        exp.append(
            f'<div class="row"><div class="l"><strong>{html.escape(x["role"], quote=False)}</strong><br>'
            f'<span class="sub">{html.escape(x["location"], quote=False)}</span></div>'
            f'<div class="c">{html.escape(x["org"], quote=False)}</div>'
            f'<div class="r">{html.escape(zero_pad_period(x["period"]), quote=False)}</div></div>{bullets}')
    langs = " &nbsp;&nbsp; ".join(
        f'<strong>{html.escape(l["language"], quote=False)}</strong>: {html.escape(l["level"], quote=False)}'
        for l in DATA["languages"])
    (ROOT / "cv" / "cv.html").write_text(tpl.substitute(
        name=html.escape(prof["name"], quote=False),
        email=html.escape(prof["email"], quote=False),
        website=html.escape(prof["website"], quote=False),
        scholar=html.escape(prof["scholar"], quote=True),
        linkedin=html.escape(prof["linkedin"], quote=True),
        summary=html.escape(prof["summary"], quote=False),
        education=edu, experience="\n".join(exp), languages=langs,
        publications=render_pubs_cv(), extras=EXTRAS), encoding="utf-8")
    print("cv/cv.html regenerated")


if __name__ == "__main__":
    sync_index()
    render_cv()
    if CHECK:
        print("all in sync")
