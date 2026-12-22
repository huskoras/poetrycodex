"""The hub pages: the pages between "every poet" and a single poem. Called by tools/build_pages.py
(main() runs build(), and update_home_meta() asks for explore_block()); not run by itself.

    /eras/ and /eras/<slug>/   the traditions, each with an introduction (data/eras.json), its artwork
                               (data/era-art.json), poems to begin with, guides, long works and poets
    /work/                     every long work, by kind, the versions of one work together
    /poem/                     famous poems (data/famous.json), and the poems with editors' notes
    /about/                    renderAbout() of app.js as a plain page, with how texts are chosen
    /glossary/, /glossary/<t>/ data/glossary.json
    the "Explore" links of the home page (data/home-links.json)

No page says how many poets there are (the editor's ruling of 21 Oct 2026).
"""
import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bp = None              # the running build_pages module: shell, esc, crumbs, write ...
STATE = {}             # what build() worked out and explore_block() needs


def _slugs():
    """CATEGORY_SLUGS of app.js, so /eras/<slug>/ and the app's #/category/<slug> agree."""
    src = io.open(os.path.join(ROOT, "app.js"), encoding="utf-8").read()
    block = re.search(r"const CATEGORY_SLUGS = \{(.*?)\};", src, re.S).group(1)
    return dict(re.findall(r'"([^"]+)": "([^"]+)"', block))


ERA_SLUGS = _slugs()


def era_slug(category):
    return ERA_SLUGS.get(category)


def collection_ld(title, description, path, trail=()):
    return bp.ld_json(
        {"@type": "CollectionPage", "name": title, "description": description, "url": bp.SITE + path, "inLanguage": "en",
         "isPartOf": {"@type": "WebSite", "name": "Poetry Codex", "url": bp.SITE + "/"}},
        bp.breadcrumbs(*bp.absolute(trail), (title, None)))


def page(path, title, description, body, trail=(), image=None, ld=None, page_title=None):
    kw = {"image": image} if image else {}
    html = bp.shell(page_title or title, description, bp.SITE + path, body, og_type="website",
                    ld=ld or collection_ld(title, description, path, trail), **kw)
    bp.write(os.path.join(ROOT, *path.strip("/").split("/"), "index.html"), html)


# ---------- lists ----------
def poem_item(pid, idx_poem, name, title_lang=""):
    esc = bp.esc
    by = idx_poem["author"] if "author" in idx_poem else ""
    tr = bp.translator_names(idx_poem.get("translator"))
    sub = by + (f", trans. {' & '.join(tr)}" if tr else "")
    return (f'<li><a href="/poem/{pid}/"><span class="pl-title"{title_lang}>{esc(name)}</span>'
            f'<span class="pl-sub">{esc(sub)}</span></a></li>')


def recommended():
    src = io.open(os.path.join(ROOT, "app.js"), encoding="utf-8").read()
    m = re.search(r"const RECOMMENDED = \{(.*?)\};", src, re.S)
    return dict(re.findall(r'"?([\w-]+)"?: "([^"]+)"', m.group(1))) if m else {}


def work_groups(works, names, rec):
    """[(title, author, lead work, versions)]: the versions of one original in one row, alphabetical."""
    groups = {}
    for w in works:
        groups.setdefault(w.get("workGroup") or w["slug"], []).append(w)
    rows = []
    for g, ws in groups.items():
        ws = sorted(ws, key=lambda w: (bool(w.get("translator")), version_year(w) or "9999"))
        lead = next((w for w in ws if w["slug"] == rec.get(g)), None) or next((w for w in ws if w.get("translator")), ws[0])
        title = bp.build_suggest.group_title(ws, names) if len(ws) > 1 else ws[0]["title"]
        rows.append((bp.tidy(title), lead["author"], lead, ws))
    latin = lambda t: 0 if re.match(r"\W*[A-Za-zÀ-ž0-9]", t) else 1
    return sorted(rows, key=lambda r: (latin(r[0]), bp.build_suggest.fold(bp.strip_article(r[0])) or r[0], r[1]))


def version_year(w):
    """The first year in the translator's brackets: "(1791; Southey's edition, 1860)" is 1791."""
    m = re.search(r"\(([^)]*)\)\s*$", w.get("translator") or "")
    return (re.findall(r"\d{4}", m.group(1)) or [""])[0] if m else ""


def version_short(w):
    """"Dryden 1697", "Surrey 1557", "Latin"."""
    names = bp.translator_names(w.get("translator"))
    if names:
        title = re.search(r"\b(?:Earl|Bishop|Lord) of (\w+)", w["translator"])
        last = title.group(1) if title else " & ".join(n.split()[-1] for n in names)
        return f"{last} {version_year(w)}".strip()
    lang = bp.language_name(w.get("lang"))
    return lang if lang and w.get("lang") != "en" else bp.tidy(w["title"])


def works_list(rows, with_author=True):
    esc = bp.esc
    out = []
    for title, author, lead, ws in rows:
        by = f' <span class="wk-by">{esc(author)}</span>' if with_author and author else ""
        eds = ""
        if len(ws) > 1:
            eds = '<span class="wk-eds">' + " · ".join(
                f'<a href="/work/{w["slug"]}/">{esc(version_short(w))}</a>' for w in ws) + "</span>"
        guide = ""
        if lead["slug"] in bp.GUIDES:
            guide = f' <a class="wk-guide" href="/guide/{bp.GUIDES[lead["slug"]][0]}/">Study guide</a>'
        out.append(f'<li><a class="wk-t" href="/work/{lead["slug"]}/">{esc(title)}</a>{by}{guide}{eds}</li>')
    return '<ul class="wk-list">' + "\n".join(out) + "</ul>"


# ---------- /eras/ ----------
def artefact(slug, art):
    """The era page's showpiece, as eraArtHTML in app.js draws it."""
    esc = bp.esc
    if slug == "ancient-greek-roman":
        return bp.AGATE_HTML
    a = art.get(slug)
    if not a:
        return ""
    meta = "<br>".join(esc(x) for x in a["meta"].split(" · "))
    return f"""
      <figure class="artefact">
        <div class="artefact-case">
          <a class="artefact-img" href="/eras/{slug}-1200.webp"><img src="/eras/{slug}-640.webp" srcset="/eras/{slug}-640.webp 640w, /eras/{slug}-1200.webp 1200w" sizes="(max-width: 760px) 92vw, 720px" width="{a["w"]}" height="{a["h"]}" loading="lazy" alt="{esc(a["title"])}" /></a>
        </div>
        <figcaption>
          <div class="artefact-head">
            <p class="artefact-kicker">{esc(a["kicker"])}</p>
            <h2 class="artefact-title">{esc(a["title"])}</h2>
            <p class="artefact-meta">{meta}</p>
          </div>
          <div class="artefact-text">
            {"".join(f"<p>{esc(t)}</p>" for t in a["paras"])}
            <p class="artefact-credit"><a href="{esc(a["page"])}" rel="noopener">{esc(a["credit"])}</a></p>
          </div>
        </figcaption>
      </figure>"""


def era_pages(idx, order, famous, guide_sets, titles, poems, maps):
    esc = bp.esc
    eras = bp.load_json("eras.json", {})
    art = bp.load_json("era-art.json", {})
    names, rec = bp.build_suggest.group_names(), recommended()
    cat_of = {p["slug"]: p.get("category") for p in idx["poets"]}
    guides = dict(guide_sets)
    fam = {g["tradition"]: g["poems"] for g in famous}
    size = {}
    for p in idx["poets"]:
        size[p["slug"]] = (p.get("poemCount") or 0) + (p.get("workCount") or 0)
    cards = []
    for cat in order:
        slug = era_slug(cat)
        intro = (eras.get(slug) or {}).get("intro") or []
        poets = [p for p in idx["poets"] if p.get("category") == cat and size[p["slug"]]]
        if not slug or not poets:
            continue
        works = [w for w in idx.get("works") or [] if cat_of.get(w["authorSlug"]) == cat]
        path = f"/eras/{slug}/"
        chosen = [(p["id"], p.get("as") or titles[p["id"]]) for p in fam.get(cat, []) if p["id"] in titles]
        if len(chosen) < 6:       # few famous poems in the list: the first poem of the fullest poets
            have = {pid.rsplit("/", 1)[0] for pid, _ in chosen}
            for p in sorted(poets, key=lambda p: -size[p["slug"]]):
                first = next((f"{p['slug']}/{n}" for n in range(p.get("poemCount") or 0) if f"{p['slug']}/{n}" in titles), None)
                if first and p["slug"] not in have and len(chosen) < 10:
                    chosen.append((first, titles[first]))
        blocks = []
        if chosen:
            rows = "\n".join(poem_item(pid, poems[pid], name) for pid, name in chosen)
            blocks.append(f'<section class="poet-poems era-lists"><h2>Poems to begin with</h2>\n<ul class="poem-links">{rows}</ul></section>')
        if guides.get(cat):
            rows = "\n".join(f'<li><a href="/guide/{g}/"><span class="pl-title">{esc(d["title"])}</span>'
                             f'<span class="pl-sub">{esc(d.get("author", ""))}</span></a></li>' for g, d in guides[cat])
            blocks.append(f'<section class="poet-poems era-lists"><h2>Study guides</h2>\n<ul class="poem-links">{rows}</ul></section>')
        blocks.append(artefact(slug, art))
        if works:
            blocks.append('<section class="poet-poems"><h2>Epics, plays and other long works</h2>\n'
                          + works_list(work_groups(works, names, rec)) + "</section>")
        links = " · ".join(f'<a href="/poet/{p["slug"]}/">{esc(p["name"])}</a>'
                           + (f' <span class="ph-dates">{esc(p["dates"])}</span>' if p.get("dates") else "") for p in poets)
        blocks.append(f'<section class="poet-poems poet-hub"><h2>Poets, earliest first</h2>\n<nav class="ph-list" aria-label="Poets">{links}</nav></section>')
        trail = [("Traditions", "/eras/")]
        title = f"{cat} Poetry"
        body = f"""    <article class="detail era-page">
      {bp.crumbs(*trail)}
      <h1 class="detail-title">{esc(title)}</h1>
      <div class="era-intro">{"".join(f"<p>{esc(t)}</p>" for t in intro)}</div>
      {chr(10).join(blocks)}
      <p class="read-in-archive"><a href="/#/category/{slug}">Every poem of this tradition, A–Z, in the reader</a></p>
    </article>"""
        description = bp.cut(intro[0]) if intro else f"{cat} poetry in the Poetry Codex: poems, long works and poets."
        page(path, title, description, body, trail, image=bp.era_image(cat), page_title=f"{title}: Poems, Poets and Long Works")
        maps.add("core", path, intro, [pid for pid, _ in chosen], [w["slug"] for w in works], [p["name"] for p in poets])
        img = (f'<img src="/eras/{slug}-640.webp" width="{art[slug]["w"]}" height="{art[slug]["h"]}" loading="lazy" alt="">'
               if slug in art and os.path.exists(os.path.join(ROOT, "eras", slug + "-640.webp"))
               else '<img src="/agate2-640.webp" width="640" height="402" loading="lazy" alt="">' if slug == "ancient-greek-roman"
               else '<img class="is-coin" src="/coin-300.webp" width="300" height="300" loading="lazy" alt="">')
        cards.append((cat, path, img, (eras.get(slug) or {}).get("short") or ""))
    rows = "\n".join(f'<li><a href="{path}"><span class="era-pic">{img}</span><span class="era-txt"><span class="pl-title">{esc(cat)}</span>'
                     f'<span class="era-first">{esc(first)}</span></span></a></li>' for cat, path, img, first in cards)
    title = "The traditions of poetry"
    description = ("The world's poetry by tradition, from ancient Mesopotamia, Greece and Rome to the moderns: for each, "
                   "an introduction, poems to begin with, its epics and plays, study guides and its poets.")
    body = f"""    <article class="detail era-hub">
      {bp.crumbs()}
      <h1 class="detail-title">{title}</h1>
      <p class="page-sub">{esc(description)}</p>
      <ul class="era-cards">
{rows}
      </ul>
    </article>"""
    page("/eras/", title, description, body, page_title="Poetry by Tradition and Era")
    maps.add("core", "/eras/", [c[0] for c in cards])
    return [(cat, path) for cat, path, _, _ in cards]


# ---------- /work/ ----------
KINDS = [
    ("Epics and heroic poems", "epics"),
    ("Romances, tales and other narrative poems", "narrative"),
    ("Plays and verse drama", "plays"),
    ("Satires and mock epics", "satires"),
    ("Poems of instruction, reflection and faith, and other long poems", "didactic"),
    ("Collections, song cycles and sequences", "collections"),
    ("Histories, lives, speeches, letters and prose tales", "history"),
    ("Philosophy and essays", "philosophy"),
]


def work_kind(w):
    """Which list of /work/ a work belongs in, from its `type`."""
    t = re.sub(r"\([^)]*\)", "", w.get("type") or "").lower()
    has = lambda r: re.search(r, t)
    if bp.work_kind(w) == "Play" or has(r"\bdrama\b|\bdramatic (poem|sketch)|zaju|satyr"):
        return "plays"
    if has(r"verse novel|chantefable|dramatic monologue"):
        return "narrative"
    if has(r"mock|satir|comic"):
        return "satires"
    if has(r"philosoph(y|ical (dialogue|treatise|memoir|essays))|treatise|dialogue$|dialogues|essays|criticism|wisdom"):
        return "philosophy"
    if has(r"histor(y|ies)$|biograph(y|ies)$|chronicle|oration|^letters|travel|mythography|encyclop|law code|character sk|novel$|prose romance"):
        return "history"
    if has(r"epic|heroic|saga|chanson de geste"):
        return "epics"
    if has(r"anthology|collection|cycle|sequence|psalter|songs?\b|hymns?\b|lyric|ode|quatrain|prose|sayings|fables|fragments|satires|ballad opera|pastoral poems|formulas|ritual|ceremon|funerary|verse and"):
        return "collections"
    if has(r"narrative|romance|tale|lay\b|legend|ballad|idyll|novel|visionary|metrical|historical|eclogue"):
        return "narrative"
    return "didactic"


def work_hub(idx, maps):
    esc = bp.esc
    names, rec = bp.build_suggest.group_names(), recommended()
    works = idx.get("works") or []
    # A group goes where its first version goes, so an original and its prose translation stay together.
    first = {}
    for w in works:
        first.setdefault(w.get("workGroup") or w["slug"], work_kind(w))
    by = {}
    for w in works:
        by.setdefault(first[w.get("workGroup") or w["slug"]], []).append(w)
    blocks, jump = [], []
    for label, key in KINDS:
        if by.get(key):
            jump.append(f'<a href="#{key}">{label}</a>')
            blocks.append(f'<section class="poet-poems" id="{key}"><h2>{label}</h2>\n{works_list(work_groups(by[key], names, rec))}</section>')
    title = "Epics, plays and long works"
    description = ("Every long work in the Poetry Codex, complete and free to read: epics, romances, plays, satires, "
                   "philosophy and ancient history, with the translations of each work side by side and study guides to the great ones.")
    body = f"""    <article class="detail work-hub">
      {bp.crumbs()}
      <h1 class="detail-title">{title}</h1>
      <p class="page-sub">{esc(description)}</p>
      <p class="page-jump">{" · ".join(jump)}</p>
      {chr(10).join(blocks)}
    </article>"""
    page("/work/", title, description, body, page_title="Epics, Plays and Long Poems: Full Texts")
    maps.add("core", "/work/", [w["slug"] for w in works])


# ---------- /poem/ ----------
def poem_hub(idx, order, famous, titles, poems, maps):
    esc = bp.esc
    fam = {g["tradition"]: g["poems"] for g in famous}
    blocks, jump, ids = [], [], []
    for cat in order:
        rows = [(p["id"], p.get("as") or titles[p["id"]]) for p in fam.get(cat, []) if p["id"] in titles]
        if not rows:
            continue
        slug = era_slug(cat)
        ids += [pid for pid, _ in rows]
        jump.append(f'<a href="#{slug}">{esc(cat)}</a>')
        blocks.append(f'<section class="poet-poems era-lists" id="{slug}"><h2><a href="/eras/{slug}/">{esc(cat)}</a></h2>\n<ul class="poem-links">'
                      + "\n".join(poem_item(pid, poems[pid], name) for pid, name in rows) + "</ul></section>")
    # The poems with study notes: the editors' own writing, one line a poet.
    noted = {}
    for pid in bp.load_json("glosses/poems/index.json", []):
        if pid in titles:
            noted.setdefault(pid.rsplit("/", 1)[0], []).append(pid)
    rank = {p["slug"]: n for n, p in enumerate(idx["poets"])}
    poet_name = {p["slug"]: p["name"] for p in idx["poets"]}
    rows = "\n".join(
        f'<li><a class="wk-t" href="/poet/{s}/">{esc(poet_name[s])}</a> <span class="wk-eds">' + " · ".join(
            f'<a href="/poem/{pid}/">{esc(titles[pid])}</a>' for pid in sorted(noted[s], key=lambda x: int(x.rsplit("/", 1)[1]))) + "</span></li>"
        for s in sorted(noted, key=lambda s: rank.get(s, 0)))
    if rows:
        jump.append('<a href="#notes">Poems with study notes</a>')
        blocks.append('<section class="poet-poems" id="notes"><h2>Poems with study notes by the editors</h2>\n'
                      f'<ul class="wk-list">{rows}</ul></section>')
    title = "Famous poems"
    description = ("Famous poems from the whole of world poetry, chosen by the editors and given complete: Sappho and Horace, "
                   "Shakespeare's sonnets, Donne, Blake, Keats, Dickinson, Whitman, Yeats, Rilke and many more.")
    body = f"""    <article class="detail poem-hub">
      {bp.crumbs()}
      <h1 class="detail-title">{title}</h1>
      <p class="page-sub">{esc(description)}</p>
      <p class="read-in-archive"><a href="/#/poems">Browse every poem, A–Z, by subject or form, in the reader</a></p>
      <p class="page-jump">{" · ".join(jump)}</p>
      {chr(10).join(blocks)}
    </article>"""
    page("/poem/", title, description, body, page_title="Famous Poems, from Sappho to Yeats")
    maps.add("core", "/poem/", ids, noted)


# ---------- /about/ ----------
def about_page(idx, order, maps):
    count = f"{(idx.get('count') or 0) // 1000 * 1000:,}"
    title = "About Poetry Codex"
    description = ("Poetry Codex is a free reading archive of public-domain poetry, without advertising: complete poems, epics and verse "
                   "plays in English and in their original languages, every translator named, with study guides and notes by its editors.")
    body = f"""    <article class="about">
      {bp.crumbs()}
      <img class="about-coin" src="/coin-300.webp" width="300" height="300" alt="Gold medallion of Alexander the Great" />
      <h1>{title}</h1>
      <p>Poetry Codex is a free reading archive of the world's poetry in the public domain, without advertising. It publishes complete
      poems, epics and verse plays in English and in their original languages, names the translator of every translation, and adds the
      poets' lives, study guides and line notes written by its editors.</p>
      <p>The archive holds more than {count} poems in {len(order)} traditions, from the ancient world, the Greek and Roman epics and
      Anglo-Saxon verse through the Middle Ages, the Renaissance, the Romantics and the Victorians to the early twentieth century.
      Long works are given complete wherever the printed source allows, and every text is free of copyright. You need no account to read it.</p>
      <p>Good places to start: <a href="/poem/">famous poems</a>, the <a href="/eras/">traditions</a>, the
      <a href="/work/">epics, plays and long works</a>, the <a href="/guide/">study guides</a>, the
      <a href="/glossary/">glossary of poetic terms</a> and the <a href="/blog/">editors' articles</a>.</p>

      <h2>Why this exists</h2>
      <p>Great poems are easy to find online; good texts of them are not. A reader is often offered a fragment that does not say it is
      one, a modernised version without a word about it, or a page buried in advertising. Poetry Codex begins from a different
      premise: every text whole, every translator credited, and nothing between the reader and the poem.</p>

      <h2>How the texts are chosen</h2>
      <p>A text can join the archive when it is in the public domain. Translations were published before 1931 and name their
      translator. Texts keep the wording of the edition they were taken from, including old spelling; they are not modernised or
      shortened. Where several older translations of one work exist, the archive tries to hold them side by side, so that readers
      can compare them, and more and more originals stand beside their translations.</p>

      <h2>Who writes the guides and notes</h2>
      <p>The study guides, line notes, Codex Notes, glossary and articles are written for this site by the Poetry Codex editors. The guides
      and the line notes list the scholarship they rely on, with full references.</p>

      <h2>Corrections and suggestions</h2>
      <p>If you find a misprint, a wrong attribution or a doubtful statement, please write to
      <a href="mailto:admin@poetrycodex.com">admin@poetrycodex.com</a> with the address of the page. If a poem you would expect to
      find is missing, tell us that too: it can join the archive if its author died long ago and, for a translation, if the English
      version was published before 1931.</p>

      <h2>How to cite</h2>
      <p>Every poem and every part of a long work has a permanent address and, below the text, ready-made MLA and Chicago references
      (“Cite this poem”). A study guide or an article can be cited as the work of “Poetry Codex editors”, with its title,
      address and the date you read it.</p>

      <h2>Reading in the archive</h2>
      <ul class="about-list">
        <li><strong>Whole works.</strong> The epics and long poems book by book, many with translations side by side.</li>
        <li><strong>Your shelf and notes.</strong> In the <a href="/">reader</a> you can save texts, highlight lines and write beside
        them. Signing in is optional and only keeps them on all your devices.</li>
        <li><strong>Learn by heart.</strong> Practise a passage line by line until it stays.</li>
        <li><strong>Listen.</strong> Have a poem read aloud by your own device.</li>
      </ul>

      <h2>Images and the emblem</h2>
      <p>The poet portraits are public-domain works, courtesy of Wikimedia Commons, and each carries its credit. The archive's
      emblem is the gold <a href="https://art.thewalters.org/object/59.1/" rel="noopener">Medallion with Alexander the Great</a>, Roman,
      about 215–243 CE, in the Walters Art Museum, Baltimore (59.1), which has placed its photographs in the public domain. We
      thank the museum for its generosity.</p>

      <h2>Contact</h2>
      <p>Scholars, teachers and readers are welcome to write to <a href="mailto:admin@poetrycodex.com">admin@poetrycodex.com</a>.
      See also <a href="/privacy/">Privacy</a> and <a href="/terms/">Terms</a>.</p>
    </article>"""
    ld = bp.ld_json({"@type": "AboutPage", "name": title, "description": description, "url": bp.SITE + "/about/", "inLanguage": "en",
                     "mainEntity": {"@type": "Organization", "@id": bp.SITE + "/#org", "name": "Poetry Codex", "url": bp.SITE + "/",
                                    "logo": bp.SITE + "/icon-512.png", "email": "admin@poetrycodex.com"}},
                    bp.breadcrumbs((title, None)))
    page("/about/", title, description, body, ld=ld)
    maps.add("core", "/about/", re.sub(r"[\d,]+ poems", "", body))


# ---------- /glossary/ ----------
KIND_LABEL = {"form": "Form", "genre": "Kind of poem", "stanza": "Stanza", "metre": "Metre", "device": "Device", "theme": "Theme"}


def source_name(u):
    from urllib.parse import unquote
    if "wikipedia.org" in u:
        return "Wikipedia: " + re.sub(r"#.*", "", unquote(u.split("/wiki/")[-1])).replace("_", " ")
    if "archive.org" in u:
        return "Internet Archive"
    return re.sub(r"^https?://(www\.)?", "", u).split("/")[0]


def glossary_pages(titles, maps):
    esc = bp.esc
    terms = bp.load_json("glossary.json", {}).get("terms") or []
    if not terms:
        return
    fold = bp.build_suggest.fold
    terms = sorted(terms, key=lambda t: fold(t["term"]))
    by_slug = {t["slug"]: t for t in terms}
    trail = [("Glossary", "/glossary/")]
    for t in terms:
        exs = []
        for x in t.get("examples") or []:
            m = re.match(r"work:([\w-]+)/(\d+)$", x["ref"])
            if not m and x["ref"] not in titles:
                continue                                  # the poem has been retired
            href = bp.part_path(m.group(1), int(m.group(2))) if m else f"/poem/{x['ref']}/"
            la = f' lang="{esc(x["lang"])}"' if x.get("lang") else ""
            tr = f' · {esc(bp.translated_by(x["translator"]))}' if x.get("translator") else ""
            lines = "".join(f'<span class="term-ql">{esc(l)}</span>' for l in x.get("lines") or [])
            why = f'<p class="term-why">{esc(x["why"])}</p>' if x.get("why") else ""
            exs.append(f"""<figure class="term-ex">
          <blockquote cite="{esc(bp.SITE + href)}"{la}><p>{lines}</p></blockquote>
          <figcaption><p class="term-src"><cite><a href="{href}">{esc(x["title"].replace("�", "—"))}</a></cite>{" · " + esc(x["author"]) if x.get("author") else ""}{tr}</p>{why}</figcaption>
        </figure>""")
        also = ('<p class="term-also">Also called ' + ", ".join(f"<i>{esc(a)}</i>" for a in t["also"]) + "</p>") if t.get("also") else ""
        see = "".join(f'<li><a href="/glossary/{s}/">{esc(by_slug[s]["term"])}</a></li>' for s in t.get("see_also") or [] if s in by_slug)
        src = "".join(f'<li><a href="{esc(u)}" rel="noopener">{esc(source_name(u))}</a></li>' for u in t.get("sources") or [])
        long = "".join(f"<p>{esc(p)}</p>" for p in re.split(r"\n\s*\n", t.get("long") or "") if p.strip())
        body = f"""    <article class="detail term-page">
      {bp.crumbs(*trail)}
      <p class="detail-subject">{esc(KIND_LABEL.get(t.get("kind"), "Term"))}</p>
      <h1 class="detail-title">{esc(t["term"])}</h1>
      <div class="term-def">{also}<p class="term-short-def">{esc(t["short"])}</p><div class="term-long">{long}</div></div>
      {'<section class="term-exs"><h2 class="section-label">Examples from the archive</h2>' + "".join(exs) + "</section>" if exs else ""}
      {'<section class="term-see"><h2 class="section-label">See also</h2><ul class="term-see-list">' + see + "</ul></section>" if see else ""}
      {'<section class="term-sources"><h2 class="section-label">Further reading</h2><ul>' + src + "</ul></section>" if src else ""}
      <p class="read-in-archive"><a href="/glossary/">All terms, A–Z →</a></p>
    </article>"""
        path = f"/glossary/{t['slug']}/"
        ld = bp.ld_json({"@type": "DefinedTerm", "name": t["term"], "description": t["short"], "url": bp.SITE + path, "inLanguage": "en",
                         **({"alternateName": t["also"]} if t.get("also") else {}),
                         "inDefinedTermSet": {"@type": "DefinedTermSet", "name": "Glossary of poetic terms", "url": bp.SITE + "/glossary/"}},
                        bp.breadcrumbs(*bp.absolute(trail), (t["term"], None)))
        page(path, t["term"], bp.cut(f"{t['term']}: {t['short']} {t.get('long') or ''}"), body, trail, ld=ld,
             page_title=f"{t['term']}: Definition{' and Examples' if exs else ''}")
        maps.add("core", path, t)
    letters = {}
    for t in terms:
        letters.setdefault(fold(t["term"])[:1].upper(), []).append(t)
    blocks = "\n".join(
        f'<section class="term-letter"><h2 class="section-label era-az" id="letter-{l.lower()}">{l}</h2><ul class="term-list">' + "".join(
            f'<li><a href="/glossary/{t["slug"]}/"><span class="term-name">{esc(t["term"])}</span><span class="term-short">{esc(t["short"])}</span></a></li>'
            for t in ts) + "</ul></section>" for l, ts in letters.items())
    title = "Glossary of poetic terms"
    description = (f"{len(terms)} terms for the forms, metres and devices of poetry, from alliteration to villanelle, each defined in plain "
                   "words and shown at work in poems from the archive.")
    body = f"""    <article class="detail glossary-hub">
      {bp.crumbs()}
      <h1 class="detail-title">{title}</h1>
      <p class="page-sub">{esc(description)}</p>
      <p class="page-jump">{" · ".join(f'<a href="#letter-{l.lower()}">{l}</a>' for l in letters)}</p>
      {blocks}
    </article>"""
    ld = bp.ld_json({"@type": "DefinedTermSet", "name": title, "description": description, "url": bp.SITE + "/glossary/", "inLanguage": "en"},
                    bp.breadcrumbs((title, None)))
    page("/glossary/", title, description, body, ld=ld)
    maps.add("core", "/glossary/", [t["slug"] for t in terms])


# ---------- the home page's links ----------
def explore_block():
    """The "Explore" section of index.html: plain links to real pages, for readers without scripts, for
    search engines (every other link of the home page is a hash route) and for anyone who scrolls."""
    esc = bp.esc
    pick = bp.load_json("home-links.json", {})
    titles, works, posts = STATE["titles"], STATE["works"], STATE["posts"]
    guides = {g: d for _, items in STATE["guide_sets"] for g, d in items}
    names = bp.build_suggest.group_names()
    author = {p["id"]: p["author"] for p in STATE["poems"]}
    known = {p["id"]: p["as"] for g in STATE["famous"] for p in g["poems"] if p.get("as")}

    def row(title, href, links):
        return (f'    <section>\n      <h3><a href="{href}">{title}</a></h3>\n      <p>' + " · ".join(
            f'<a href="{h}">{esc(t)}</a>' + (f" <span>{esc(by)}</span>" if by else "") for h, t, by in links) + "</p>\n    </section>")

    def group_name(w):
        ws = [x for x in works.values() if x.get("workGroup") and x.get("workGroup") == w.get("workGroup")] or [w]
        return bp.build_suggest.group_title(ws, names) if len(ws) > 1 else w["title"]

    def surname(pid):
        kind = re.match(r"Anonymous \((.+)\)", author[pid])
        return kind.group(1) if kind else bp.cite_name(author[pid]).split(",")[0]

    out = ['  <section class="explore" aria-labelledby="explore-h">', '    <h2 id="explore-h">Explore</h2>',
           row("Famous poems", "/poem/", [(f"/poem/{p}/", known.get(p) or titles[p], surname(p)) for p in pick.get("poems", []) if p in titles]),
           row("Study guides", "/guide/", [(f"/guide/{g}/", bp.guide_short(guides[g]), "") for g in pick.get("guides", []) if g in guides]),
           row("Epics and long works", "/work/", [(f"/work/{w}/", group_name(works[w]), "") for w in pick.get("works", []) if w in works]),
           row("Articles", "/blog/", [(f"/blog/{p['slug']}/", p.get("title", ""), "") for p in posts[:8]]),
           row("Traditions", "/eras/", [(path, cat, "") for cat, path in STATE["eras"]]),
           '    <p class="explore-more"><a href="/poet/">All poets, earliest first</a> · <a href="/glossary/">Glossary of poetic terms</a>'
           ' · <a href="/about/">About Poetry Codex</a></p>',
           "  </section>"]
    return "\n".join(out)


def build(module, idx, famous, guide_sets, titles, posts, maps):
    global bp
    bp = module
    order = bp.category_order()
    poems = {p["id"]: p for p in idx["poems"]}
    author = {p["slug"]: p["name"] for p in idx["poets"]}
    for pid, p in poems.items():
        p.setdefault("author", author.get(pid.rsplit("/", 1)[0], ""))
    eras = era_pages(idx, order, famous, guide_sets, titles, poems, maps)
    work_hub(idx, maps)
    poem_hub(idx, order, famous, titles, poems, maps)
    about_page(idx, eras, maps)
    glossary_pages(titles, maps)
    STATE.update(titles=titles, works={w["slug"]: w for w in idx.get("works") or []}, posts=posts, guide_sets=guide_sets,
                 eras=eras, famous=famous, poems=idx["poems"])
    print(f"hubs: /poem/, /work/, /eras/ and {len(eras)} traditions, /about/, /glossary/")
