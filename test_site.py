"""Offline navigation, artifact and headline checks for the two independent cases."""

import csv
import json
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
import re
import unittest

ROOT = Path(__file__).resolve().parent


class Links(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.links = set()
        self.ids = []
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in ("href", "src") and value:
                self.links.add(value)
            elif key == "id":
                self.ids.append(value)


def records(filename):
    with (ROOT / filename).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class Portfolio(unittest.TestCase):
    def test_local_links_and_reachability(self):
        pending = [ROOT / "index.html"]
        seen = set()
        while pending:
            page = pending.pop()
            if page in seen:
                continue
            seen.add(page)
            parsed = Links(page)
            self.assertEqual(len(set(parsed.ids)), len(parsed.ids), f"Duplicate id in {page}")
            for link in parsed.links:
                url = urlsplit(link)
                if url.scheme or url.netloc:
                    continue
                target = (page.parent / url.path).resolve() if url.path else page
                self.assertTrue(target.is_relative_to(ROOT) and target.is_file(), (page, link))
                if target.suffix == ".html":
                    pending.append(target)
                    if url.fragment:
                        self.assertIn(url.fragment, Links(target).ids)
        for path in ("inventory", "foundry", "extensions", "extensions/launch",
                     "extensions/statistical", "extensions/timesfm", "foundry/studies",
                     "foundry/studies/allocation", "foundry/studies/risk"):
            self.assertIn(ROOT / path / "index.html", seen)
        home = Links(ROOT / "index.html")
        self.assertTrue({"inventory/index.html", "foundry/index.html",
                         "extensions/index.html", "foundry/studies/index.html"} <= home.links)

    def test_repository_links(self):
        docs = [ROOT / "README.md", ROOT / "METHODS.md", ROOT / "inventory/README.md",
                ROOT / "foundry/README.md", *ROOT.glob("foundry/studies/**/README.md"),
                *ROOT.glob("extensions/**/README.md"), ROOT / "site/README.md"]
        for doc in docs:
            for link in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
                url = urlsplit(link)
                if not url.scheme and url.path:
                    self.assertTrue((doc.parent / url.path).exists(), (doc.name, link))

    def test_visible_home_index(self):
        # Do not count destinations hidden in the global navigation dialog.
        html = (ROOT / "index.html").read_text(encoding="utf-8").split("<main")[1]
        cases = re.findall(r'<article id="([^"]+)"[^>]*>(.*?)</article>', html, flags=re.S)
        self.assertEqual([k for k, _ in cases], ["inventory", "foundry"])
        for (name, body), prefix, studies in zip(
                cases, ("extensions", "foundry/studies"),
                (("statistical", "timesfm", "launch"), ("allocation", "risk"))):
            self.assertIn(f'href="{name}/index.html"', body)
            self.assertIn(f'href="{prefix}/index.html"', body)
            self.assertIn("Technical studies", body)
            self.assertNotIn("<details", body)
            for study in studies:
                self.assertIn(f'href="{prefix}/{study}/index.html"', body)

    def test_shared_navigation_is_current(self):
        subprocess.run([sys.executable, str(ROOT / "site/layout.py"), "--check"],
                       check=True, capture_output=True)
        home = ROOT / "index.html"
        pages = [home] + [ROOT / name / "index.html" for name in (
            "inventory", "extensions", "extensions/statistical", "extensions/timesfm",
            "extensions/launch", "foundry", "foundry/studies",
            "foundry/studies/allocation", "foundry/studies/risk")]
        for page in pages:
            html = page.read_text(encoding="utf-8")
            menu = html.split("<dialog")[1].split("</dialog>")[0]
            dest = {(page.parent / urlsplit(url).path).resolve()
                    for url in re.findall(r'href="([^"]+)"', menu)
                    if not urlsplit(url).scheme}
            self.assertTrue(set(pages) <= dest, page)
            self.assertEqual(menu.count('aria-current="page"'), 1)
            if page != home:
                tabs = html.split('class="ui-frame ui-tabs"')[1].split("</nav>")[0]
                self.assertEqual(tabs.count('aria-current="page"'), 1)
            self.assertEqual("data-reset" in html, "data-copy" in html)

    def test_inventory_comparison(self):
        rows = {r["rule"]: r for r in records("results/policies.csv")
                if (r["start"], r["gap"], r["risk"], r["ship"]) == ("136", "zero", "20", "1")}
        left, right = rows["P90 blocks"], rows["5 weeks"]
        html = (ROOT / "inventory/index.html").read_text(encoding="utf-8")
        model = json.loads(html.split("const data=")[1].split(";\n")[0])
        self.assertEqual(len(model["rows"]), len(records("results/policies.csv")))
        for row in (left, right):
            chosen = next(r for r in model["rows"] if r["rule"] == row["rule"]
                          and r["start"] == 136 and r["risk"] == 20 and r["gap"] == "zero" and r["ship"] == 1)
            for field in ("wos", "hit95", "fill"):
                self.assertAlmostEqual(chosen[field], float(row[field]), places=6)
        summary = (ROOT / "README.md").read_text(encoding="utf-8")
        for row in (left, right):
            self.assertIn(f'{float(row["hit95"]):.0%}', summary)
        delta = float(right["wos"]) - float(left["wos"])
        self.assertIn(f"{delta:.2f} extra weeks", summary)

    def test_foundry_comparison(self):
        rows = {r["rate"]: r for r in records("foundry/sensitivity.csv")}
        html = (ROOT / "foundry/index.html").read_text(encoding="utf-8")
        model = json.loads(html.split("const model=")[1].split(";\n")[0])
        for key, rate in (("Min. spend", "0"), ("Selected", "2")):
            actual = model["plans"][key]
            self.assertEqual(actual["premium_usd"], int(rows[rate]["premium_usd"]))
            self.assertEqual(actual["worst_die_weeks"], int(rows[rate]["worst_die_weeks"]))
        quote = int(rows["2"]["premium_usd"]) - int(rows["0"]["premium_usd"])
        benefit = .02 * (int(rows["0"]["worst_die_weeks"]) - int(rows["2"]["worst_die_weeks"]))
        for value in (quote, benefit, benefit - quote):
            self.assertIn(f"${value:,.0f}", html)


if __name__ == "__main__":
    unittest.main()
