"""Shared page structure. Run from any directory with Python 3.10+."""

from __future__ import annotations

import argparse
from html import escape
from pathlib import Path
import posixpath
import re

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/Josh-VonNeumann/semiconductor-supply-planning"
BRIEF = "Semiconductor-Supply-Planning.pdf"
# Route IDs are stable. These paths also work from an extracted offline copy.
PAGES = {
    "overview": ("index.html", "Overview"),
    "inventory": ("inventory/index.html", "Inventory planning"),
    "distribution": ("extensions/index.html", "Inventory studies"),
    "statistical": ("extensions/statistical/index.html", "Forecasting & safety stock"),
    "timesfm": ("extensions/timesfm/index.html", "TimesFM benchmark"),
    "launch": ("extensions/launch/index.html", "New product launches"),
    "foundry": ("foundry/index.html", "Foundry recovery"),
    "manufacturing": ("foundry/studies/index.html", "Foundry studies"),
    "allocation": ("foundry/studies/allocation/index.html", "Shared capacity allocation"),
    "risk": ("foundry/studies/risk/index.html", "Yield & cycle time risk"),
}
GROUPS = {
    "inventory": ("distribution", "statistical", "timesfm", "launch"),
    "foundry": ("manufacturing", "allocation", "risk"),
}
SHORT = {
    "statistical": "Forecasting", "timesfm": "TimesFM", "launch": "New products",
    "allocation": "Capacity allocation", "risk": "Yield & cycle time",
}
LETTERS = {page: chr(65+i) for pages in GROUPS.values() for i, page in enumerate(pages[1:])}
INTRO = {
    "inventory": "Compare stock targets and transfers between distribution centers.",
    "statistical": "Compare AR(1) and seasonal ARIMA with and without a buffer.",
    "timesfm": "Test a pretrained model with only eight weeks of orders.",
    "launch": "Borrow demand patterns from other centers and earlier chips.",
    "foundry": "Choose a recovery plan for a shortfall of 207,000 good die.",
    "allocation": "Allocate wafer starts and five early delivery slots across three products.",
    "risk": "Test those commitments on 10,000 yield and cycle time paths.",
}
TEMPLATES = {"inventory": "dashboard.html.in", "foundry": "foundry/brief.template.html"}
ICONS = {
    "arrow": '<path d="M4 12h15m-6-6 6 6-6 6"/>',
    "external": '<path d="M5 19 19 5M6 5h13v13"/>',
    "brief": '<path d="M5 3h9l5 5v13H5zM14 3v5h5M9 12h6m-6 4h5"/>',
    "map": '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
    "x": '<path d="m6 6 12 12M6 18 18 6"/>',
    "chart": '<path d="M4 20V4m0 16h16M8 16v-4m5 4V5m5 11V8"/>',
    "reset": '<path d="M3 5v6h6M3 11a9 9 0 1 1 2 7"/>',
    "link": '<path d="M10 13a5 5 0 0 0 7 .1l3-3a5 5 0 0 0-7-7l-2 2m3 6a5 5 0 0 0-7 0l-3 3a5 5 0 1 0 7 7l2-2"/>',
    "check": '<path d="m4 12 5 5L20 6"/>',
    "menu": '<path d="M3 6h18M3 12h18M3 18h18"/>',
    "back": '<path d="M20 12H4m6-6-6 6 6 6"/>',
    "down": '<path d="m6 9 6 6 6-6"/>',
    "stack": '<path d="m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5"/>',
}


def icon(name):
    return (f'<svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" '
            f'aria-hidden="true">{ICONS[name]}</svg>')


def group_of(page):
    return next((k for k, v in GROUPS.items() if page == k or page in v), None)


def href(page, target):
    path = PAGES[target][0] if target in PAGES else target
    return posixpath.relpath(path, posixpath.dirname(PAGES[page][0]) or ".")


def link(page, target, label=None, cls="", attrs=""):
    text = escape(PAGES[target][1]) if label is None else label
    state = ' aria-current="page"' if target == page else ""
    return f'<a class="{cls}" href="{href(page, target)}"{state}{attrs}>{text}</a>'


def study_link(page, target, compact=False):
    text = escape(PAGES[target][1])
    kind = f"ui-{group_of(target)}"
    label = f'<span class="ui-letter">{LETTERS[target]}</span>'
    content = f'<b>{text}</b>'
    if not compact:
        content += f'<span>{escape(INTRO[target])}</span>'
    value = label + '<span class="ui-item-text">' + content + '</span>' + icon("arrow")
    return link(page, target, value, "ui-item " + kind, f' data-to="{target}"')


def case_tabs(page, case):
    hub, *studies = GROUPS[case]
    home = link(page, case, icon("chart") + "Main case", "ui-main-tab")
    index = link(page, hub, icon("stack") + "Technical studies", "ui-study-label")
    subs = "".join(link(page, k, f'<span>{LETTERS[k]}</span> {escape(SHORT[k])}',
                        "ui-study-tab", f' data-to="{k}"') for k in studies)
    mobile = "Main case" if page == case else "Technical studies" if page == hub else SHORT[page]
    return f"""
<div class="ui-sub">
<nav class="ui-frame ui-tabs" aria-label="{PAGES[case][1]}">{home}{index}{subs}</nav>
<div class="ui-frame ui-crumb">{link(page, case)}<span aria-hidden="true">/</span>
<button type="button" data-directory aria-haspopup="dialog">{escape(mobile)}{icon('down')}</button></div>
</div>"""


def directory(page):
    columns = []
    for case, (hub, *studies) in GROUPS.items():
        main = link(page, case, escape(PAGES[case][1]) + icon("arrow"), "ui-dir-main")
        links = "".join(study_link(page, k, compact=True) for k in studies)
        count = "both" if len(studies) == 2 else f"all {len(studies)}"
        label = f'Technical studies<span>Compare {count} {icon("arrow")}</span>'
        compare = link(page, hub, label, "ui-dir-hub")
        columns.append(f'<div class="ui-dir-group ui-{case}">{main}{compare}{links}</div>')
    return f"""
<dialog class="ui-directory" aria-labelledby="ui-directory-title">
<div class="ui-dir-head"><h2 id="ui-directory-title">All pages</h2>
<button type="button" class="ui-close" aria-label="Close menu" autofocus>{icon('x')}</button></div>
{link(page, "overview", icon("map") + "Portfolio overview", "ui-dir-overview")}
<div class="ui-dir-cols">{''.join(columns)}</div>
<div class="ui-dir-end">{link(page, BRIEF, icon('brief') + 'Two-page brief')}
<a href="{REPO}">GitHub {icon('external')}</a></div>
</dialog>"""


def masthead(page):
    case = group_of(page)
    brand = link(page, "overview", f'<img alt="" width="30" height="30" src="{href(page, "site/mark.svg")}">Supply chain analytics', "ui-brand")
    nav = "".join(link(page, k, cls="ui-section" + (" is-section" if k == case else ""))
                  for k in ("overview", "inventory", "foundry"))
    pdf = link(page, BRIEF, icon("brief") + "PDF brief", "ui-brief")
    return f"""
<a href="#content" class="ui-skip">Skip to content</a>
<header class="ui-top">
<div class="ui-frame ui-bar">
{brand}
<nav aria-label="Portfolio" class="ui-global">{nav}</nav>
<div class="ui-tools">
{pdf}<a href="{REPO}" class="ui-code">GitHub {icon('external')}</a>
<button type="button" data-directory aria-haspopup="dialog" class="ui-browse"
 aria-keyshortcuts="Control+k Meta+k" title="All pages (Ctrl / ⌘ + K)">{icon('map')}<span>All pages</span></button>
</div></div>
{case_tabs(page, case) if case else ""}
</header>
{directory(page)}
<script src="{href(page, 'site/interactions.js')}" defer></script>"""


def endnav(page):
    case = group_of(page)
    if not case:
        return ""
    hub, *studies = GROUPS[case]
    if page == hub:
        return link(page, case, icon("back") + "Back to " + PAGES[case][1].lower(), "ui-return")
    if page == case:
        heading = link(page, hub, "Compare studies " + icon("arrow"), "ui-hub-link")
        links = "".join(study_link(page, k) for k in studies)
        return (f'<div class="ui-related"><div class="ui-related-head"><h2>Technical studies</h2>'
                f'{heading}</div>{links}</div>')
    siblings = [case, *studies]
    i = siblings.index(page)
    prev = siblings[i-1]
    following = siblings[i+1] if i+1 < len(siblings) else case
    label = "Next study" if following != case else "Back to main case"
    left = link(page, prev, icon("back") + escape(PAGES[prev][1]), "ui-return", f' data-to="{prev}"')
    right = link(page, following, label + " &nbsp; / &nbsp; " + escape(PAGES[following][1]) + icon("arrow"),
                 "ui-next", f' data-to="{following}"')
    return f'<nav class="ui-end" aria-label="Continue exploring">{left}{right}</nav>'


def toolbar(page):
    if page not in LETTERS and page not in GROUPS:
        return ""
    return f"""<div class="ui-viewtools">
<button type="button" data-reset disabled>{icon('reset')}Reset</button>
<button type="button" data-copy>{icon('link')}Copy view</button>
<span class="ui-copy-status" role="status"></span></div>"""


def section(html, key, content):
    pattern = f"<!-- {key} -->.*?<!-- /{key} -->"
    updated, n = re.subn(pattern, lambda m: f"<!-- {key} -->\n{content.strip()}\n<!-- /{key} -->",
                         html, flags=re.S)
    if n != 1:
        raise ValueError(f"Expected one {key} region, found {n}")
    return updated


def render(page, html):
    head = (f'<link rel="icon" type="image/svg+xml" href="{href(page, "site/mark.svg")}">\n'
            f'<link rel="stylesheet" href="{href(page, "site/base.css")}">')
    if page != "overview":
        head += f'\n<link rel="stylesheet" href="{href(page, "site/analysis.css")}">'
    html = section(html, "site-assets", head)
    html = re.sub(r'(<body data-page="[^"]+")(?: data-share="[^"]+")?',
                  lambda m: m[1] + f' data-share="{posixpath.dirname(PAGES[page][0])}/"', html)
    html = section(html, "site-nav", masthead(page))
    if page != "overview":
        html = section(html, "site-end", endnav(page))
    if page in LETTERS or page in GROUPS:
        html = section(html, "view-tools", toolbar(page))
    if page == "overview":
        for case, (_, *studies) in GROUPS.items():
            html = section(html, case + "-links", "\n".join(study_link(page, k) for k in studies))
    return html


def main(check=False):
    for page, (path, _) in PAGES.items():
        for name in [path] + ([TEMPLATES[page]] if page in TEMPLATES else []):
            file = ROOT / name
            current = file.read_text(encoding="utf-8")
            updated = render(page, current)
            if updated != current:
                if check:
                    raise ValueError(f"Refresh the shared navigation in {name}")
                file.write_text(updated, encoding="utf-8", newline="\n")
                print("Updated", name)
    print("Verified shared layout for", len(PAGES), "pages and", len(TEMPLATES), "templates.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
