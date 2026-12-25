"""Offline navigation, artifact and headline checks for the two independent cases."""

import csv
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
                *ROOT.glob("extensions/**/README.md")]
        for doc in docs:
            for link in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
                url = urlsplit(link)
                if not url.scheme and url.path:
                    self.assertTrue((doc.parent / url.path).exists(), (doc.name, link))

    def test_inventory_headline(self):
        rows = {r["rule"]: r for r in records("results/policies.csv")
                if (r["start"], r["gap"], r["risk"], r["ship"]) == ("136", "zero", "20", "1")}
        left, right = rows["P90 blocks"], rows["5 weeks"]
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        for r in (left, right):
            self.assertIn(f'<strong>{float(r["hit95"]):.0%}</strong>', home)
        delta = float(right["wos"]) - float(left["wos"])
        self.assertIn(f"{delta:.2f} weeks of stock", home)

    def test_foundry_headline(self):
        rows = {r["rate"]: r for r in records("foundry/sensitivity.csv")}
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        for r in (rows["0"], rows["2"]):
            self.assertIn(f'<strong>{int(r["worst_die_weeks"]) / 1000:.0f}k</strong>', home)
        quote = int(rows["2"]["premium_usd"]) - int(rows["0"]["premium_usd"])
        benefit = .02 * (int(rows["0"]["worst_die_weeks"]) - int(rows["2"]["worst_die_weeks"]))
        for value in (quote, benefit, benefit - quote):
            self.assertIn(f"${value:,.0f}", home)


if __name__ == "__main__":
    unittest.main()
