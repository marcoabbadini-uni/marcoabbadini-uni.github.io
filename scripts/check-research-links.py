"""Check the publication and talk pages offline with python3 scripts/check-research-links.py."""

from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from posixpath import normpath
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
PAGES = ("publications.html", "talks.html")


class PageLinks(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = Counter()
        self.entries = set()
        self.links = []
        self.list_items = []
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        anchor = attrs.get("id")
        if anchor:
            self.ids[anchor] += 1
        if tag == "li":
            self.list_items.append(anchor)
            if anchor:
                self.entries.add(anchor)
        if tag == "a" and attrs.get("href"):
            owner = next((item for item in reversed(self.list_items) if item), None)
            self.links.append((owner, attrs["href"], self.getpos()[0]))

    def handle_endtag(self, tag):
        if tag == "li":
            self.list_items.pop()


def main():
    pages = {name: PageLinks(ROOT / name) for name in PAGES}
    pairs = {name: set() for name in pages}
    errors = []
    for name, page in pages.items():
        for anchor, count in page.ids.items():
            if count > 1:
                errors.append(f"{name}: duplicate id {anchor}")
        for owner, href, line in page.links:
            url = urlsplit(href)
            if url.scheme or url.netloc:
                continue
            target = normpath(unquote(url.path) or name).lstrip("/")
            fragment = unquote(url.fragment)
            if not (ROOT / target).exists():
                errors.append(f"{name}:{line}: missing file {target}")
            if not fragment or target not in pages:
                continue
            if fragment not in pages[target].ids:
                errors.append(f"{name}:{line}: missing anchor {href}")
            if target == name or not owner or fragment not in pages[target].entries:
                continue
            pair = (owner, fragment) if name == "publications.html" else (fragment, owner)
            if pair in pairs[name]:
                errors.append(f"{name}:{line}: duplicate cross-reference to {href}")
            pairs[name].add(pair)

    publications, talks = PAGES
    for source, target in ((publications, talks), (talks, publications)):
        for paper, talk in sorted(pairs[source] - pairs[target]):
            errors.append(f"{target}: missing return link for {paper} / {talk}")
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"Verified {len(pairs[publications])} reciprocal pairs and all local links on both pages.")


if __name__ == "__main__":
    main()
