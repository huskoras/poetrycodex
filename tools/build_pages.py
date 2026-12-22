#!/usr/bin/env python3
"""
Build a real HTML page for every poem, poet and long work, plus sitemap.xml.

The archive itself is a single-page app whose addresses look like
/#/poem/blake/27. Search engines index addresses, not hash fragments, so the
app alone would only ever show Google the home page. These generated pages
give each poem, poet and work an address of its own, with the full text in the
HTML, and describe it to search engines with schema.org data (JSON-LD).

Output (all regenerated; do not edit by hand):
    poem/<poet-slug>/<n>/index.html   — /poem/blake/27/
    poet/<poet-slug>/index.html       — /poet/blake/ (also for poets with works only)
    poet/index.html                   — /poet/: every poet, earliest first (the home footer links here)
    work/<work-slug>/index.html       — /work/iliad-butler/   (contents)
    work/<work-slug>/<i>/index.html   — /work/iliad-butler/0/ (one book, canto, part)
    guide/<group>/index.html          — /guide/iliad/: one study guide in full (data/guides/<group>.json)
    guide/index.html                  — /guide/: every study guide, by tradition (the footer links here)
    blog/index.html, blog/<slug>/     — the editors' articles (data/blog/<slug>.md)
    eras/index.html, eras/<slug>/     — the traditions (data/eras.json, data/era-art.json); the images of
                                        eras/ stay where they are
    work/index.html, poem/index.html  — every long work by kind; famous poems (data/famous.json)
    about/, glossary/, glossary/<t>/  — about the Codex; the glossary (data/glossary.json)
                                        (these hubs are written by tools/hub_pages.py)
    index.html                        — its description, counts and "Explore" links only
    sitemap.xml + sitemap-<kind>.xml  — tools/sitemap_files.py
    llms.txt                          — the site described for AI assistants, from the guides, blog and works
    404.html                          — shown for any address that does not exist

A long work of one part is printed whole at /work/<slug>/, and /work/<slug>/0/ redirects there.
What a page calls a poem ("Sonnet 18: Shall I compare thee…") comes from tools/page_names.py; the wide
link-preview images (og/) from tools/make_share_images.py.

A retired poem (one with "dupOf", see build_index.py) gets no page of its own: its address
gets a small redirect page (meta refresh + canonical + a plain link) to the text it is a copy
of, and it is left out of the sitemap, the poet's list, Previous / Next and "More by". A merged
poet ("mergedInto") gets the same at /poet/<slug>/, pointing at the poet it was merged into.

A reader who lands on one of these pages gets the poem in full, with a link
into the archive for the rest of the experience. Run after any content change:

    python tools/build_index.py && python tools/build_pages.py && python tools/verify_split.py
"""
import html
import io
import json
import os
import re
import shutil
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from textlang import LANG_CODES, lang_code, needs_dir_auto  # noqa: E402  (a poem's language and writing direction)
from page_names import Names, first_line, tidy  # noqa: E402  (what a page calls a poem)
from sitemap_files import Sitemaps  # noqa: E402
import build_suggest  # noqa: E402  (the title of a group of translations, as the app's search gives it)
import hub_pages  # noqa: E402  (eras/, work/, poem/, about/, glossary/, the home page's links)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://poetrycodex.com"
# Public Domain Mark: every text in the archive is out of copyright.
LICENSE = "https://creativecommons.org/publicdomain/mark/1.0/"


def load_json(name, default):
    """A file of data/ that may be missing (another tool or an editor writes it)."""
    try:
        with io.open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


# ---------- link-preview images ----------
# (address, width, height, description, wide): a poet's portrait, else the tradition's wide image
# (og/<era-slug>.jpg, tools/make_share_images.py), else the general one.
SHARE_IMAGE = (SITE + "/og/poetry-codex.jpg", 1200, 630, "Poetry Codex: the world’s poetry, from Gilgamesh to the moderns", True)


def jpeg_size(path):
    """(width, height) of a JPEG, read from its header; None when there is no such file."""
    try:
        with open(path, "rb") as f:
            b = f.read()
    except OSError:
        return None
    i = 2
    while i + 9 < len(b):
        if b[i] != 0xFF or b[i + 1] in (0xFF, 0x00):
            i += 1
        elif 0xC0 <= b[i + 1] <= 0xCF and b[i + 1] not in (0xC4, 0xC8, 0xCC):
            return int.from_bytes(b[i + 7:i + 9], "big"), int.from_bytes(b[i + 5:i + 7], "big")
        else:
            i += 2 + int.from_bytes(b[i + 2:i + 4], "big")
    return None


def era_image(category):
    slug = hub_pages.era_slug(category)
    if slug and os.path.exists(os.path.join(ROOT, "og", slug + ".jpg")):
        return (f"{SITE}/og/{slug}.jpg", 1200, 630, f"{category} poetry at the Poetry Codex", True)
    return SHARE_IMAGE


def css_version():
    """The styles.css cache-buster index.html uses, so static pages never load a stale stylesheet."""
    shell_html = io.open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    m = re.search(r"styles\.css\?v=(\d+)", shell_html)
    return m.group(1) if m else "1"


CSS_V = css_version()

# The web fonts are served from this site (/fonts/, @font-face at the top of styles.css, with
# font-display: swap, so the text shows at once and takes the web font when it arrives). As in
# index.html, only the reading text's face (Fraunces, latin) is asked for at once.
FONTS = '<link rel="preload" as="font" type="font/woff2" href="/fonts/fraunces-normal-latin.woff2" crossorigin />'


# The reader's "Aa" choices in the app (text size, light/dark: localStorage pc-text /
# pc-theme), applied before the page draws, exactly as the script in index.html does.
VIEW_PREFS = ('<script>'+'window.pcSetTheme=function(n){var d=document.documentElement;d.dataset.theme=n;try{localStorage.setItem("pc-theme",n)}catch(e){}document.querySelectorAll(".rt-panel [data-theme]").forEach(function(b){b.setAttribute("aria-pressed",String(b.dataset.theme===n))})};window.pcToggleTheme=function(){var d=document.documentElement,c=d.dataset.theme||(matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"),n=c==="dark"?"light":"dark";d.dataset.theme=n;try{localStorage.setItem("pc-theme",n)}catch(e){}document.querySelectorAll(".rt-panel [data-theme]").forEach(function(b){b.setAttribute("aria-pressed",String(b.dataset.theme===n))})};'+'try{var d=document.documentElement,t=localStorage.getItem("pc-theme"),'
              's=localStorage.getItem("pc-text");if(t==="light"||t==="dark")d.dataset.theme=t;'
              'if(s==="l"||s==="xl")d.dataset.text=s}catch(e){}</script>')


def esc(s):
    return html.escape("" if s is None else str(s), quote=True)  # a year stored as a number must not stop the build


def trimmed_lines(text):
    return [line.strip() for line in (text or "").split("\n") if line.strip()]


def is_prose(text, translator):
    """Prose translations, printed as prose in their source editions. Either one paragraph
    per line (Gordon's riddles, Kennedy's Cynewulf, Chodzko, Wharton's Sappho: most of the
    text in lines over 200 characters) or hard-wrapped at about 70 characters (Butler's
    Homer, Riley's Ovid, Southey's Cid, Evelyn-White's Hymns, Weston's Gawain: most lines
    start in lower case, which verse of this period almost never does; Gummere's Beowulf
    does too, but its lines are short). Same rule as isProse in app.js."""
    if not (translator or "").strip():
        return False
    lines = trimmed_lines(text)
    total = sum(len(line) for line in lines)
    if not total:
        return False
    if sum(len(line) for line in lines if len(line) > 200) / total >= 0.5:
        return True
    if len(lines) < 2:
        return False
    lengths = sorted(len(line) for line in lines)
    lower = sum(1 for line in lines if re.match(r"[a-z]", line)) / len(lines)
    return lower >= 0.5 and lengths[len(lines) // 2] >= 55


def prose_paras(text):
    """Hard-wrapped lines joined back into paragraphs, as proseHTML in app.js does: a line
    well short of the text's usual width (or a one-line paragraph over 200 characters)
    ends a paragraph."""
    lengths = sorted(len(line) for line in trimmed_lines(text))
    width = lengths[int(len(lengths) * 0.9)] if lengths else 0
    paras = []
    for stanza in re.split(r"\n\s*\n", text or ""):
        cur = []
        for line in trimmed_lines(stanza):
            cur.append(line)
            if len(line) > 200 or len(line) < width - 15:
                paras.append(" ".join(cur))
                cur = []
        if cur:
            paras.append(" ".join(cur))
    return paras


def para_html(text, prose=False):
    """Stanzas become paragraphs and each line its own block, as poemHTML in app.js does:
    styles.css gives a wrapped line a hanging indent, and leading spaces keep the poem's
    indentation. The <br> after each line is hidden by the stylesheet but keeps lines apart
    in reader modes and plain-text copies. Prose translations are plain paragraphs."""
    if prose:
        return "\n".join("<p>" + esc(p) + "</p>" for p in prose_paras(text))
    stanzas = [s for s in re.split(r"\n\s*\n", text or "") if s.strip()]
    return "\n".join(
        '<p class="stanza">' + "".join(
            '<span class="ln">' + esc(line.rstrip()) + "</span><br>"
            for line in s.split("\n") if line.strip()) + "</p>"
        for s in stanzas
    )


ARGUMENT = re.compile(r"(the\s+)?argument\b", re.I)


def verse_lines(text):
    """The lines of verse, counted as the app's "Line numbers" switch numbers them (poemHTML
    in app.js): headings with no lower-case letter ("BOOK I.", "12") and Arguments (a stanza
    opening "Argument", or the stanza after a heading that is only "THE ARGUMENT.") are left out."""
    n, skip_next = 0, False
    for st in re.split(r"\n\s*\n", text or ""):
        ls = [line for line in st.split("\n") if line.strip()]
        if not ls:
            continue
        first = ls[0].strip()
        argument = skip_next or bool(ARGUMENT.match(first))
        skip_next = bool(ARGUMENT.match(first)) and len(ls) == 1
        if not argument:
            n += sum(1 for line in ls if any(unicodedata.category(ch) == "Ll" for ch in line))
    return n


def part_size(text, translator):
    """How long a book or canto is, for a contents list: "about 540 lines" for verse (exact
    under 100), "38 paragraphs" for a prose translation, as partSize in app.js says it from
    the counts build_index.py stores (`lines`, `prose`, `paras`)."""
    if is_prose(text, translator):
        n = len(prose_paras(text))
        return f"{n} paragraph" + ("" if n == 1 else "s")
    n = verse_lines(text)
    if n < 100:
        return f"{n} line" + ("" if n == 1 else "s")
    return f"about {int(n / 10 + 0.5) * 10} lines"   # rounds .5 up, as Math.round does


def text_block(text, translator, lang_attr=""):
    """The poem's text, plus a short note under a prose translation."""
    prose = is_prose(text, translator)
    note = ('\n      <p class="prose-note">This translation is printed as prose in its source edition.</p>'
            if prose else "")
    return (f'<div class="poem-text{" is-prose" if prose else ""}"{lang_attr}>\n'
            f'{para_html(text, prose)}\n      </div>{note}')


def source_line(p):
    """'Translated by … · From <book>' under the author line, as the app shows it."""
    parts = []
    tr = (p.get("translator") or "").strip()
    co = (p.get("collection") or "").strip()
    if tr:
        parts.append(re.sub(r"^trans\.\s*", "Translated by ", tr, flags=re.I))
    if co:
        parts.append("From " + co)
    return f'<p class="detail-source">{esc(" · ".join(parts))}</p>' if parts else ""


_SOURCES = {}


def sources_of(slug):
    """data/sources/<slug>.json from tools/build_sources.py ({} when the poet has none)."""
    if slug not in _SOURCES:
        path = os.path.join(ROOT, "data", "sources", f"{slug}.json")
        try:
            _SOURCES[slug] = json.load(io.open(path, encoding="utf-8"))
        except (OSError, ValueError):
            _SOURCES[slug] = {}
    return _SOURCES[slug]


def book_source(src):
    """'Source: <the printed book>. Digital text: <where>.' as the app shows it.
    src['line'] is HTML made by build_sources.py (titles in <i>, the rest escaped)."""
    return ""   # the owner asked (17 Oct 2026) that the source books not be shown on the pages
    if not src:
        return ""
    txt = ""
    if src.get("text"):
        t = esc(src["text"])
        txt = f' Digital text: <a href="{esc(src["url"])}" rel="noopener">{t}</a>.' if src.get("url") else f" Digital text: {t}."
    unsure = "" if src.get("sure") else ' <span class="bs-note">(details from catalogue records, not yet checked against the title page)</span>'
    return f'<p class="book-source"><span class="bs-label">Source</span> {src["line"]}.{txt}{unsure}</p>'


def poem_source(slug, p):
    for x in sources_of(slug).get("poems") or []:
        if x.get("c") == (p.get("collection") or "") and x.get("t") == (p.get("translator") or ""):
            return x
    return None


def bio_html(para):
    """Bios carry <em> for titles (the app renders them as HTML); keep only that tag."""
    return esc(para).replace("&lt;em&gt;", "<em>").replace("&lt;/em&gt;", "</em>")


def plain(s):
    return re.sub(r"<[^>]+>", "", s or "")


def translated_by(tr):
    """'trans. Samuel Butler (1898)' -> 'translated by Samuel Butler (1898)'."""
    return re.sub(r"^trans\.\s*", "translated by ", (tr or "").strip(), flags=re.I)


def translator_names(tr):
    """'trans. Cosette Faust Newton & Stith Thompson (1918)' -> the two names.
    Anything after the name (a date, a book title, 'in Cook & Tinker…') is dropped."""
    name = re.sub(r"^trans\.\s*", "", (tr or "").strip(), flags=re.I)
    name = name.split("(")[0].split(",")[0].strip()
    return [n.strip() for n in re.split(r"\s+(?:&|and)\s+", name) if n.strip()]


# ---------- citation (plain text, as "Cite this poem" in app.js words it) ----------
# Surname first, as both styles want. Titles (Sir) are dropped; names with no surname to
# invert (Homer, Yunus Emre, "Anonymous (Old English)") stay as written. Keep in step with
# CITE_NAMES / citeName / citations in app.js.
CITE_NAMES = {
    "Alfred, Lord Tennyson": "Tennyson, Alfred, Lord",
    "Lord Byron": "Byron, George Gordon, Lord",
    "Dante Alighieri": "Dante Alighieri",
    "Jean de La Fontaine": "La Fontaine, Jean de",
    "William Drummond of Hawthornden": "Drummond, William, of Hawthornden",
    "Abu al-Ala al-Ma'arri": "al-Ma'arri, Abu al-Ala",
    "Yunus Emre": "Yunus Emre", "Namık Kemal": "Namık Kemal", "Şeyh Galip": "Şeyh Galip",
}


def cite_name(name):
    name = (name or "").strip()
    if name in CITE_NAMES:
        return CITE_NAMES[name]
    if re.search(r"[()]|^anonymous|\bpoets?$", name, re.I):
        return name
    person_part, _, rest = name.partition(",")          # "Henry Howard, Earl of Surrey"
    rest = rest.lstrip()
    parts = re.sub(r"^Sir\s+", "", person_part).split()
    if len(parts) < 2:
        return name
    return parts[-1] + ", " + " ".join(parts[:-1]) + (", " + rest if rest else "")


def cite_end(s):
    """One closing full stop: none after ? or !, and a stray trailing comma or colon in the
    data ("Ad Amicum Litigantem,") gives way to it."""
    s = re.sub(r"[\s,;:]+$", "", s or "")
    return s if re.search(r"[.?!]$", s) else s + "."


# The access date is the reader's, not the build's: a tiny script writes today's date into
# each entry. Without JavaScript the entries simply have none (both styles allow that).
CITE_DATE_JS = (
    '<script>(function(){var d=new Date(),M=["Jan.","Feb.","Mar.","Apr.","May","June","July",'
    '"Aug.","Sept.","Oct.","Nov.","Dec."],L=["January","February","March","April","May","June",'
    '"July","August","September","October","November","December"];'
    'document.querySelectorAll(".cite-acc").forEach(function(s){s.textContent=s.getAttribute("data-style")==="mla"'
    '?" Accessed "+d.getDate()+" "+M[d.getMonth()]+" "+d.getFullYear()+"."'
    ':" Accessed "+L[d.getMonth()]+" "+d.getDate()+", "+d.getFullYear()+".";});})();</script>'
)


def cite_block(author, path, title="", work="", translator=""):
    """MLA (9th ed.) and Chicago entries for a poem (`title`) or a part of a long work
    (`work`, plus the part's `title` when the work has several), on the permanent address."""
    url = SITE + path
    tr = re.sub(r"\s*\([^)]*\)\s*$", "", (translator or "").strip())
    tr = re.sub(r"\s*&\s*", " and ", re.sub(r"^trans\.\s*", "", tr, flags=re.I))
    by = f" Translated by {esc(tr)}." if tr else ""
    if not work:
        what = f"“{esc(cite_end(title))}”"
    elif title and title != work:
        what = f"<i>{esc(work)}</i>, {esc(cite_end(title))}"
    else:
        what = f"<i>{esc(cite_end(work))}</i>"
    lead = f"{esc(cite_end(cite_name(author)))} {what}{by}"
    mla = (f'{lead} <i>Poetry Codex</i>, {esc(url.replace("https://", ""))}.'
           '<span class="cite-acc" data-style="mla"></span>')
    chicago = f'{lead} Poetry Codex.<span class="cite-acc" data-style="chicago"></span> {esc(url)}.'
    label = "Cite this text" if work else "Cite this poem"
    entries = "".join(
        f'\n        <div class="cite-entry"><p class="cite-style">{style}</p><p class="cite-text">{text}</p></div>'
        for style, text in (("MLA", mla), ("Chicago", chicago)))
    return (f'<details class="cite-static">\n'
            f'      <summary class="section-label">{label}</summary>\n'
            f'      <div class="cite-box">{entries}\n      </div>\n'
            f'      {CITE_DATE_JS}\n'
            f'      </details>')


def text_lang(category, translator, language=None):
    """The language a text is in: a translation is English; an original with a `language`
    (AGENTS.md rule 3d: on the poem or its poet; tools/textlang.py) is in that language;
    Turkish and Ottoman poems in the original are Turkish; everything else is English."""
    if (translator or "").strip():
        return "en"
    if language and lang_code(language):
        return lang_code(language)
    return "tr" if category == "Turkish & Ottoman" else "en"


def lang_attrs(lang, text="", language=None):
    """' lang="…"' for a text not in English, and, for a poem that has a `language` field
    (the new world originals, rule 3d), dir="auto" when that language or the text is right to
    left (the browser then sets each block from its first letter), as langAttr in app.js.
    Poems without the field keep exactly the markup they had (a changed page is a paid R2
    write: the owner's rule of 22 Oct 2026)."""
    rtl = bool(language) and needs_dir_auto(lang, text)
    return (f' lang="{lang}"' if lang != "en" else "") + (' dir="auto"' if rtl else "")


def share_image(poet):
    size = poet.get("portrait") and jpeg_size(os.path.join(ROOT, poet["portrait"]))
    if size:
        return (f"{SITE}/{poet['portrait']}", size[0], size[1], f"Portrait of {poet['name']}", False)
    return era_image(poet.get("category"))


def person(name, slug):
    return {"@type": "Person", "name": name, "url": f"{SITE}/poet/{slug}/"}


def creative_work(name, url, author, translator, lang, kind="CreativeWork", genre="Poetry", **extra):
    """schema.org description of one text: what it is, who wrote it, that it is free and public domain."""
    d = {"@type": kind, "genre": genre, "name": name, "author": author,
         "inLanguage": lang, "isAccessibleForFree": True, "license": LICENSE, "url": url}
    names = translator_names(translator)
    if names:
        d["translator"] = [{"@type": "Person", "name": n} for n in names]
    d.update(extra)
    return d


def breadcrumbs(*trail):
    """Home › … › this page. Each step is (name, url); the last step has no url."""
    items = [("Poetry Codex", SITE + "/")] + list(trail)
    return {"@type": "BreadcrumbList", "itemListElement": [
        dict({"@type": "ListItem", "position": i, "name": name}, **({"item": url} if url else {}))
        for i, (name, url) in enumerate(items, 1)]}


def crumbs(*trail):
    """The same trail as a line of links at the top of the page (the page itself is its heading)."""
    links = [f'<a href="{esc(url)}">{esc(name)}</a>' for name, url in (("Poetry Codex", "/"),) + trail]
    return '<nav class="crumbs" aria-label="Breadcrumb">' + ' <span aria-hidden="true">›</span> '.join(links) + "</nav>"


def era_step(category):
    """The tradition's step in a trail: [("Romantic", "/eras/romantic/")], [] when it has no page."""
    slug = hub_pages.era_slug(category)
    return [(category, f"/eras/{slug}/")] if slug else []


def absolute(trail):
    return [(name, SITE + url) for name, url in trail]


def cut(s, n=300):
    """A description, cut at a word."""
    s = tidy(s)
    return s if len(s) <= n else s[:n - 1].rsplit(" ", 1)[0].rstrip(" ,;:—-") + "…"


def ld_json(*nodes):
    data = json.dumps({"@context": "https://schema.org", "@graph": list(nodes)},
                      ensure_ascii=False, separators=(",", ":"))
    return '<script type="application/ld+json">' + data.replace("</", "<\\/") + "</script>"


# The app's search box in the top bar, as a plain form: "/?q=…" opens the archive searched
# (app.js turns it into "#/poems?q=…"), so it works without any script on the page.
SEARCH_FORM = (
    '<form class="tb-search search-form" action="/" method="get" role="search" autocomplete="off">'
    '<input class="search-input" type="search" name="q" placeholder="Poem or poet…" aria-label="Search" />'
    '<button type="submit" aria-label="Search"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" '
    'stroke="currentColor" stroke-width="2.2"><circle cx="11" cy="11" r="7"/>'
    '<line x1="21" y1="21" x2="16.65" y2="16.65"/></svg></button></form>'
)


# Share and text size on the static pages: two small buttons under the heading (TOOLS), and before
# printing the folded citation is opened, since a printed text closes with it (styles.css).
TOOLS = ('<p class="page-tools"><button type="button" class="ln-toggle" onclick="pcShare(this)">Share</button> '
         '<button type="button" class="ln-toggle" onclick="pcText()" aria-label="Text size: larger, larger still, standard">'
         'Text size</button></p>')
PAGE_JS = (
    '<script>function pcShare(b){var l=document.querySelector("link[rel=canonical]"),u=l?l.href:location.href,'
    't=document.title;function done(){b.textContent="Link copied";setTimeout(function(){b.textContent="Share"},2500)}'
    'if(navigator.share)navigator.share({title:t,url:u}).catch(function(){});'
    'else if(navigator.clipboard)navigator.clipboard.writeText(u).then(done);else prompt("Copy this address",u)}'
    'function pcText(){var d=document.documentElement,n={"":"l",l:"xl",xl:""}[d.dataset.text||""]||"";'
    'if(n)d.dataset.text=n;else delete d.dataset.text;try{if(n)localStorage.setItem("pc-text",n);'
    'else localStorage.removeItem("pc-text")}catch(e){}}'
    'addEventListener("beforeprint",function(){document.querySelectorAll("details.cite-static").forEach('
    'function(x){x.open=true})})</script>')


def shell(title, description, canonical, body, og_type="article", image=SHARE_IMAGE, ld=""):
    if canonical:
        src, wide_px, high_px, alt, wide = image
        meta = f"""<link rel="canonical" href="{esc(canonical)}" />
  <meta name="robots" content="max-image-preview:large" />
  <meta property="og:type" content="{og_type}" />
  <meta property="og:site_name" content="Poetry Codex" />
  <meta property="og:title" content="{esc(title)}" />
  <meta property="og:description" content="{esc(description)}" />
  <meta property="og:url" content="{esc(canonical)}" />
  <meta property="og:image" content="{esc(src)}" />
  <meta property="og:image:width" content="{wide_px}" />
  <meta property="og:image:height" content="{high_px}" />
  <meta property="og:image:alt" content="{esc(alt)}" />
  <meta name="twitter:card" content="{'summary_large_image' if wide else 'summary'}" />
  {ld}"""
    else:  # the 404 page: nothing there for a search engine to keep
        meta = '<meta name="robots" content="noindex" />'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(title)}{'' if 'Poetry Codex' in title else ' · Poetry Codex'}</title>
  <meta name="description" content="{esc(description)}" />
  {meta}
  <link rel="icon" href="/favicon.ico" sizes="any" />
  <link rel="icon" href="/favicon-32.png" type="image/png" sizes="32x32" />
  {FONTS}
  {VIEW_PREFS}
  <link rel="stylesheet" href="/styles.css?v={CSS_V}" />
</head>
<body>
  <a class="skip-link" href="#main">Skip to the text</a>
  <header class="site-head">
    <div class="topbar">
      <div class="topbar-inner has-search">
        <a class="tb-brand" href="/"><img src="/coin-68.webp" alt="" width="34" height="34" /><span>Poetry&nbsp;Codex</span></a>
        <nav class="tb-nav">
          <a href="/poem/">Poems</a>
          <a href="/poet/">Poets</a>
          <a href="/eras/">Eras</a>
          <a href="/work/">Works</a>
          <a href="/guide/">Guides</a>
        </nav>
        {SEARCH_FORM}
        <div class="tb-display" role="group" aria-label="Display"><span class="tb-display-l" aria-hidden="true">Display</span><span class="tb-display-opts"><button type="button" class="tb-disp tb-disp-light" onclick="pcSetTheme('light')" aria-label="Light display" title="Light"><svg width="19" height="19" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.6" fill="currentColor"/><path d="M12 2.2v2.6M12 19.2v2.6M4.1 4.1l1.85 1.85M18.05 18.05l1.85 1.85M2.2 12h2.6M19.2 12h2.6M4.1 19.9l1.85-1.85M18.05 5.95l1.85-1.85" stroke="currentColor" stroke-width="2" stroke-linecap="round" fill="none"/></svg></button><span class="tb-disp-sep" aria-hidden="true"></span><button type="button" class="tb-disp tb-disp-dark" onclick="pcSetTheme('dark')" aria-label="Dark display" title="Dark"><svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><path d="M20.5 14.2A8.5 8.5 0 1 1 9.8 3.5a6.8 6.8 0 0 0 10.7 10.7z" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/></svg></button></span></div>
      </div>
    </div>
  </header>
  <main class="static-page" id="main">
{body}
  </main>
  <footer class="site-foot">
    <div class="foot-bar">
      <span>© 2026 Poetry Codex. All texts are in the public domain.</span>
      <span class="foot-privacy"><a href="/">Open the full archive</a> · <a href="/poem/">Famous poems</a> · <a href="/poet/">All poets, earliest first</a> · <a href="/eras/">Traditions</a> · <a href="/work/">Epics, plays and long works</a> · <a href="/guide/">Study guides</a> · <a href="/glossary/">Glossary</a> · <a href="/blog/">Blog</a> · <a href="/about/">About</a> · <a href="/privacy/">Privacy</a> · <a href="/terms/">Terms</a> · <a href="mailto:admin@poetrycodex.com">admin@poetrycodex.com</a></span>
    </div>
  </footer>
  {PAGE_JS if canonical else ""}
</body>
</html>
"""


def dates_span(poet):
    """The poet's dates after the byline, as the app shows them (empty when unknown)."""
    d = (poet or {}).get("dates") if isinstance(poet, dict) else None
    return f' <span class="detail-dates">{esc(d)}</span>' if d else ""


MORE_BY = 5


def more_by(poet, poems, n, author, names):
    """Up to MORE_BY links to other poems by the same poet, spread through their list and the
    same on every build (the poems either side are already linked as Previous / Next)."""
    shown = [j for j in range(len(poems)) if live(poems, j)]
    others = [j for j in shown if abs(j - n) > 1] or [j for j in shown if j != n]
    if not others:
        return ""
    k = min(MORE_BY, len(others))
    step = len(others) / k
    start = (n * 7919) % len(others)
    picks = sorted({others[(start + int(i * step)) % len(others)] for i in range(k)})
    items = []
    for j in picks:
        q = poems[j]
        lang = text_lang(poet.get("category"), q.get("translator"), q.get("language") or poet.get("language"))
        la = lang_attrs(lang, q["title"], q.get("language") or poet.get("language"))
        items.append(f'<li><a href="/poem/{poet["slug"]}/{j}/"><span class="pl-title"{la}>{esc(names.full(j))}</span></a></li>')
    return (f'<section class="poet-poems more-by"><h2>More by {esc(author)}</h2>'
            f'<ul class="poem-links">{"".join(items)}</ul></section>')


def read_notes(*path):
    """The editors' notes in data/glosses/<path>, [] when the text has none."""
    notes = load_json("/".join(("glosses",) + path), [])
    return notes if isinstance(notes, list) else []


def note_sources(x):
    out = []
    for s in x.get("sources") or []:
        if s.get("cite"):
            cite = esc(s["cite"])
            out.append(f'<a href="{esc(s["url"])}" rel="noopener">{cite}</a>' if s.get("url") else cite)
    return "; ".join(out)


def note_paras(text):
    return "".join(f"<p>{esc(t.strip())}</p>" for t in re.split(r"\n\s*\n", text or "") if t.strip())


def poem_notes_html(slug, n):
    """The editors' study notes on a poem (data/glosses/poems/<slug>/<n>.json), as a plain list
    under the text, so that search engines and readers without scripts see them too."""
    items = []
    for x in read_notes("poems", slug, f"{n}.json"):
        src = note_sources(x)
        items.append(f'<li><p class="sn-head"><strong>{esc(x.get("title", ""))}</strong>'
                     f'{" <span class=sn-ref>" + esc(x.get("ref", "")) + "</span>" if x.get("ref") else ""}</p>'
                     f'{note_paras(x.get("body") or x.get("short", ""))}'
                     f'{"<p class=sn-src>" + src + "</p>" if src else ""}</li>')
    if not items:
        return ""
    return ('<section class="static-notes"><h2 class="section-label">Study notes by the editors</h2><ol class="sn-list">'
            + "".join(items) + "</ol></section>")


def work_notes_html(slug, i, title):
    """The editors' line notes on a book of a long work (data/glosses/<work>/<i>.json), the same that
    the app opens from the underlined words. A book of Homer has thirty: each shows its title, its
    lines and its point, and opens for the full note and its sources."""
    notes = read_notes(slug, f"{i}.json")
    if not notes:
        return ""
    by_id = {x.get("id"): x for x in notes}
    items = []
    for x in notes:
        ref = f' <span class="sn-ref">{esc(x["ref"])}</span>' if x.get("ref") else ""
        short = f'<p class="sn-short">{esc(x["short"])}</p>' if x.get("short") else ""
        greek = f'<p class="sn-greek">{esc(x["greek"])}</p>' if x.get("greek") else ""
        see = [by_id[k] for k in x.get("see") or [] if k in by_id]
        see = ('<p class="sn-src">See also: ' + ", ".join(
            f'<a href="#note-{esc(y["id"])}">{esc(y.get("title", ""))}</a>' for y in see) + "</p>") if see else ""
        src = note_sources(x)
        src = f'<p class="sn-src">Sources: {src}</p>' if src else ""
        full = f'<details><summary>Read the note</summary>{greek}{note_paras(x.get("body"))}{see}{src}</details>' if x.get("body") else ""
        items.append(f'<li id="note-{esc(x.get("id", ""))}"><p class="sn-head"><strong>{esc(x.get("title", ""))}</strong>{ref}</p>'
                     f"{short}{full}</li>")
    n = len(notes)
    return (f'<section class="static-notes work-notes" id="notes"><h2 class="gd-h">Notes on {esc(title)}</h2>'
            f'<p class="sn-intro">{n} study note{"" if n == 1 else "s"} by the editors, in the order of the text.</p>'
            f'<ol class="sn-list">{"".join(items)}</ol></section>')


DUP_TARGET = re.compile(r"^(?:([\w-]+)/(\d+)|work:([\w-]+)#(\d+))$")


def dup_path(value):
    """The site path of a dupOf target: /poem/<slug>/<n>/ or /work/<slug>/<i>/ (None if malformed)."""
    m = DUP_TARGET.match(value or "")
    if not m:
        return None
    return f"/poem/{m.group(1)}/{m.group(2)}/" if m.group(1) else part_path(m.group(3), int(m.group(4)))


# Works of one part: the text is at /work/<slug>/ itself (main() fills this in from the index).
ONE_PART = set()


def part_path(slug, i):
    """The address of part i of a work."""
    return f"/work/{slug}/" if slug in ONE_PART else f"/work/{slug}/{i}/"


def current_links(page_html):
    """Links the editors wrote to /work/<one-part work>/0/, sent straight to the page itself."""
    return re.sub(r'((?:https://poetrycodex\.com)?/work/([\w-]+)/)0/',
                  lambda m: m.group(1) if m.group(2) in ONE_PART else m.group(0), page_html)


def live(poems, j):
    """Poem j of the list is shown on the site (not retired with dupOf)."""
    return 0 <= j < len(poems) and not poems[j].get("dupOf")


def redirect_page(path, title, what="text"):
    """The page left at a retired address: sends the reader (and search engines) to path."""
    url = SITE + path
    name = esc(title) if title else esc(url)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{name} · Poetry Codex</title>
  <link rel="canonical" href="{esc(url)}" />
  <meta http-equiv="refresh" content="0; url={esc(path)}" />
  <script>location.replace({json.dumps(path)});</script>
</head>
<body>
  <p>This {what} is now at <a href="{esc(path)}">{name}</a>.</p>
</body>
</html>
"""


# ---------- originals and their translations ----------
# PAIRS: poem id -> the ids of its counterparts, from three files of (original, translation) pairs
# whose texts were read against each other: data/pairs-verified.json and data/pairs-extra.json
# (hand-matched), and data/parallel.json, the app's own facing pages (Old English, Hildebrandslied).
# POEM_INFO: id -> (name, language of the text, translator), for the live poems in them.
PAIRS = {"orig": {}, "trans": {}}
PAIR_LANG = {}      # an original's language code when the poem itself does not record it
POEM_INFO = {}
LANG_NAMES = {}
for _name, _code in LANG_CODES.items():
    LANG_NAMES.setdefault(_code, _name)      # the first name of a code is its usual one
LANG_NAMES.update({"grc": "Ancient Greek", "la": "Latin", "lzh": "Classical Chinese", "hbo": "Biblical Hebrew",
                   "ota": "Ottoman Turkish", "ang": "Old English", "frm": "Middle French", "orv": "Old East Slavic"})


def load_pairs():
    rows = [tuple(x) for x in load_json("pairs-verified.json", []) + load_json("pairs-extra.json", [])]
    for pid, entries in (load_json("parallel.json", {}).get("poems") or {}).items():
        for e in entries:
            if e.get("orig") == pid and e.get("with"):
                rows.append((pid, e["with"]))
                if e.get("lang"):
                    PAIR_LANG[pid] = e["lang"]
    for a, b in dict.fromkeys(rows):
        PAIRS["orig"].setdefault(a, []).append(b)
        PAIRS["trans"].setdefault(b, []).append(a)


def language_name(code):
    name = LANG_NAMES.get(code, "")
    return " ".join(w[:1].upper() + w[1:] for w in name.split())


def pair_links(pid):
    """"English translation: …" on an original, "Original (French): …" on a translation, near the
    title. Links only: each text keeps its own page."""
    rows = []
    for t in PAIRS["orig"].get(pid, []):
        if t in POEM_INFO:
            name, lang, translator = POEM_INFO[t]
            by = translated_by(translator)
            rows.append(f'<p>English translation: <a href="/poem/{t}/">{esc(name)}</a>{esc(", " + by if by else "")}</p>')
    for o in PAIRS["trans"].get(pid, []):
        if o in POEM_INFO:
            name, lang, _ = POEM_INFO[o]
            what = language_name(lang)
            la = lang_attrs(lang, name, what)
            rows.append(f'<p>Original{esc(f" ({what})" if what and lang != "en" else "")}: '
                        f'<a href="/poem/{o}/"{la}>{esc(name)}</a></p>')
    return f'<div class="pair-links">{"".join(rows)}</div>' if rows else ""


def poem_lang(poet, p, pid=""):
    """(language code, the `language` field that lang_attrs wants) of a poem's text."""
    language = p.get("language") or poet.get("language")
    if not language and not (p.get("translator") or "").strip() and pid in PAIR_LANG:
        return PAIR_LANG[pid], None
    return text_lang(poet.get("category"), p.get("translator"), language), language


def poem_page(poet, poems, n, p, names):
    slug = poet["slug"]
    pid = f"{slug}/{n}"
    author = p["author"]
    title, name, line = names.heading(n), names.full(n), names.line(n)
    subj = p.get("primarySubject") or ""
    lang, language = poem_lang(poet, p, pid)
    lang_attr = lang_attrs(lang, title + " " + (p["text"] or "")[:1000], language)
    # The other subjects, as words, not as the app's buttons: a subject's list has no address of its own.
    themes = ", ".join(esc(s) for s in (p.get("subjects") or []) if s != subj)
    note = (p.get("note") or "").strip()
    # The description: the editors' note when it says something ("Ghazal." does not), else the
    # collection and the opening of the text (which a title with the first line need not repeat).
    text = tidy(p["text"])
    what = tidy(p["title"]) if line else name
    if len(note) >= 50:
        about = note
    else:
        coll = (p.get("collection") or "").strip()
        about = (f"From {coll.rstrip('.')}. " if coll else "") + text
    if title == name and "untitled" in p["title"].lower():
        description = cut(f"A poem by {author}. {about}")
    else:
        description = cut(f"{what.rstrip(' .')} by {author}. {about}")

    # Previous / Next skip retired poems (dupOf): they are redirects, not poems of this poet.
    pv = next((j for j in range(n - 1, -1, -1) if live(poems, j)), None)
    nx = next((j for j in range(n + 1, len(poems)) if live(poems, j)), None)
    prev_link = (f'<a class="pn prev" href="/poem/{slug}/{pv}/">← {esc(names.full(pv))}</a>'
                 if pv is not None else '<span></span>')
    next_link = (f'<a class="pn next" href="/poem/{slug}/{nx}/">{esc(names.full(nx))} →</a>'
                 if nx is not None else '<span></span>')
    trail = era_step(poet.get("category")) + [(poet["name"], f"/poet/{slug}/")]

    body = f"""    <article class="detail">
      {crumbs(*trail)}
      <p class="detail-subject">{esc(subj)}</p>
      <h1 class="detail-title"{lang_attr}>{esc(title)}</h1>
      {f'<p class="detail-first"{lang_attr}>{esc(line)}</p>' if line else ''}
      <p class="detail-author">by <a href="/poet/{slug}/">{esc(author)}</a>{dates_span(poet)}</p>
      {source_line(p)}
      {pair_links(pid)}
      {f'<p class="also-about">Also about: {themes}</p>' if themes else ''}
      {TOOLS}
      <hr class="rule">
      {text_block(p["text"], p.get("translator"), lang_attr)}
      {book_source(poem_source(slug, p))}
      {('<div class="rule-ornament">✦ ✦ ✦</div><h2 class="section-label">Codex Note</h2><p class="note-block">' + esc(note) + '</p>') if note else ''}
      {poem_notes_html(slug, n)}
      <nav class="pn-row" aria-label="Previous and next poem">{prev_link}{next_link}</nav>
      {mention_block(f"/poem/{slug}/{n}/")}
      {more_by(poet, poems, n, author, names)}
      {cite_block(author, f"/poem/{slug}/{n}/", title=title, translator=p.get("translator"))}
      <p class="read-in-archive"><a href="/#/poem/{slug}/{n}">Open in the reader</a> <span>to listen, save it to your shelf or write notes</span></p>
    </article>"""
    canonical = f"{SITE}/poem/{slug}/{n}/"
    extra = {"additionalType": "https://www.wikidata.org/wiki/Q5185279"}       # "poem": schema.org has no such type
    if line:
        extra["alternateName"] = line
    if p.get("subjects"):
        extra["about"] = p["subjects"]
    if (p.get("collection") or "").strip():
        extra["isPartOf"] = {"@type": "CreativeWork", "name": p["collection"].strip()}
    origs = [o for o in PAIRS["trans"].get(pid, []) if o in POEM_INFO]
    if origs:
        extra["translationOfWork"] = [{"@type": "CreativeWork", "name": POEM_INFO[o][0], "inLanguage": POEM_INFO[o][1],
                                       "url": f"{SITE}/poem/{o}/"} for o in origs]
    ld = ld_json(
        creative_work(title, canonical, person(author, slug), p.get("translator"), lang, **extra),
        breadcrumbs(*absolute(trail), (name, None)))
    return shell(f"{name} — {author}", description, canonical, body, image=share_image(poet), ld=ld)


def work_lang(w, poet):
    """The language of a work's text for schema.org: the original's for an untranslated work
    (Heliand, Raoul de Cambrai), English for a translation."""
    return w.get("lang") or text_lang(poet.get("category"), w.get("translator"), w.get("language") or poet.get("language"))


def work_meta(w):
    """The short line a poet page shows after a work's title: who translated it, or what it is."""
    if (w.get("translator") or "").strip():
        return translated_by(w["translator"])
    return ", ".join(x for x in (w.get("type"), w.get("year")) if x)


# The Pylos Combat Agate on Homer's page (the owner's request, 17 Oct 2026); the same text
# as AGATE_HTML in app.js. The photograph is the excavators'; the owner chose it (17 Oct 2026).
AGATE_HTML = """
      <figure class="artefact">
        <div class="artefact-case">
          <a class="artefact-img" href="/agate2-1200.webp"><img src="/agate2-640.webp" srcset="/agate2-640.webp 640w, /agate2-1200.webp 1200w" sizes="(max-width: 760px) 92vw, 720px" width="640" height="402" loading="lazy" alt="The Pylos Combat Agate: on an almond-shaped stone of banded agate, a warrior lunges over a great body-shield to drive his sword at the neck of a second, crested warrior, while a third lies dead beneath them" /></a>
          <div class="artefact-actual"><img src="/agate2-240.webp" width="240" height="151" alt="" /><span>Actual size</span></div>
        </div>
        <figcaption>
          <div class="artefact-head">
            <p class="artefact-kicker">Before Homer</p>
            <h2 class="artefact-title">The Pylos Combat Agate</h2>
            <p class="artefact-meta">Minoan Crete, about 1450 BCE<br>Banded agate, 3.4 cm long</p>
          </div>
          <div class="artefact-text">
            <p>A warrior who has already struck down one enemy lunges over a great body-shield and drives his sword at the throat of a second, gripping the crest of the man’s helmet. The whole fight is cut into a sealstone smaller than a thumb, so finely that the muscles of the fighters and the patterns of their kilts can be read only under a lens.</p>
            <p>It was buried with a man of rank, the so-called Griffin Warrior, beside the Palace of Nestor at Pylos, and found in 2015 by the University of Cincinnati excavation led by Sharon Stocker and Jack Davis. Encrusted with limestone, it was first taken for a bead; cleaning revealed the scene in 2017, and it is now counted the finest engraving known from the Aegean Bronze Age.</p>
            <p>The <em>Iliad</em> would not be written down for another seven centuries, yet its world is already here: champions in single combat, crested helmets, the tall shields Homer still remembers in Ajax’s shield “like a tower”, and Pylos itself, the city of old Nestor.</p>
            <p class="artefact-credit">Photograph: Palace of Nestor Excavations, Department of Classics, University of Cincinnati.</p>
          </div>
        </figcaption>
      </figure>
"""


def portrait_html(poet):
    """The poet's portrait beside the biography (the WebP copies of tools/make_webp.py, else the JPEG)."""
    path = poet.get("portrait")
    size = path and jpeg_size(os.path.join(ROOT, path))
    if not size:
        return ""
    base = path[:-4]
    webp = [f"/{base}-{w}.webp {w}w" for w in (320, 640) if os.path.exists(os.path.join(ROOT, f"{base}-{w}.webp"))]
    source = f'<source type="image/webp" srcset="{", ".join(webp)}" sizes="220px">' if webp else ""
    credit = f"<figcaption>{esc(poet['credit'])}</figcaption>" if poet.get("credit") else ""
    return (f'<figure class="poet-portrait"><picture>{source}<img src="/{path}" width="{size[0]}" height="{size[1]}" '
            f'alt="Portrait of {esc(poet["name"])}"></picture>{credit}</figure>')


def poet_page(poet, poem_list, works, names, guides=(), same_as=None):
    name = poet["name"]
    slug = poet["slug"]
    bio = poet.get("bio") or []
    bio = [bio] if isinstance(bio, str) else bio      # one paragraph given as a plain string
    bio = [b for b in bio if b and b.strip()]
    bio_block = "\n".join(f"<p>{bio_html(b)}</p>" for b in bio)
    guides_block = ""
    if guides:
        rows = "".join(f'<li><a href="/guide/{esc(g)}/">{esc(t)}</a>: summary, characters and themes</li>' for g, t in guides)
        guides_block = f"""
      <h2 class="section-label">Study guides</h2>
      <ul class="poet-poems poet-guides">{rows}</ul>"""
    works_block = ""
    if works:
        rows = "\n".join(
            f'<li><a href="/work/{w["slug"]}/">{esc(w["title"])}</a> — {esc(work_meta(w))}</li>'
            for w in works)
        works_block = f"""
      <h2 class="section-label" id="works">Major Works ({len(works)})</h2>
      <ol class="poet-poems">
{rows}
      </ol>"""
    poems_block = ""
    shown = [i for i, p in enumerate(poem_list) if not p.get("dupOf")]
    if shown:
        rows = []
        for i in shown:
            p = poem_list[i]
            lang, language = poem_lang(poet, p, f"{slug}/{i}")
            rows.append(f'<li><a href="/poem/{slug}/{i}/"{lang_attrs(lang, p["title"], language)}>{esc(names.full(i))}</a></li>')
        rows = "\n".join(rows)
        poems_block = f"""
      <h2 class="section-label" id="poems">Poems ({len(shown):,})</h2>
      <ol class="poet-poems">
{rows}
      </ol>"""
    trail = era_step(poet.get("category"))
    jump = ('<p class="page-jump"><a href="#works">Major works</a> · <a href="#poems">Poems</a></p>'
            if works and len(shown) > 20 else "")
    body = f"""    <article class="detail">
      {crumbs(*trail)}
      <h1 class="detail-title">{esc(name)}</h1>
      <p class="detail-author">{esc(poet.get("dates") or "")}</p>
      {jump}
      <hr class="rule">
      <div class="bio">
{portrait_html(poet)}
{bio_block}
      </div>{AGATE_HTML if slug == "homer" else ""}{guides_block}{mention_block(f"/poet/{slug}/")}{works_block}{poems_block}
      <p class="read-in-archive"><a href="/#/poet/{slug}">Open {esc(name)} in the reader</a> <span>to search, sort and listen</span></p>
    </article>"""
    if bio:
        desc = plain(bio[0])
    else:
        what = ", ".join(w["title"] for w in works) if works else "poems"
        desc = f"{name}: {what} in the Poetry Codex archive."
    canonical = f"{SITE}/poet/{slug}/"
    who = dict(person(name, slug))
    if bio:
        who["description"] = cut(desc)
    if poet.get("dates"):
        who["disambiguatingDescription"] = f"{poet.get('category') or 'Poet'} poet, {poet['dates']}"
        years = re.fullmatch(r"(\d{4})\s*[–-]\s*(\d{4})", poet["dates"].strip())
        if years:                             # only when both years are certain
            who["birthDate"], who["deathDate"] = years.groups()
    if poet.get("portrait"):
        who["image"] = f"{SITE}/{poet['portrait']}"
    if same_as:
        who["sameAs"] = same_as
    # A plain WebPage about a person: Google keeps ProfilePage for people who belong to the site.
    ld = ld_json({"@type": "WebPage", "name": name, "url": canonical, "inLanguage": "en", "mainEntity": who},
                 breadcrumbs(*absolute(trail), (name, None)))
    return shell(name, cut(desc), canonical, body, og_type="profile",
                 image=share_image(poet), ld=ld)


def work_title(w, grouped):
    """Page-title form of a work; translations of the same original say whose they are."""
    names = translator_names(w.get("translator"))
    return f"{tidy(w['title'])} — {w['author']}" + (", trans. " + " & ".join(names) if grouped and names else "")


# "Also in this archive": the other translations of a work, as on the app's part pages
# (otherTranslations / matchingPart / otherTrHTML in app.js, same rules): works count as
# translations of each other only when they share a workGroup and have different
# translators; a book is matched by its title ("Book VI"), else by position when both have
# as many parts. Index entries (titles only) are enough.
def tr_label(t):
    """'trans. Samuel Butler (1898)' -> 'Samuel Butler’s translation (1898)'."""
    name = re.sub(r"^trans\.\s*", "", t or "", flags=re.I)
    year = re.search(r"\(([^)]*)\)\s*$", name)
    short = re.sub(r"\s*\([^)]*\)\s*$", "", name)
    return f"{short}’s translation" + (f" ({year.group(1)})" if year else "")


def short_translator(t):
    return re.sub(r"\s*\([^)]*\)\s*$", "", re.sub(r"^trans\.\s*", "", t or "", flags=re.I))


def other_translations(w, all_works):
    """The other versions of a work the archive holds: every other translation of the same original
    (the app's rule), and also the original itself, or, on the original's page, its translations."""
    if not w.get("workGroup"):
        return []
    mine = short_translator(w.get("translator"))
    group = [o for o in all_works if o["slug"] != w["slug"] and o.get("workGroup") == w["workGroup"]]
    return ([o for o in group if not o.get("translator") and (mine or o.get("lang") != w.get("lang"))]
            + [o for o in group if o.get("translator") and short_translator(o["translator"]) != mine])


def version_label(o):
    """'Samuel Butler’s translation (1898)', or 'The original (Ancient Greek)'."""
    if o.get("translator"):
        return tr_label(o["translator"])
    what = language_name(o.get("lang"))
    return f"The original ({what})" if what and o.get("lang") != "en" else o["title"]


def part_key(t):
    t = unicodedata.normalize("NFD", (t or "").lower())
    return re.sub(r"[^a-z0-9]+", "", "".join(c for c in t if not unicodedata.combining(c)))


def matching_part(w, o, i):
    ws, os_ = w.get("sections") or [], o.get("sections") or []
    k = part_key(ws[i]["title"]) if i < len(ws) else ""
    for j, sec in enumerate(os_):
        if k and part_key(sec["title"]) == k:
            return j
    return i if len(os_) == len(ws) and i < len(os_) else -1


def also_block(w, others, i=None):
    """The gold-edged box under the translator line; i is the book on a part page. More than two
    rows can be folded, and start folded on a phone, where nine of them pushed the text two screens
    down (22 Dec 2026)."""
    if not others:
        return ""
    rows = []
    for o in others:
        j = -1 if i is None else matching_part(w, o, i)
        if j >= 0 and len(o.get("sections") or []) > 1:
            compare = (f' <a class="compare-btn" href="/#/work/{w["slug"]}/{i}/with/{o["slug"]}">Compare side by side</a>'
                       if o.get("translator") and w.get("translator") else "")
            rows.append(f'<p class="also-row"><a href="{part_path(o["slug"], j)}">{esc(version_label(o))}'
                        f' · {esc(o["sections"][j]["title"])}</a>{compare}</p>')
        else:
            rows.append(f'<p class="also-row"><a href="/work/{o["slug"]}/">{esc(version_label(o))} →</a></p>')
    inner = "\n        ".join(rows)
    if len(rows) <= 2:
        return ('<div class="also-tr">\n        <p class="section-label">Also in this archive</p>\n        '
                + inner + "\n      </div>")
    return (f'<details class="also-tr" open><summary class="section-label">Also in this archive: {len(rows)} other versions</summary>\n        '
            + inner + "\n      </details><script>if(innerWidth<700)document.currentScript.previousElementSibling.open=false</script>")


# ---------- links from the works to their study guides ----------
GUIDES = {}          # work slug -> (guide's group, its title, its data): filled in by main()


def guide_link(w, i=None, all_works=None):
    """The link to a work's study guide: on a book's page to that book's own summary, where the
    guide's parts and this edition's books are the same."""
    if w["slug"] not in GUIDES:
        return ""
    group, title, g = GUIDES[w["slug"]]
    href, text = f"/guide/{group}/", f"Study guide to {title}: summary, characters and themes"
    if i is not None and len(w.get("sections") or []) > 1:
        edition = (all_works or {}).get(g.get("quoteEdition"))
        j = i
        if edition and edition["slug"] != w["slug"]:      # another edition: only a book of the same title
            k = part_key(w["sections"][i]["title"])
            theirs = edition.get("sections") or []
            j = next((x for x, s in enumerate(theirs) if k and part_key(s["title"]) == k), None)
            if j is None and len(theirs) == len(w["sections"]):      # "Liber IV" of twelve, beside "Book IV" of twelve
                j = i
        books = g.get("books") or []
        at = [b for b in books if (b["section"] if b.get("section") is not None else b["n"] - 1) == j]
        if edition and j is not None and len(at) == 1:
            b = at[0]
            href += f"#part-{b['n']}"
            text = "Study guide: summary and analysis of " + (
                b["title"] if re.match(r"(Act|Prologue|Epilogue|Scene)\b", b["title"]) else f"{g.get('unit') or 'Book'} {b['n']}, {b['title']}")
    return f'<p class="work-guide"><a href="{esc(href)}">{esc(text)}&nbsp;→</a></p>'


# ---------- schema.org types of the long works ----------
PLAY = re.compile(r"\b(play|drama|melodrama|tragedy|tragicomedy|comedy|masque|interlude|comic opera|ballad opera|monodrama)\b", re.I)


def work_kind(w):
    return "Play" if PLAY.search(re.sub(r"\([^)]*\)", "", w.get("type") or "")) else "Book"


def original_of(w, others):
    """translationOfWork for a translation whose original is in the archive."""
    if not w.get("translator"):
        return {}
    o = next((o for o in others if not o.get("translator") and o.get("lang") not in (None, "en")), None)
    return {"translationOfWork": {"@type": work_kind(o), "name": o["title"], "inLanguage": o["lang"],
                                  "url": f"{SITE}/work/{o['slug']}/"}} if o else {}


def work_trail(w, poet):
    return era_step(poet.get("category")) + [(w["author"], f"/poet/{w['authorSlug']}/")]


def text_of(w):
    """"Full text of", unless the note says whole books are missing from the copy."""
    return "Text of" if "Books omitted" in (w.get("note") or "") else "Full text of"


def work_page(w, poet, grouped, others=(), all_works=None):
    """A long work's contents: what it is, who wrote and translated it, and every part."""
    slug = w["slug"]
    sections = w.get("sections") or []
    if len(sections) == 1:
        return section_page(w, poet, grouped, 0, others, all_works)
    lang_attr = work_lang_attr(w, poet)
    rows = "\n".join(
        f'<li><a href="/work/{slug}/{i}/"><span class="pl-title"{lang_attr}>{esc(s["title"])}</span>'
        f'<span class="pl-sub">{part_size(s.get("text"), w.get("translator"))}</span></a></li>'
        for i, s in enumerate(sections))
    parts = f"{len(sections)} part" + ("" if len(sections) == 1 else "s")
    noted = sum(1 for i in range(len(sections)) if read_notes(slug, f"{i}.json"))
    noted = f'<p class="page-sub">{"Every part has" if noted == len(sections) else "Some parts have"} study notes by the editors under the text.</p>' if noted else ""
    trail = work_trail(w, poet)
    body = f"""    <article class="detail work-toc">
      {crumbs(*trail)}
      {work_head(w, poet, lang_attr)}
      {guide_link(w)}
      {mention_lines(f"/work/{slug}/")}
      {also_block(w, others)}
      {work_blurb(w)}
      {TOOLS}
      <hr class="rule">
      <h2 class="section-label">Contents · {parts}</h2>
      {noted}
      <ul class="poem-links">
{rows}
      </ul>
      <p class="read-in-archive"><a href="/#/work/{slug}">Open in the reader</a> <span>to listen, keep your place and write notes</span></p>
    </article>"""
    tr = translated_by(w.get("translator"))
    description = cut(f"{text_of(w)} {w['title']} by {w['author']}" + (f", {tr}" if tr else "")
                      + f", in {parts}. " + (w.get("blurb") or ""))
    canonical = f"{SITE}/work/{slug}/"
    ld = ld_json(
        creative_work(w["title"], canonical, person(w["author"], w["authorSlug"]), w.get("translator"),
                      work_lang(w, poet), kind=work_kind(w), genre=w.get("type") or "Poetry", **original_of(w, others)),
        breadcrumbs(*absolute(trail), (w["title"], None)))
    return shell(work_title(w, grouped), description, canonical, body,
                 image=share_image(poet), ld=ld)


def work_lang_attr(w, poet):
    language = w.get("language") or poet.get("language")
    return lang_attrs(work_lang(w, poet), w["title"], None if w.get("translator") else language)


def work_head(w, poet, lang_attr):
    kind = " · ".join(esc(x) for x in (w.get("type"), w.get("year")) if x)
    subtitle = f'<p class="work-subtitle">{esc(w["subtitle"])}</p>' if w.get("subtitle") else ""
    return f"""<p class="detail-subject">{kind}</p>
      <h1 class="detail-title"{lang_attr}>{esc(w["title"])}</h1>
      {subtitle}
      <p class="detail-author">by <a href="/poet/{w["authorSlug"]}/">{esc(w["author"])}</a>{dates_span(poet)}</p>
      {source_line(w)}"""


def work_blurb(w):
    return f'<p class="note-block">{esc(w["blurb"])}</p>' if w.get("blurb") else ""


def section_page(w, poet, grouped, i, others=(), all_works=None):
    """One book, canto or part of a long work, in full; a work of one part has it at /work/<slug>/."""
    slug = w["slug"]
    sections = w["sections"]
    s = sections[i]
    whole = len(sections) == 1
    path = part_path(slug, i) if not whole else f"/work/{slug}/"
    lang_attr = work_lang_attr(w, poet)
    trail = work_trail(w, poet)
    nav = top_nav = ""
    if whole:
        head = f"""{work_head(w, poet, lang_attr)}
      {guide_link(w)}
      {mention_lines(f"/work/{slug}/")}
      {also_block(w, others)}
      {work_blurb(w)}"""
    else:
        trail = trail + [(w["title"], f"/work/{slug}/")]
        prev_link = (f'<a class="pn prev" href="/work/{slug}/{i-1}/">← {esc(sections[i-1]["title"])}</a>'
                     if i > 0 else '<span></span>')
        next_link = (f'<a class="pn next" href="/work/{slug}/{i+1}/">{esc(sections[i+1]["title"])} →</a>'
                     if i < len(sections) - 1 else f'<a class="pn next" href="/poet/{w["authorSlug"]}/">More by {esc(w["author"])} →</a>')
        nav = f'<nav class="pn-row" aria-label="Previous and next part">{prev_link}{next_link}</nav>'
        top_nav = nav.replace('class="pn-row"', 'class="pn-row pn-top"').replace("Previous and next part", "Previous and next part, above the text")
        kind = " · ".join(esc(x) for x in (w["title"], w.get("year")) if x)
        head = f"""<p class="detail-subject">{kind}</p>
      <h1 class="detail-title"{lang_attr}>{esc(s["title"])}</h1>
      <p class="detail-author">by <a href="/poet/{w["authorSlug"]}/">{esc(w["author"])}</a>{dates_span(poet)}</p>
      {source_line(w)}
      {guide_link(w, i, all_works)}
      {mention_lines(f"/work/{slug}/")}
      {also_block(w, others, i)}
      {top_nav}"""
    notes = work_notes_html(slug, i, w["title"] if whole else s["title"])
    to_notes = '<p class="page-jump"><a href="#notes">Study notes on this part ↓</a></p>' if notes else ""
    body = f"""    <article class="detail">
      {crumbs(*trail)}
      {head}
      {TOOLS}
      {to_notes}
      <hr class="rule">
      {text_block(s.get("text"), w.get("translator"), lang_attr)}
      {book_source((sources_of(w["authorSlug"]).get("works") or {}).get(slug))}
      {nav}
      {notes}
      {cite_block(w["author"], path, title="" if whole else s["title"], work=w["title"], translator=w.get("translator"))}
      <p class="read-in-archive"><a href="/#/work/{slug}/{i}">Open in the reader</a> <span>to listen, keep your place and write notes</span></p>
    </article>"""
    tr = translated_by(w.get("translator"))
    lead = w["title"] if whole else f"{w['title']}, {s['title']}"
    if sum(1 for x in sections if x["title"] == s["title"]) > 1:      # Heer Waris Shah has eighty parts headed "Ranjha"
        lead += f" (part {i + 1})"
    if whole:
        description = cut(f"{text_of(w)} {lead} by {w['author']}" + (f", {tr}" if tr else "") + ". " + (w.get("blurb") or s.get("text") or ""))
    else:
        description = cut(f"{lead}, by {w['author']}" + (f", {tr}" if tr else "") + ". " + (s.get("text") or ""))
    # "Paradise Lost, Book I — John Milton"; a one-part work is "Andreas: full text — …"
    page_title = (f"{w['title']}: full text" if whole and text_of(w).startswith("Full") else lead) + work_title(w, grouped)[len(tidy(w["title"])):]
    canonical = SITE + path
    author = person(w["author"], w["authorSlug"])
    if whole:
        node = creative_work(w["title"], canonical, author, w.get("translator"), work_lang(w, poet),
                             kind=work_kind(w), genre=w.get("type") or "Poetry", **original_of(w, others))
    else:
        node = creative_work(s["title"], canonical, author, w.get("translator"), work_lang(w, poet),
                             kind="Chapter", genre=w.get("type") or "Poetry", position=i + 1,
                             isPartOf={"@type": work_kind(w), "name": w["title"], "url": f"{SITE}/work/{slug}/"})
    ld = ld_json(node, breadcrumbs(*absolute(trail), (w["title"] if whole else s["title"], None)))
    return shell(page_title, description, canonical, body, image=share_image(poet), ld=ld)


# ---------- study guides: /guide/<group>/ ----------
# The app draws each guide from data/guides/<group>.json behind a hash route that search
# engines cannot read; this writes the whole guide as one plain page, so the editors'
# summaries, analyses, debates and bibliography can be found and cited.
def guide_cite(text, bib):
    import re as _re

    def one(m):
        b = bib.get(m.group(1))
        if not b:
            return ""
        who = _re.split(r"[,.]", b)[0].strip()
        yrs = _re.findall(r"\b(1[5-9]\d\d|20\d\d)\b", b)
        return f"({esc(who)}{' ' + yrs[-1] if yrs else ''})"
    out, last = [], 0
    for m in _re.finditer(r"\[\[([\w-]+)\]\]", text or ""):
        out.append(esc(text[last:m.start()]))
        out.append(one(m))
        last = m.end()
    out.append(esc((text or "")[last:]))
    return "".join(out)


def guide_works(g, group, works):
    """Every edition of the guide's work: the works whose workGroup or slug the guide names."""
    keys = {group, g.get("work"), g.get("quoteEdition")} - {None}
    return [w for w in works if w.get("workGroup") in keys or w["slug"] in keys]


# The names readers use for a few works whose full titles are long (the page's heading keeps those).
SHORT_TITLES = {
    "The Tragedy of Antony and Cleopatra": "Antony and Cleopatra", "The Tragedy of Hamlet, Prince of Denmark": "Hamlet",
    "The Tragedy of Julius Caesar": "Julius Caesar", "The Tragedy of Macbeth": "Macbeth",
    "The Tragedy of King Richard the Third": "Richard III", "The Tragedy of Romeo and Juliet": "Romeo and Juliet",
    "The First Part of King Henry the Fourth": "Henry IV, Part 1", "The Life of King Henry the Fifth": "Henry V",
    "The Tragical History of Doctor Faustus": "Doctor Faustus", "Twelfth Night; or, What You Will": "Twelfth Night",
    "Volpone; or, The Fox": "Volpone", "Comus (A Masque Presented at Ludlow Castle)": "Comus", "Fingal (Ossian)": "Fingal",
    "Livy, History of Rome: Books I–V (the first pentad)": "The History of Rome, Books 1–5",
}


def guide_short(g):
    return SHORT_TITLES.get(g["title"], g["title"])


def guide_name(g):
    """The Iliad by Homer; no "by" for a poem without a known author (Beowulf, The Song of Roland)."""
    author, title = (g.get("author") or "").strip(), guide_short(g)
    if not author or re.match(r"anonymous", author, re.I):
        return title
    if re.match(r"attributed to ", author, re.I):
        return title + ", attributed to " + author[len("attributed to "):]
    if "(compiler)" in author:
        return title                       # the Kalevala: collected, not written, by Lönnrot
    return f"{title} by " + re.sub(r"\s*\([^)]*\)", "", author)


def guide_editions(g, editions):
    """"Read it here": every edition in the archive, the one the guide quotes first."""
    qe = g.get("quoteEdition")
    rows = []
    for w in sorted(editions, key=lambda w: (w["slug"] != qe, bool(w.get("translator")), hub_pages.version_year(w))):
        mark = ' <span class="ed-note">the text this guide quotes</span>' if w["slug"] == qe and len(editions) > 1 else ""
        label = version_label(w) if w.get("translator") or w.get("lang") != "en" else w["title"]
        rows.append(f'<li><a href="/work/{esc(w["slug"])}/">{esc(label)}</a>{mark}</li>')
    if not rows:
        return ""
    return (f'<section class="gd-read-here"><h2 class="section-label">Read {esc(g["title"])} here</h2>'
            f'<ul class="ed-list">{"".join(rows)}</ul></section>')


def guide_page(g, group, editions=(), summary="", category=None):
    bib = {b["id"]: b["text"] for b in g.get("bibliography") or []}
    P = lambda paras: "".join(f"<p>{guide_cite(t, bib)}</p>" for t in (paras or []))
    unit = g.get("unit") or "Book"
    qe = g.get("quoteEdition")

    def quote(q, extra=""):
        return (f'<figure class="gd-quote"><blockquote>{esc(q.get("quote", ""))}</blockquote>'
                f'<figcaption>{esc(q.get("who", "") + " · " if q.get("who") else "")}{esc(q.get("ref", ""))}</figcaption>'
                f'{"<p>" + guide_cite(extra, bib) + "</p>" if extra else ""}</figure>')
    glance = "".join(f'<div><dt>{esc(r["label"])}</dt><dd>{guide_cite(r["value"], bib)}</dd></div>'
                     for r in g.get("glance") or [])
    books = []
    for b in g.get("books") or []:
        read = ""
        if qe:
            sec = b.get("section") if b.get("section") is not None else b["n"] - 1
            read = f'<p class="gd-read"><a href="{esc(part_path(qe, sec))}">Read the text</a></p>'
        lines = f'<p class="gd-lines">{esc(b["lines"])}</p>' if b.get("lines") else ""
        books.append(f'<section id="part-{b["n"]}"><h3 class="gd-h">{esc(unit)} {b["n"]}: {esc(b["title"])}</h3>{lines}'
                     f'<h4 class="gd-h3">Summary</h4>{P(b.get("summary"))}'
                     f'<h4 class="gd-h3">Analysis</h4>{P(b.get("analysis"))}'
                     + "".join(quote(k, k.get("note", "")) for k in b.get("key") or []) + read + "</section>")
    sides = []
    for c in g.get("characters") or []:
        if c.get("side") not in sides:
            sides.append(c.get("side"))
    chars = "".join(f'<h3 class="gd-h3">{esc(sd)}</h3><dl class="gd-chars">'
                    + "".join(f'<div><dt>{esc(c["name"])}</dt><dd>{guide_cite(c["text"], bib)}</dd></div>'
                              for c in g["characters"] if c.get("side") == sd) + "</dl>" for sd in sides)
    themes = "".join(f'<h3 class="gd-h3">{esc(t["title"])}</h3>{P(t["text"])}' for t in g.get("themes") or [])
    motifs = "".join(f'<h3 class="gd-h3">{esc(t["title"])}</h3>{P([t["text"]])}' for t in g.get("motifs") or [])
    symbols = "".join(f'<h3 class="gd-h3">{esc(t["title"])}</h3>{P([t["text"]])}' for t in g.get("symbols") or [])
    debates = "".join(f'<h3 class="gd-h3">{esc(t["title"])}</h3>{P(t["text"])}' for t in g.get("debates") or [])
    quotes = "".join(quote(q, q.get("explanation", "")) for q in g.get("quotes") or [])
    qs = "".join(f'<li><p>{esc(q["q"])}</p><p class="gd-hint">{guide_cite(q.get("hint", ""), bib)}</p></li>'
                 for q in g.get("questions") or [])
    bibl = "".join(f"<li>{esc(b['text'])}</li>" for b in g.get("bibliography") or [])
    toc = "".join(f'<a href="#{a}">{t}</a>' for a, t in (("overview", "Overview"), ("parts", f"{unit} by {unit.lower()}"),
                     ("characters", "Characters"), ("themes", "Themes"), ("debates", "Critical debates"),
                     ("quotes", "Key passages"), ("questions", "Questions"), ("reading", "Further reading")))
    jump = ""
    if len(g.get("books") or []) > 5:
        jump = (f'<p class="page-jump">{esc(unit)}: '
                + " · ".join(f'<a href="#part-{b["n"]}">{b["n"]}</a>' for b in g["books"]) + "</p>")
    about_it = {m[2]: m for path in [f"/guide/{group}/"] + [f"/work/{w['slug']}/" for w in editions]
                for m in MENTIONS.get(path, [])}
    about_it = sorted(about_it.values(), key=lambda m: (not set(group.split("-")) & set(m[2].split("-")), m[0], m[2]))
    read_next = "".join(f'<li><a href="/blog/{m[2]}/">{esc(m[3])}</a></li>' for m in about_it[:3])
    read_next = f'<h2 class="gd-h">Read next</h2><ul class="gd-bib">{read_next}</ul>' if read_next else ""
    author_slug = next((w["authorSlug"] for w in editions), None)
    by = esc(g.get("author", ""))
    trail = [("Study guides", "/guide/")]
    body = f"""    <article class="detail gd-page">
      {crumbs(*trail)}
      <p class="detail-subject">Study guide</p>
      <h1 class="detail-title">{esc(g["title"])}</h1>
      <p class="detail-author">by {f'<a href="/poet/{author_slug}/">{by}</a>' if author_slug else by}</p>
      {f'<p class="gd-lead">{esc(summary)}</p>' if summary else ""}
      {guide_editions(g, editions)}
      {TOOLS}
      <nav class="gd-tabs" aria-label="Contents">{toc}</nav>
      <section id="overview"><h2 class="gd-h">Overview</h2><dl class="gd-glance">{glance}</dl>
      <h3 class="gd-h3">Context</h3>{P(g.get("context"))}<h3 class="gd-h3">Plot overview</h3>{P(g.get("plot"))}</section>
      <section id="parts"><h2 class="gd-h">{esc(unit)} by {esc(unit.lower())}</h2>{jump}{"".join(books)}</section>
      <section id="characters"><h2 class="gd-h">Characters</h2>{chars}</section>
      <section id="themes"><h2 class="gd-h">Themes</h2>{themes}<h2 class="gd-h">Motifs</h2>{motifs}<h2 class="gd-h">Symbols</h2>{symbols}</section>
      <section id="debates"><h2 class="gd-h">Critical debates</h2>{debates}</section>
      <section id="quotes"><h2 class="gd-h">Key passages</h2>{quotes}</section>
      <section id="questions"><h2 class="gd-h">Questions for study</h2><ol class="gd-qs">{qs}</ol></section>
      <section id="reading"><h2 class="gd-h">Further reading</h2><ul class="gd-bib">{bibl}</ul></section>
      {read_next}
      <p class="read-in-archive"><a href="/#/guide/{esc(group)}">Open this guide in the reader</a> <span>part by part, beside the text</span></p>
      <p class="gd-foot">Written by the <a href="/about/">Poetry Codex editors</a>. Updated {esc(long_date(g.get("updated", "")))}.</p>
    </article>"""
    canonical = f"{SITE}/guide/{group}/"
    title = guide_name(g) + ": Summary, Characters and Themes"
    first = (g.get("plot") or g.get("context") or [""])[0]
    description = cut(summary or f"Study guide to {guide_name(g)}: summary and analysis of every {unit.lower()}, characters, "
                      "themes, critical debates, key passages and further reading. " + re.sub(r"\[\[[\w-]+\]\]", "", first))
    about = {"@type": work_kind(editions[0]) if editions else "CreativeWork", "name": g["title"],
             "author": {"@type": "Person", "name": g.get("author", "")}}
    if editions:
        about["url"] = f"{SITE}/work/{(g.get('quoteEdition') or editions[0]['slug'])}/"
    node = {"@type": "LearningResource", "name": title, "description": description, "url": canonical, "inLanguage": "en",
            "learningResourceType": "Study guide", "isAccessibleForFree": True, "about": about,
            "author": {"@type": "Organization", "name": "Poetry Codex", "url": SITE + "/about/"},
            "publisher": {"@type": "Organization", "name": "Poetry Codex", "url": SITE + "/"}}
    if g.get("updated"):
        node["dateModified"] = g["updated"]
    ld = ld_json(node, breadcrumbs(*absolute(trail), (g["title"], None)))
    return shell(title, description, canonical, body, image=era_image(category), ld=ld)


# ---------- the blog: /blog/ and /blog/<slug>/ ----------
# Articles by the editors, kept as Markdown in data/blog/<slug>.md with a small front-matter
# block (title, description, date, author, slug). Only the Markdown the editors use is read:
# headings (##, ###), paragraphs, block quotes (>), lists (- or 1.), **bold**, *italic* and
# [links](url).
def md_inline(t):
    import re as _re
    t = esc(t)
    t = _re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>', t)
    t = _re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = _re.sub(r"(?<![*\w])\*([^*\n]+)\*(?!\w)", r"<em>\1</em>", t)
    return t


def md_html(src):
    out, para, lst, quote = [], [], None, []

    def flush():
        nonlocal para, lst, quote
        if para:
            out.append("<p>" + md_inline(" ".join(para)) + "</p>")
            para = []
        if lst:
            tag, items = lst
            out.append(f"<{tag}>" + "".join(f"<li>{md_inline(i)}</li>" for i in items) + f"</{tag}>")
            lst = None
        if quote:
            out.append('<blockquote class="blog-quote">' + "<br>".join(md_inline(q) for q in quote) + "</blockquote>")
            quote = []
    import re as _re
    for line in src.splitlines():
        st = line.strip()
        if not st:
            flush()
            continue
        m = _re.match(r"(#{2,4})\s+(.*)", st)
        if m:
            flush()
            lvl = len(m.group(1))
            out.append(f"<h{lvl}>{md_inline(m.group(2))}</h{lvl}>")
            continue
        if st.startswith(">"):
            if para or lst:
                flush()
            quote.append(st.lstrip("> ").rstrip())
            continue
        m = _re.match(r"(?:[-*]|\d+\.)\s+(.*)", st)
        if m:
            if para or quote:
                flush()
            tag = "ol" if st[0].isdigit() else "ul"
            if not lst:
                lst = (tag, [])
            lst[1].append(m.group(1))
            continue
        if lst or quote:
            flush()
        para.append(st)
    flush()
    return "\n".join(out)


# ---------- links back from the pages to the articles that discuss them ----------
MENTIONS = {}        # "/work/<slug>/" etc. -> [(links in the article, date, article slug, title)]
PAGE_LINK = re.compile(r"\]\((?:https://poetrycodex\.com)?(/(?:work|poet|poem|guide)/[\w./-]+?/)(?:#[\w-]*)?\)")


def load_mentions(posts):
    MENTIONS.clear()
    for post in posts:
        links = set(PAGE_LINK.findall(post["body"]))
        for path in links:
            MENTIONS.setdefault(path, []).append((len(links), post.get("date", ""), post["slug"], post.get("title", "")))


def mentions(path, most):
    """The articles that link to this page, the ones about it first: an article named after it, then
    the one that links to the fewest pages."""
    words = {x for x in re.split(r"[/-]", path) if len(x) > 3} - {"work", "poem", "poet", "guide"}
    found = sorted(MENTIONS.get(path, []), key=lambda m: (not words & set(m[2].split("-")), m[0], m[2]))
    return [(slug, title) for _, _, slug, title in found[:most]]


def mention_lines(path):
    """Under a work's heading: one quiet line for each of up to two articles."""
    return "".join(f'<p class="work-guide"><a href="/blog/{slug}/">{esc(title)}&nbsp;→</a></p>'
                   for slug, title in mentions(path, 2))


def mention_block(path):
    rows = "".join(f'<li><a href="/blog/{slug}/">{esc(title)}</a></li>' for slug, title in mentions(path, 3))
    return f'<h2 class="section-label">Read next</h2><ul class="poet-poems poet-guides">{rows}</ul>' if rows else ""


def blog_posts():
    import re as _re
    bdir = os.path.join(ROOT, "data", "blog")
    posts = []
    for f in sorted(os.listdir(bdir)) if os.path.isdir(bdir) else []:
        if not f.endswith(".md"):
            continue
        raw = io.open(os.path.join(bdir, f), encoding="utf-8").read().replace("\r\n", "\n")
        meta, body = {}, raw
        m = _re.match(r"---\n(.*?)\n---\n", raw, _re.S)
        if m:
            for line in m.group(1).splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip().strip('"')
            body = raw[m.end():]
        meta.setdefault("slug", f[:-3])
        meta["body"] = body
        posts.append(meta)
    posts.sort(key=lambda x: x.get("date", ""), reverse=True)
    return posts


MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")


def long_date(d):
    """2026-12-16 -> 16 December 2026 (anything else is left as it is)."""
    m = re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)", d or "")
    return f"{int(m.group(3))} {MONTHS[int(m.group(2)) - 1]} {m.group(1)}" if m else (d or "")


def blog_image(post, cat_of):
    """The share image of the tradition most of an article's links lead to, else the general one."""
    links = re.findall(r"/(poem|poet|work)/([\w-]+)/", post["body"])
    cats = [cat_of[kind == "work", slug] for kind, slug in links if (kind == "work", slug) in cat_of]
    top = max(set(cats), key=cats.count) if cats else None
    return era_image(top) if top and cats.count(top) * 2 > len(cats) else SHARE_IMAGE


ORG = {"@type": "Organization", "name": "Poetry Codex", "url": SITE + "/", "logo": SITE + "/icon-512.png"}


def blog_page(post, image=SHARE_IMAGE):
    canonical = f"{SITE}/blog/{post['slug']}/"
    title, date = post.get("title", ""), post.get("date", "")
    changed = post.get("updated") or date
    trail = [("Notes from the Codex", "/blog/")]
    body = f"""    <article class="detail blog-post">
      {crumbs(*trail)}
      <h1 class="detail-title">{esc(title)}</h1>
      <p class="detail-author"><a href="/about/">{esc(post.get("author", "The Poetry Codex editors"))}</a> · <time datetime="{esc(date)}">{esc(long_date(date))}</time></p>
      {TOOLS}
      <div class="blog-body">
{current_links(md_html(post["body"]))}
      </div>
      <p class="read-in-archive"><a href="/blog/">More notes from the Codex →</a></p>
    </article>"""
    ld = ld_json({"@type": "BlogPosting", "headline": title, "description": post.get("description", ""),
                  "image": {"@type": "ImageObject", "url": image[0], "width": image[1], "height": image[2]},
                  "datePublished": date, "dateModified": changed, "url": canonical,
                  "mainEntityOfPage": canonical, "inLanguage": "en",
                  "author": {"@type": "Organization", "name": "The Poetry Codex editors", "url": SITE + "/about/"},
                  "publisher": ORG},
                 breadcrumbs(*absolute(trail), (title, None)))
    return shell(title, post.get("description", ""), canonical, body, image=image, ld=ld)


def blog_index(posts):
    rows = "\n".join(
        f'<li><a href="/blog/{esc(p["slug"])}/"><span class="pl-title">{esc(p.get("title", ""))}</span>'
        f'<span class="pl-sub">{esc(long_date(p.get("date", "")))} · {esc(p.get("description", ""))}</span></a></li>' for p in posts)
    body = f"""    <article class="detail">
      {crumbs()}
      <p class="detail-subject">The Poetry Codex blog</p>
      <h1 class="detail-title">Notes from the Codex</h1>
      <p class="detail-author">Articles by the editors on reading the world's poetry</p>
      <ul class="poem-links">
{rows}
      </ul>
    </article>"""
    description = "Articles by the Poetry Codex editors on reading the world's poetry: translations, epics, poets and how to study them."
    canonical = f"{SITE}/blog/"
    ld = ld_json({"@type": "Blog", "name": "Notes from the Codex", "description": description, "url": canonical,
                  "inLanguage": "en", "publisher": ORG,
                  "blogPost": [{"@type": "BlogPosting", "headline": p.get("title", ""), "url": f"{SITE}/blog/{p['slug']}/",
                                "datePublished": p.get("date", "")} for p in posts]},
                 breadcrumbs(("Notes from the Codex", None)))
    return shell("Notes from the Codex", description, canonical, body, og_type="website", ld=ld)


def not_found_page():
    """404.html: GitHub Pages serves it for any address that does not exist."""
    body = r"""<article class="detail not-found">
      <style>
        .nf-quill { display: block; width: min(220px, 60vw); height: auto; margin: 0 auto .4rem; overflow: visible; }
        .nf-quill .nf-ink { stroke: var(--accent); }
        .nf-quill .nf-dot { fill: var(--accent); }
        .nf-quill .nf-feather { fill: var(--surface-alt); stroke: var(--gold); }
        .nf-quill .nf-vane { stroke: var(--gold); }
        .nf-quill .nf-nib { fill: var(--ink-soft); }
        .nf-quill .nf-shadow { fill: var(--line); }
        .nf-code { font-family: var(--sans); letter-spacing: .32em; color: var(--gold-ink); font-size: .8rem; margin: 0 0 .5rem; }
        .nf-verse { font-family: var(--serif); font-style: italic; font-size: 1.12rem; line-height: 1.6; color: var(--ink-soft); margin: 1.1rem auto 1.3rem; }
        .nf-verse cite { display: block; font-style: normal; font-family: var(--sans); font-size: .78rem; letter-spacing: .04em; color: var(--faint); margin-top: .35rem; }
        .nf-verse a { color: inherit; }
        .nf-instead { margin: 1.6rem 0 0; font-family: var(--serif); font-style: italic; }
        .nf-instead a { color: var(--accent); }
      </style>
      <svg class="nf-quill" viewBox="0 0 220 210" role="img" aria-label="A quill pen writing a question mark">
        <ellipse class="nf-shadow" cx="110" cy="196" rx="46" ry="5"/>
        <g id="nf-scene">
          <path id="nf-q" class="nf-ink" d="M78 74 C76 40 142 34 144 70 C146 98 110 102 110 128 L110 146" fill="none" stroke-width="9" stroke-linecap="round" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1">
            <animate attributeName="stroke-dashoffset" values="1;0;0" keyTimes="0;.46;1" dur="5s" repeatCount="indefinite"/>
          </path>
          <circle class="nf-dot" cx="110" cy="172" r="0">
            <animate attributeName="r" values="0;0;7.5;6;6" keyTimes="0;.56;.6;.63;1" dur="5s" repeatCount="indefinite"/>
          </circle>
          <g>
            <animateMotion dur="5s" repeatCount="indefinite" keyPoints="0;.86;1;1;.94" keyTimes="0;.46;.56;.62;1" calcMode="linear" path="M78 74 C76 40 142 34 144 70 C146 98 110 102 110 128 L110 146 L110 172"/>
            <g transform="rotate(32)">
              <animateTransform attributeName="transform" type="rotate" values="32;26;34;30;32" keyTimes="0;.25;.46;.6;1" dur="5s" repeatCount="indefinite"/>
              <path class="nf-nib" d="M0 0 L-3.2 -14 L3.2 -14 Z"/>
              <path class="nf-feather" d="M0 -12 C-14 -40 -20 -80 -6 -118 C4 -96 18 -62 10 -30 C8 -22 4 -16 0 -12 Z" stroke-width="1.6"/>
              <path class="nf-vane" d="M0 -14 C-2 -50 -4 -85 -6 -116 M-2 -40 L-11 -50 M-3 -58 L-13 -70 M-4 -76 L-13 -90 M-1 -46 L8 -58 M-2 -66 L10 -80 M-4 -86 L6 -98" fill="none" stroke-width="1.2" stroke-linecap="round"/>
            </g>
          </g>
          <animate attributeName="opacity" values="1;1;0;0" keyTimes="0;.88;.97;1" dur="5s" repeatCount="indefinite"/>
        </g>
      </svg>
      <p class="nf-code">404</p>
      <h1 class="detail-title">This page is nobody</h1>
      <blockquote class="nf-verse" id="nf-verse">I’m nobody! Who are you?<br />Are you nobody, too?<cite>— <a href="/poem/dickinson/115/">Emily Dickinson</a></cite></blockquote>
      <script>
        // One of five lines about being lost, a different one on each visit (Dickinson without script).
        (function () {
          var V = [
            ["Midway upon the journey of our life<br />I found myself within a forest dark,<br />For the straightforward pathway had been lost.", "/work/divine-comedy-longfellow/0/", "Dante, translated by Longfellow"],
            ["Failing to fetch me at first keep encouraged,<br />Missing me one place search another,<br />I stop somewhere waiting for you.", "/poem/whitman/25/", "Walt Whitman"],
            ["Does the road wind up-hill all the way?<br />Yes, to the very end.", "/poem/rossetti_c/259/", "Christina Rossetti"],
            ["The World was all before them, where to choose<br />Thir place of rest, and Providence thir guide.", "/work/paradise-lost/11/", "John Milton"]
          ];
          var k = Math.floor(Math.random() * (V.length + 1));
          if (k < V.length) document.getElementById("nf-verse").innerHTML = V[k][0] + '<cite>— <a href="' + V[k][1] + '">' + V[k][2] + "</a></cite>";
        })();
      </script>
      <p class="page-sub">The address may be mistyped, or the page may have moved. Search the archive, or start from one of these.</p>
      <form class="archive-search" id="nf-search" action="/" method="get" autocomplete="off">
        <input type="search" name="q" placeholder="Search by poem or poet…" aria-label="Search the archive" />
        <button type="submit" aria-label="Search">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
        </button>
      </form>
      <nav class="hero-nav" aria-label="Archive">
        <a href="/poem/">Poems</a>
        <a href="/poet/">Poets</a>
        <a href="/eras/">Eras</a>
        <a href="/work/">Works</a>
        <a href="/guide/">Guides</a>
      </nav>
      <p class="nf-instead"><a href="/#/surprise">Or read a poem instead</a></p>
    </article>
    <script>
      (function () {
        // /poets, /works … typed as paths are meant as the page of that name (the Worker sends the
        // usual spellings there; this catches the rest, such as /Poets).
        var to = { poems: "poem", poem: "poem", poets: "poet", poet: "poet", works: "work", work: "work", guides: "guide", guide: "guide",
          eras: "eras", about: "about", blog: "blog", glossary: "glossary" }[location.pathname.replace(/^\/+|\/+$/g, "").toLowerCase()];
        if (to && location.pathname !== "/" + to + "/") { location.replace("/" + to + "/"); return; }
        // the quill's little animation: shown finished, and still, to readers who ask for less motion
        var quill = document.querySelector(".nf-quill");
        if (quill && quill.pauseAnimations && matchMedia("(prefers-reduced-motion: reduce)").matches) { quill.pauseAnimations(); quill.setCurrentTime(3.5); }
        document.getElementById("nf-search").addEventListener("submit", function (e) {
          e.preventDefault();
          var q = this.q.value.trim();
          location.href = "/#/poems" + (q ? "?q=" + encodeURIComponent(q) : "");
        });
      })();
    </script>"""
    return shell("Page not found", "This page is not in the Poetry Codex archive.", None, body)


def write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


WORK_FIELDS = ("slug", "title", "subtitle", "authorSlug", "author", "year", "type", "translator",
               "workGroup", "blurb")


def works_manifest(works):
    """work/works.json: every work as data/index.json lists it, without the notes and the stanza
    counts (about 150 KB compressed). app.js draws a work's contents page, a book's "Also in this
    archive" and the side-by-side view from it, so those pages never fetch the 32 MB index."""
    rows = []
    for w in works:
        row = {k: w[k] for k in WORK_FIELDS if w.get(k) not in (None, "")}
        row["sections"] = [{k: v for k, v in s.items() if k != "stanzas"} for s in w.get("sections") or []]
        rows.append(row)
    return "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows) + "\n]\n"


def prepare(idx):
    """What the pages say about each other: the names of the famous poems, the pairs of originals and
    translations, the one-part works, the guides of the works. Returns what main() still needs."""
    works = idx.get("works") or []
    ONE_PART.update(w["slug"] for w in works if len(w.get("sections") or []) == 1)
    famous = load_json("famous.json", {}).get("groups") or []
    forced = {p["id"] for g in famous for p in g["poems"] if p.get("as")}
    overrides = load_json("page-titles.json", {})
    load_pairs()
    paired = set(PAIRS["orig"]) | set(PAIRS["trans"])
    by_poet = {}
    for pid in paired:
        by_poet.setdefault(pid.rsplit("/", 1)[0], []).append(int(pid.rsplit("/", 1)[1]))
    cats = {p["slug"]: p.get("category") for p in idx["poets"]}
    for slug, ns in by_poet.items():
        d = load_json(f"poets/{slug}.json", {})
        poems = d.get("poems") or []
        names = Names(slug, poems, overrides, forced)
        for n in ns:
            if live(poems, n):
                p = poems[n]
                lang, _ = poem_lang({"category": cats.get(slug), "language": d.get("language")}, p, f"{slug}/{n}")
                POEM_INFO[f"{slug}/{n}"] = (names.full(n), lang, p.get("translator"))
    # The language of each work's text, for "The original (Latin)" and translationOfWork.
    poet_language = {}
    for w in works:
        a = w["authorSlug"]
        if a not in poet_language:
            poet_language[a] = load_json(f"poets/{a}.json", {}).get("language")
        own = load_json(f"works/{w['slug']}.json", {}).get("language")
        # "Andreas (Old English)" records its language only in its title.
        said = re.search(r"\(([A-Z][\w ]+?)(?: text)?\)\s*$", w["title"])
        said = said.group(1) if said and not w.get("translator") and lang_code(said.group(1)) else None
        tail = re.search(r"-(grc|orv)$", w["slug"])           # Digenis Akritis, the Lay of Igor
        said = said or (tail.group(1) if tail and not w.get("translator") else None)
        w["lang"] = text_lang(cats.get(a), w.get("translator"), own or poet_language[a] or said)
    guides = []
    gdir = os.path.join(ROOT, "data", "guides")
    for f in sorted(os.listdir(gdir)) if os.path.isdir(gdir) else []:
        if f.endswith(".json"):
            guides.append((f[:-5], load_json("guides/" + f, {})))
    for group, g in guides:
        for w in guide_works(g, group, works):
            GUIDES.setdefault(w["slug"], (group, guide_short(g), g))
    return famous, forced, overrides, guides


def main():
    idx = json.load(io.open(os.path.join(ROOT, "data", "index.json"), encoding="utf-8"))
    famous, forced, overrides, guides = prepare(idx)
    wikidata = load_json("wikidata.json", {})     # {poet slug: {"wikidata": "Q…", "wikipedia": "https://…"}}
    summaries = load_json("guide-summaries.json", {})   # {guide: its opening paragraph}
    all_works = {w["slug"]: w for w in idx.get("works") or []}

    # Rebuild from scratch so a removed poem's page does not linger.
    for d in ("poem", "poet", "work", "guide", "blog", "about", "glossary"):
        shutil.rmtree(os.path.join(ROOT, d), ignore_errors=True)
    for d in os.listdir(os.path.join(ROOT, "eras")) if os.path.isdir(os.path.join(ROOT, "eras")) else []:
        if os.path.isdir(os.path.join(ROOT, "eras", d)):       # the pages; the images beside them stay
            shutil.rmtree(os.path.join(ROOT, "eras", d))

    works_by_poet = {}
    for w in idx.get("works") or []:
        works_by_poet.setdefault(w["authorSlug"], []).append(w)
    group_size = {}
    for w in idx.get("works") or []:
        if w.get("workGroup"):
            group_size[w["workGroup"]] = group_size.get(w["workGroup"], 0) + 1

    load_mentions(blog_posts())
    POET_ROWS = []
    # Only the home page and the generated pages are listed: hash routes are not crawlable.
    maps = Sitemaps()
    poem_count = poet_count = work_count = section_count = 0
    titles = {}   # live poem id -> what lists call it (for redirect pages and the hubs)

    for poet_stub in idx["poets"]:
        slug = poet_stub["slug"]
        pf = os.path.join(ROOT, "data", "poets", slug + ".json")
        poems = []
        poet_language = None
        if os.path.exists(pf):
            pdata = json.load(io.open(pf, encoding="utf-8"))
            poems = pdata.get("poems") or []
            poet_language = pdata.get("language")
        works = works_by_poet.get(slug, [])
        names = Names(slug, poems, overrides, forced)
        for n, p in enumerate(poems):
            if not p.get("dupOf"):
                titles[f"{slug}/{n}"] = names.full(n)
        if not any(not p.get("dupOf") for p in poems) and not works:
            continue

        poet = {
            "slug": slug, "name": poet_stub["name"], "dates": poet_stub.get("dates"),
            "category": poet_stub.get("category"), "bio": poet_stub.get("bio") or [],
            "portrait": poet_stub.get("portrait"), "credit": poet_stub.get("credit"), "language": poet_language,
        }
        POET_ROWS.append({"slug": slug, "name": poet["name"], "dates": poet.get("dates")})
        wd = wikidata.get(slug) or {}
        same_as = ([f"https://www.wikidata.org/wiki/{wd['wikidata']}"] if wd.get("wikidata") else []) + (
            [wd["wikipedia"]] if wd.get("wikipedia") else [])
        poet_guides = list(dict.fromkeys(GUIDES[w["slug"]][:2] for w in works if w["slug"] in GUIDES))
        write(os.path.join(ROOT, "poet", slug, "index.html"),
              poet_page(poet, poems, works, names, poet_guides, same_as))
        maps.add("poets", f"/poet/{slug}/", poet["name"], poet["dates"], poet["bio"], poet["portrait"],
                 [w["title"] for w in works], [p["title"] for p in poems if not p.get("dupOf")])
        poet_count += 1

        for n, p in enumerate(poems):
            if p.get("dupOf"):
                continue          # a redirect page is written below, and no sitemap entry
            write(os.path.join(ROOT, "poem", slug, str(n), "index.html"),
                  poem_page(poet, poems, n, p, names))
            maps.add("poems", f"/poem/{slug}/{n}/", p["title"], p["author"], p["text"], p.get("translator"),
                     p.get("collection"), p.get("note"), read_notes("poems", slug, f"{n}.json"))
            poem_count += 1

        for stub in works:
            wf = os.path.join(ROOT, "data", "works", stub["slug"] + ".json")
            if not os.path.exists(wf):
                continue
            w = json.load(io.open(wf, encoding="utf-8"))
            w["lang"] = stub["lang"]
            grouped = group_size.get(w.get("workGroup"), 0) > 1
            others = other_translations(stub, idx.get("works") or [])
            sections = w.get("sections") or []
            write(os.path.join(ROOT, "work", w["slug"], "index.html"), work_page(w, poet, grouped, others, all_works))
            what = (w["title"], w.get("subtitle"), w["author"], w.get("translator"), w.get("blurb"))
            work_count += 1
            if len(sections) == 1:        # the text is on that page; its old address leads there
                maps.add("works", f"/work/{w['slug']}/", *what, sections[0].get("text"), read_notes(w["slug"], "0.json"))
                write(os.path.join(ROOT, "work", w["slug"], "0", "index.html"),
                      redirect_page(f"/work/{w['slug']}/", tidy(w["title"])))
                continue
            maps.add("works", f"/work/{w['slug']}/", *what, [s["title"] for s in sections])
            for i, s in enumerate(sections):
                write(os.path.join(ROOT, "work", w["slug"], str(i), "index.html"),
                      section_page(w, poet, grouped, i, others, all_works))
                maps.add("sections", f"/work/{w['slug']}/{i}/", w["title"], s["title"], s.get("text"), w.get("translator"),
                         read_notes(w["slug"], f"{i}.json"))
                section_count += 1
    write(os.path.join(ROOT, "work", "works.json"), works_manifest(idx.get("works") or []))

    # Retired poems and merged poets: a redirect page at the old address, not in the sitemap.
    redirect_count = 0
    for pid, target in (idx.get("retired") or {}).items():
        path = dup_path(target)
        if not path:
            continue                       # verify_split.py reports a malformed dupOf
        if target.startswith("work:"):
            wslug, i = target[5:].split("#")
            w, i = all_works.get(wslug) or {}, int(i)
            secs = w.get("sections") or []
            title = (w.get("title", "") + (" · " + secs[i]["title"] if i < len(secs) else "")) if w else ""
        else:
            title = titles.get(target, "")
        slug, n = pid.rsplit("/", 1)
        write(os.path.join(ROOT, "poem", slug, n, "index.html"), redirect_page(path, title, "poem"))
        redirect_count += 1
    poets_by_slug = {p["slug"]: p for p in idx["poets"]}
    for slug, into in (idx.get("merged") or {}).items():
        write(os.path.join(ROOT, "poet", slug, "index.html"),
              redirect_page(f"/poet/{into}/", (poets_by_slug.get(into) or {}).get("name", ""), "poet"))
        redirect_count += 1

    guide_sets = guide_groups(guides, idx)
    guide_cat = {group: cat for cat, items in guide_sets for group, _ in items}
    maps.add("core", "/", idx.get("count"), len(all_works), [g for g, _ in guides])
    maps.add("core", "/poet/", [p["name"] for p in POET_ROWS])
    maps.add("core", "/guide/", [(c, [g for g, _ in items]) for c, items in guide_sets])
    for group, g in guides:
        write(os.path.join(ROOT, "guide", group, "index.html"),
              guide_page(g, group, guide_works(g, group, idx.get("works") or []), summaries.get(group, ""), guide_cat.get(group)))
        maps.add("core", f"/guide/{group}/", {k: v for k, v in g.items() if k != "updated"}, summaries.get(group, ""))
    write(os.path.join(ROOT, "guide", "index.html"), guide_hub_page(guide_sets))
    print(f"study guides: {len(guides)} pages + the /guide/ hub")
    posts = blog_posts()
    if posts:
        cat_of = {(False, p["slug"]): p.get("category") for p in idx["poets"]}
        cat_of.update({(True, w["slug"]): cat_of.get((False, w["authorSlug"])) for w in idx.get("works") or []})
        write(os.path.join(ROOT, "blog", "index.html"), blog_index(posts))
        maps.add("core", "/blog/", [p["slug"] for p in posts])
        for post in posts:
            write(os.path.join(ROOT, "blog", post["slug"], "index.html"), blog_page(post, blog_image(post, cat_of)))
            maps.add("core", f"/blog/{post['slug']}/", post.get("title"), post.get("description"), post["body"])
    print(f"blog: {len(posts)} posts")

    write_poet_hub(POET_ROWS)
    hub_pages.build(sys.modules[__name__], idx, famous, guide_sets, titles, posts, maps)
    write(os.path.join(ROOT, "404.html"), not_found_page())
    write_llms_txt(idx, guide_sets, posts)
    update_home_meta(idx)
    files, urls, dated = maps.write(ROOT, write, esc)
    print(f"sitemap index: {files} child sitemaps, {dated} addresses with a date of change")

    print(f"poet pages: {poet_count}")
    print(f"poem pages: {poem_count}")
    print(f"work pages: {work_count} (+ {section_count} sections)")
    print(f"sitemap urls: {urls}")
    print(f"redirect pages (retired poems, merged poets): {redirect_count}")


def poet_hub_page(poets):
    """/poet/: every poet as a plain link, earliest first (the order of data/index.json), so
    crawlers reach every poet page from one page that the home page and every static page's
    footer link to. The editor's ruling (21 Oct 2026): no count of poets anywhere on it."""
    links = " · ".join(
        f'<a href="/poet/{esc(p["slug"])}/">{esc(p["name"])}</a>'
        + (f' <span class="ph-dates">{esc(p["dates"])}</span>' if p.get("dates") else "")
        for p in poets)
    canonical = f"{SITE}/poet/"
    title = "All poets, earliest first"
    description = ("Every poet in the Poetry Codex, from the oldest songs and epics to the early "
                   "twentieth century, in order of time. Each name opens the poet's page of poems and works.")
    body = f"""    <article class="detail poet-hub">
      {crumbs()}
      <p class="detail-subject">The poets of the Codex</p>
      <h1 class="detail-title">{title}</h1>
      <p class="page-sub">{esc(description)}</p>
      <nav class="ph-list" aria-label="Poets">
        {links}
      </nav>
    </article>"""
    ld = ld_json({"@type": "CollectionPage", "name": title, "description": description, "url": canonical,
                  "inLanguage": "en", "isPartOf": {"@type": "WebSite", "name": "Poetry Codex", "url": SITE + "/"}},
                 breadcrumbs((title, None)))
    return shell(title, description, canonical, body, og_type="website", ld=ld)


def write_poet_hub(poets):
    write(os.path.join(ROOT, "poet", "index.html"), poet_hub_page(poets))
    print("poet hub page: " + str(len(poets)) + " poet links")


# ---------- /guide/ hub and llms.txt ----------
def category_order():
    """CATEGORY_ORDER from app.js, so the guide hub follows the home page's order of traditions."""
    src = io.open(os.path.join(ROOT, "app.js"), encoding="utf-8").read()
    m = re.search(r"const CATEGORY_ORDER = \[(.*?)\];", src, re.S)
    return re.findall(r'"([^"]+)"', m.group(1)) if m else []


def strip_article(title):
    return re.sub(r"^(The|A|An) ", "", title or "").lower()


def guide_groups(guides, idx):
    """The guides grouped by the tradition (poet category) of the work's author, in the home
    page's order; a guide whose work cannot be found goes under "Other works" at the end."""
    cat_of = {p["slug"]: p.get("category") for p in idx["poets"]}
    works = idx.get("works") or []
    sets = {}
    for group, g in guides:
        w = next(iter(guide_works(g, group, works)), None)
        cat = (cat_of.get(w["authorSlug"]) if w else None) or "Other works"
        sets.setdefault(cat, []).append((group, g))
    order = category_order()
    cats = sorted(sets, key=lambda c: (order.index(c) if c in order else len(order), c))
    return [(c, sorted(sets[c], key=lambda gg: strip_article(gg[1].get("title")))) for c in cats]


def guide_hub_page(guide_sets):
    """/guide/: every study guide as a plain link, by tradition. No count of poets anywhere on it
    (the editor's ruling of 21 Oct 2026, as for /poet/)."""
    sections = []
    for cat, items in guide_sets:
        rows = "\n".join(
            f'          <li><a href="/guide/{esc(group)}/"><span class="pl-title">{esc(g.get("title", ""))}</span>'
            + (f'<span class="pl-sub">{esc(g["author"])}</span>' if g.get("author") else "") + "</a></li>"
            for group, g in items)
        sections.append(f"""      <section class="poet-poems">
        <h2>{esc(cat)}</h2>
        <ul class="poem-links">
{rows}
        </ul>
      </section>""")
    canonical = f"{SITE}/guide/"
    title = "Study guides"
    description = ("The Poetry Codex study guides to the great poems, epics and plays: summary and analysis of "
                   "every book, characters, themes, critical debates, key passages, questions and a scholarly "
                   "bibliography, written by the editors.")
    body = f"""    <article class="detail guide-hub">
      {crumbs()}
      <p class="detail-subject">Reading the great works</p>
      <h1 class="detail-title">{title}</h1>
      <p class="page-sub">{esc(description)}</p>
{chr(10).join(sections)}
    </article>"""
    ld = ld_json({"@type": "CollectionPage", "name": title, "description": description, "url": canonical,
                  "inLanguage": "en", "isPartOf": {"@type": "WebSite", "name": "Poetry Codex", "url": SITE + "/"}},
                 breadcrumbs((title, None)))
    return shell(title, description, canonical, body, og_type="website", ld=ld)


# Work types counted as prose in the "Ancient sources in prose" list of llms.txt.
ANCIENT_PROSE_TYPES = {"History", "Biography", "Philosophical dialogue", "Oration", "Letters", "Treatise",
                       "Philosophy", "Philosophical treatise", "Chronicle", "Philosophical essays", "Essays",
                       "Dialogue", "Encyclopaedia", "Literary criticism", "Travel writing", "Mythography",
                       "Character sketches", "Law code", "Wisdom literature", "Autobiography",
                       "Philosophical memoir", "Satirical prose"}
ANCIENT_CATS = ("Ancient Greek & Roman", "Ancient Near East")


def llms_txt(idx, guide_sets, posts):
    """llms.txt (https://llmstxt.org): the site described for AI assistants. Generated, so it
    lists every guide and article and never falls behind the archive. It says no more about who
    makes the site than the About page does, names no one, and gives no count of poets."""
    works = idx.get("works") or []
    cat_of = {p["slug"]: p.get("category") for p in idx["poets"]}
    count = idx.get("count") or 0
    held = f"over {count // 1000 * 1000:,} poems" if count >= 1000 else "thousands of poems"
    L = ["# Poetry Codex", "",
         f"> Poetry Codex (https://poetrycodex.com) is a free, advertisement-free reading archive of the world's "
         f"poetry in the public domain. It holds {held} and the great epics in their classic translations, from "
         f"Gilgamesh, Homer and the Mahabharata to the early twentieth century, with the ancient sources of "
         f"Greece and Rome in prose and verse, and study guides and line-by-line study notes written by its "
         f"editors. Every text is in the public domain; translations were published "
         f"before 1931 and name their translator. The editors' guides and notes are original.",
         "", "## What is here", "",
         f"- Poems: {SITE}/poem/<poet>/<n>/ (one page per poem, with its source, translator and date)",
         f"- Poets: {SITE}/poet/<poet>/ (biography and list of works); every poet, earliest first: {SITE}/poet/",
         f"- Famous poems, chosen by the editors: {SITE}/poem/",
         f"- Traditions, from the Ancient Near East to the moderns, each with an introduction: {SITE}/eras/",
         f"- Long works and epics, with every book or canto on its own page: {SITE}/work/<work>/; all of them by kind: {SITE}/work/",
         f"- Study guides (summary and analysis of every book, characters, themes, critical debates, key passages, "
         f"questions and a scholarly bibliography): {SITE}/guide/",
         f"- Glossary of poetic terms, each defined and shown in poems from the archive: {SITE}/glossary/",
         f"- Articles by the editors: {SITE}/blog/",
         f"- About the archive, its texts and its editors: {SITE}/about/",
         f"- Sitemap of all pages: {SITE}/sitemap.xml",
         "", "## Study guides", "", f"All guides on one page: {SITE}/guide/"]
    for cat, items in guide_sets:
        L += ["", f"### {cat}", ""]
        for group, g in items:
            by = f" ({g['author']})" if g.get("author") else ""
            L.append(f"- {g.get('title', '')}{by}: {SITE}/guide/{group}/")
    if posts:
        L += ["", "## Articles", "", f"- Notes from the Codex (the editors' blog): {SITE}/blog/"]
        for p in posts:
            L.append(f"- {p.get('title', '')}: {SITE}/blog/{p['slug']}/")

    # The major works: one line per epic of twelve books or more (one translation stands for its
    # group), and one line per ancient author of prose (their poet page lists all their works).
    groups = {}
    for w in works:
        groups.setdefault(w.get("workGroup") or w["slug"], []).append(w)
    epics, prose = [], {}
    for g, ws in groups.items():
        w = next((x for x in ws if x["slug"] == g), ws[0])
        t = (w.get("type") or "").lower()
        if "epic" in t and "mock" not in t and max(len(x.get("sections") or []) for x in ws) >= 12:
            epics.append(w)
        elif cat_of.get(w["authorSlug"]) in ANCIENT_CATS and w.get("type") in ANCIENT_PROSE_TYPES:
            prose.setdefault(w["authorSlug"], [w["author"], []])[1].append(w["title"])
    if epics or prose:
        L += ["", "## Major works"]
    if epics:
        L += ["", "### Epics (twelve books or more)", ""]
        for w in sorted(epics, key=lambda w: strip_article(w["title"])):
            L.append(f"- {w['title']} ({w['author']}): {SITE}/work/{w['slug']}/")
    if prose:
        L += ["", "### Ancient sources in prose (history, philosophy, oratory, biography, letters)", ""]
        for slug, (author, titles) in sorted(prose.items(), key=lambda kv: kv[1][0].lower()):
            shown = "; ".join(titles[:4]) + ("; and others" if len(titles) > 4 else "")
            L.append(f"- {author}: {shown}: {SITE}/poet/{slug}/")
    L += ["", "## Citing", "",
          "Each poem page gives its source edition and translator. To cite the editors' study guides: "
          "\"Poetry Codex editors, '<Title>: Study Guide', Poetry Codex, <URL>, accessed <date>.\""]
    return "\n".join(L) + "\n"


def write_llms_txt(idx, guide_sets, posts):
    text = llms_txt(idx, guide_sets, posts)
    write(os.path.join(ROOT, "llms.txt"), text)
    print("llms.txt: " + str(text.count("\n")) + " lines")

def update_home_meta(idx):
    """Keep the counts in index.html current: its description, its link preview and its schema.org
    description (poems rounded down to the thousand, long works to the hundred; never a count of
    poets), and the "Explore" links between their two comments (hub_pages.explore_block)."""
    poems = f"{(idx.get('count') or len(idx.get('poems', []))) // 1000 * 1000:,}"
    works = f"{len(idx.get('works') or []) // 100 * 100:,}"
    desc = (f"A free reading archive of poetry in the public domain: more than {poems} poems, from Homer "
            "and Anglo-Saxon verse to the early twentieth century, with the great epics, ancient histories "
            "and plays, study guides and line notes.")
    og = (f"More than {poems} poems, from Homer and Anglo-Saxon verse to the early twentieth century. "
          "Every text in the public domain, with study guides, line notes and the great epics in many translations.")
    path = os.path.join(ROOT, "index.html")
    with open(path, encoding="utf-8", newline="") as f:
        old = f.read()
    new = re.sub(r'(<meta name="description" content=")[^"]*(")', lambda m: m.group(1) + html.escape(desc, quote=True) + m.group(2), old, count=1)
    for prop in ("og:description", "twitter:description"):
        new = re.sub(r'(<meta (?:property|name)="' + prop + r'" content=")[^"]*(")', lambda m: m.group(1) + html.escape(og, quote=True) + m.group(2), new, count=1)
    new = re.sub(r"more than [\d,]+ poems and [\d,]+ long works", f"more than {poems} poems and {works} long works", new)
    nl = "\r\n" if "\r\n" in old else "\n"
    block = hub_pages.explore_block().replace("\n", nl)
    new, found = re.subn(r"(<!-- explore:start[^>]*-->).*?(<!-- explore:end -->)",
                         lambda m: m.group(1) + nl + block + nl + "  " + m.group(2), new, flags=re.S)
    if not found:
        sys.exit("index.html has lost the explore:start / explore:end comments")
    if new != old:
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(new)
    print(f"index.html: more than {poems} poems, {works} long works; the Explore links")


if __name__ == "__main__":
    main()
