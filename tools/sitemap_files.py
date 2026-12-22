"""The sitemaps, split by kind of page, with honest dates (used by tools/build_pages.py).

    sitemap.xml                 the index (robots.txt, Search Console and Bing know this address)
    sitemap-core.xml            the home page, the hubs, the study guides, the blog, the glossary
    sitemap-poets.xml           one entry a poet
    sitemap-works.xml           the long works (contents pages, and works of one part in full)
    sitemap-sections-<n>.xml    their books, cantos and acts
    sitemap-poems-<n>.xml       the poems
Search Console reports indexing file by file, so each kind of page can be followed by itself.

<lastmod>: Google and Bing use it only when it is true, so it is the day the page's CONTENT was
seen to change, never the day of a build. For every address the ledger keeps a hash of the content
(title, text, translator, notes...: what build_pages.py passes to add(), not the HTML, which every
change of the template rewrites) and the date of its last change:
    {"/poem/keats/0/": ["<hash>", ""], "/guide/iliad/": ["<hash>", "2027-01-08"]}
An address first seen when the ledger itself is new gets no date: nobody recorded when it was
written, and a guess would be a false date. An address added later is dated the day it appears.
The ledger lives outside the repository (the build runs in a second copy of it), at LEDGER below;
the environment variable LASTMOD_LEDGER names another file, and "none" switches the dates off (for a
trial build). If its folder does not exist the sitemaps are written without dates.
"""
import datetime
import hashlib
import json
import os

SITE = "https://poetrycodex.com"
LEDGER = os.environ.get("LASTMOD_LEDGER") or r"C:\PoetryCodex\work\lastmod-ledger.json"
CHUNK = 25000          # the limit is 50,000 addresses a file
KINDS = ("core", "poets", "works", "sections", "poems")


class Sitemaps:
    def __init__(self, ledger=LEDGER, today=None):
        self.path = None if ledger.lower() == "none" or not os.path.isdir(os.path.dirname(os.path.abspath(ledger))) else ledger
        self.old = {}
        if self.path and os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as f:
                self.old = json.load(f)          # a damaged ledger must stop the build, not lose the dates
        self.today = today or datetime.date.today().isoformat()
        self.new, self.kinds = {}, {k: [] for k in KINDS}

    def add(self, kind, path, *content):
        """One page: its kind, its path ("/poem/keats/0/") and what it says."""
        raw = json.dumps(content, ensure_ascii=False, sort_keys=True, default=str)
        h = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]
        was = self.old.get(path)
        if was:
            date = was[1] if was[0] == h else self.today
        else:
            date = self.today if self.old else ""
        self.new[path] = [h, date]
        self.kinds[kind].append(path)

    def write(self, root, write, esc):
        """The files, and the ledger. Returns (number of files, of addresses, of dated addresses)."""
        for f in os.listdir(root):
            if f.startswith("sitemap-") and f.endswith(".xml"):
                os.remove(os.path.join(root, f))
        head = '<?xml version="1.0" encoding="UTF-8"?>\n'
        ns = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
        files = []
        for kind in KINDS:
            paths = self.kinds[kind]
            parts = [paths[i:i + CHUNK] for i in range(0, len(paths), CHUNK)]
            numbered = kind in ("sections", "poems")
            for n, part in enumerate(parts, 1):
                name = f"sitemap-{kind}-{n}.xml" if numbered else f"sitemap-{kind}.xml" if n == 1 else f"sitemap-{kind}-{n}.xml"
                rows = []
                for p in part:
                    d = self.new[p][1]
                    rows.append(f"  <url><loc>{esc(SITE + p)}</loc>" + (f"<lastmod>{d}</lastmod>" if d else "") + "</url>")
                write(os.path.join(root, name), f"{head}<urlset {ns}>\n" + "\n".join(rows) + "\n</urlset>\n")
                files.append((name, max((self.new[p][1] for p in part), default="")))
        write(os.path.join(root, "sitemap.xml"), f"{head}<sitemapindex {ns}>\n" + "\n".join(
            f"  <sitemap><loc>{SITE}/{name}</loc>" + (f"<lastmod>{d}</lastmod>" if d else "") + "</sitemap>"
            for name, d in files) + "\n</sitemapindex>\n")
        if self.path:
            with open(self.path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
                json.dump(self.new, f, ensure_ascii=False, separators=(",", ":"))
            os.replace(self.path + ".tmp", self.path)
        return len(files), len(self.new), sum(1 for v in self.new.values() if v[1])
