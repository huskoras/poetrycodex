# Poetry Codex — Agent Briefing

This file is the onboarding document for any AI coding agent working on this repo
(OpenAI Codex reads `AGENTS.md` automatically; Claude Code reads `CLAUDE.md`, which
points here). Read it fully before making changes.

**Live site:** https://poetrycodex.com (GitHub Pages origin behind Cloudflare; the old
address https://huskoras.github.io/poetrycodex/ redirects there)
**Repo:** https://github.com/huskoras/poetrycodex
**AI engine:** RETIRED 18 Nov 2026 (owner: no AI spending). The site makes no AI calls; see §4b.
**Contact:** admin@poetrycodex.com
**Owner:** a non-technical user. Explain things in plain language, avoid jargon, and
do the technical work yourself rather than handing them instructions to run. He enters
API keys, secrets, payments and dashboard settings himself — never ask him to paste a key.

---

## 1. What this project is

A curated archive of **public-domain poetry** — currently **58,207 poems, 1,669 poets,
133 multi-section works** (as of 13 Oct 2026; `data/index.json` is the live count), spanning Cædmon (~7th c.) and Homer
(~8th c. BC) through early-20th-century British, American and Turkish poets — plus an
(no AI features: the reading engine and the Oracle were removed on 18 Nov 2026, see §4b).

Each poem page shows the full text; each poet has a page with portrait, dates, bio and
their poem/work list. Long texts (epics, poem cycles) are "works" split into readable
sections (cantos/books/fitts).

---

## 2. Tech stack — deliberately simple

- **Plain static site.** No framework, no build step, no bundler, no package.json, no CI.
- `index.html` — page shell (sticky top bar, hero, footer)
- `styles.css` — all styling (design tokens in `:root`)
- `app.js` — the whole app: hash routing + all render functions + on-demand data fetching
- `data/index.json` — **startup index**, fetched once on page load (~3.7 MB, ~1 MB
  gzipped): poet metadata + counts, slim poem *index entries* (title/subject/3-line
  excerpt, no full text; see §3), work metadata + section titles (no section text) and
  subject tallies. This is a generated build artifact — never hand-edit it.
- `data/index-core.json` — **core index** (since 21 Oct 2026, speed batch 2; ~1.9 MB, ~370 KB
  gzipped), written by `build_index.py` beside `data/index.json`: counts, subjects, every poet
  without bio/credit, every work without its note, no poems. Poets, Eras, About and a poet
  page's header load only this; everything else (and the Oracle) still loads `data/index.json`,
  which is no longer fetched on the home page (it loads on the first hover/tap of a list link
  or the search box). Generated: never hand-edit; commit it with `data/index.json`.
- **Scale phase 1 (22 Oct 2026, `work/scale/design.md`): the app never fetches `data/index.json`.**
  Its "index" (`DATA`) is now `index-core.json`. Lists, search, a poet's poems, Surprise me and
  "Read next" read small derived files written by `tools/build_lists.py` (after build_index):
  `data/l/<list>/_.json` + content-named pages (`all`, `s-<subject>`, `f-<form>`,
  `sf-<subject>-<form>`, `c-<category>`), `data/l/p/<poet>.json` (bio, credit, titles),
  `data/l/t/<translator>.json`, `data/l/counts.json`, and the search index `data/s/`
  (manifest, word files `t/k<key>.json`, doc blocks `d/<k>.json`). Like the shards they are NOT
  in git (`.gitignore`): `sync_r2.py` builds them on the copy it uploads; run
  `python tools/build_lists.py` yourself to test locally (`--check-js` checks app.js splits
  words exactly as `tools/textlang.py` does: keep the two tokenisers in step). The poem of the day
  comes only from `home.json` (30 days back, 400 ahead). `index.json` and `search.json` are still
  built and published for the Oracle Worker. A poem or poet may carry `"language"` (rule 3d);
  it becomes `lang="…"` (and `dir="auto"` for right-to-left scripts) via `LANG_CODES` in app.js
  and tools/textlang.py; static pages get it only for poems with that field.
- `fonts/` — the site's own typefaces (since 21 Oct 2026, speed batch 3; woff2 + OFL licences; no
  Google Fonts request anywhere). `poets/<slug>-320.webp` / `-640.webp` beside each portrait JPEG:
  after adding or shrinking portraits run `python tools/make_webp.py` (until then the JPEG is used).
- `data/poets/<slug>.json` — **source of truth** for one poet: identity fields +
  every one of that poet's poems, **full text included**. Fetched lazily the first
  time a poem by that poet is opened, then cached in memory for the session.
- `data/works/<slug>.json` — **source of truth** for one long work: full metadata +
  `sections[]` with **full section text**. Fetched lazily the first time a section of
  that work is opened, then cached in memory.
- `data/legacy_index.json` — a frozen, one-time array mapping the old pre-split
  `poems.json` array position (`0..11011`) to the new stable poem id. Written once by
  `tools/split_data.py`; carried through unmodified by every `build_index.py` rebuild.
  New poems never get a legacy number — only ids that existed before the 2026 split do.
- `tools/split_data.py` — one-off migration script that produced the files above from
  the old monolithic `poems.json` (kept for reference; do not re-run — `poems.json` no
  longer exists in the working tree, only in git history at or before commit `b38eab4`).
- `tools/build_search_index.py` — regenerates `data/search.json` (the Oracle's
  lookup table) from `data/index.json`. Run it after `build_index.py` on every
  content change, or the Oracle will recommend poems that have moved.
- `tools/build_index.py` — regenerates `data/index.json` from `data/poets/*.json` +
  `data/works/*.json`. Run this after any content edit.
- `tools/verify_split.py` — integrity check. Self-contained (does **not** need the old
  `poems.json`): it verifies the poet/work files and `data/index.json` agree with each
  other — poem counts, sequential unique ids, index stubs matching their source poems,
  `subjects[]` tallies, per-poet `poemCount`/`workCount`, work section titles, that every
  `legacy_index` entry still resolves, that no poem/section text is empty, that every
  non-null `portrait` file exists, and that every poet's `category` is one that actually
  appears in `CATEGORY_ORDER` in `app.js` (so a poet can't silently vanish from the home
  page). Run it after `build_index.py` on every content change; it exits non-zero on error.
- `tools/build_pages.py` — generates the **static HTML pages search engines index**:
  `poem/<slug>/<n>/index.html` (full text + canonical URL), `poet/<slug>/index.html`
  (every poet, including works-only poets, with their Major Works), `work/<slug>/index.html`
  (a long work's contents; a work of ONE part has its full text there, and `/work/<slug>/0/` is
  a redirect page to it) and `work/<slug>/<i>/index.html` (one book/canto/part in full, with the
  editors' line notes of `data/glosses/<work>/<i>.json` under the text), the hubs (below), the
  sitemaps, and `404.html`. Every page carries schema.org JSON-LD (CreativeWork for poems, Book /
  Play / Chapter for works, WebPage about a Person for poets — not ProfilePage, which Google keeps
  for a site's own people —, BlogPosting, LearningResource, + BreadcrumbList with the tradition)
  and an `og:image` (the poet's portrait, else the tradition's wide image in `og/`).
  Do NOT add: FAQ/QAPage/Review markup, automatic theme pages, noindex on short poems, a count of
  poets, or the source-book lines (hidden on the owner's order).
  Turkish & Ottoman poems with no translator get `lang="tr"` on the title and text (the app
  does the same, `langAttr` in `app.js`). Poem text is one `<span class="ln">` per line inside
  `<p class="stanza">` (hanging indent for wrapped lines, leading spaces kept); prose
  translations (`is_prose` / `isProse`: lines over 200 characters, or hard-wrapped lines that
  mostly start in lower case — Butler's Homer, Riley's Ovid, Gordon, Kennedy, Chodzko…) are
  set as paragraphs with a "printed as prose" note. `app.js` and `build_pages.py` must keep
  the same rules. The app also offers a "Line numbers" switch on poems over 40 lines and on
  verse work sections (headings and Arguments are not counted).
  `poem/`, `poet/`, `work/` and `404.html` are generated — never edit them by hand. Run it
  after `build_index.py` on every content change.
  It also generates `guide/` (each guide, plus the `/guide/` hub of every guide by tradition,
  linked from every static page's footer) and `llms.txt` (from the guides, blog and works) —
  never edit `llms.txt` by hand; change `llms_txt()` in `build_pages.py`.
- Modules and data of the static pages (22 Dec 2026):
  - `tools/page_names.py` — what a page calls a poem. A title that names nothing ("(untitled)",
    "XLIII", "Sonnet 18", "Song.") or that the poet uses twice gets the first line added in
    `<title>`, lists and Previous/Next; the h1 keeps the printed title with the first line under it.
    `data/page-titles.json` ({id: name}) overrules it. The titles in `data/poets/` are never changed.
  - Originals and translations link to each other near the title: `data/pairs-verified.json`
    (checked in Dec 2026; `parallel-world.json` is its unchecked source and is not used),
    `data/pairs-extra.json` (hand-matched; add new pairs here as `["original id", "translation id"]`)
    and the Old English pairs of `data/parallel.json`.
  - `tools/hub_pages.py` — `/eras/` + `/eras/<slug>/` (introductions in `data/eras.json`, art in
    `data/era-art.json`; the pages sit in `eras/` beside the images), `/work/`, `/poem/`
    (`data/famous.json`, chosen by hand), `/about/`, `/glossary/` + `/glossary/<term>/`
    (`data/glossary.json`), and the home page's "Explore" links (`data/home-links.json`), written
    into `index.html` between the `explore:start` / `explore:end` comments. A new tradition needs an
    entry in `data/eras.json`; a new work or guide appears by itself.
  - Study guides: titles "… by …: Summary, Characters and Themes"; the opening paragraph is
    `data/guide-summaries.json` (write one for every new guide, from the guide's own facts); the
    guide lists every edition (`workGroup`), and works, their books and the poet's page link to it.
  - `tools/make_share_images.py` — the wide link previews `og/<era>.jpg` and `og/poetry-codex.jpg`
    (needs Pillow; run by hand when an era image or a tradition is added; committed).
  - `tools/sitemap_files.py` — `sitemap.xml` + `sitemap-core/poets/works/sections-N/poems-N.xml`.
    `<lastmod>` is the day a page's CONTENT changed, from a ledger of content hashes outside the
    repo (`C:/PoetryCodex/work/lastmod-ledger.json`); no date until a change is really seen. A trial
    build must not touch it: set `LASTMOD_LEDGER=none` (or another file).
  - A new top-level folder of pages must be added in `DIRS` of `sync_r2.py`, `PAGE_DIRS` of
    `indexnow.py` and of the Worker, and the `git add` list of `scripts/publish.sh`.
- `tools/build_parallel.py` — regenerates `data/parallel.json` (which original faces which
  translation, line by line, for the facing-page view; §4) from `data/parallel-oe.json`.
- `robots.txt` — allows search engines AND AI assistants' crawlers (owner, 16 Dec 2026: "make the site appear in AIs"; GPTBot, ClaudeBot, Google-Extended etc. were blocked before) and blocks only SEO-tool and bulk scrapers; points to the sitemap. `CNAME` — `poetrycodex.com`.
- IndexNow (Bing, which also feeds ChatGPT search, Copilot and DuckDuckGo; Yandex): key file `1dbcd8556ca3a8a6560514858a13f04c.txt` at the root (uploaded by sync_r2.py), `tools/indexnow.py`; publish.sh submits every page that changed since the last push. `--all` submits the whole sitemap once.
- Structured data: `index.html` has WebSite + Organization JSON-LD; work pages give the original's language for untranslated works (`work_lang` in build_pages.py); poet pages carry a description, and `sameAs` when `data/wikidata.json` ({slug: {"wikidata": "Q…", "wikipedia": "url"}}) names the poet.
- `poets/*.jpg` — portrait/illustration images (unrelated to `data/poets/`; note the
  singular/plural difference — this is the images folder, `data/poets/` is poem data).
  New portraits are shrunk with `python tools/shrink_portraits.py` (640 px wide, JPEG
  quality 80; safe to rerun, it skips files already done). Originals of the October 2026
  set are kept outside the repo in `../poetrycodex-notlar/gorsel-asillari-2026-10-10/`.
- Site images: the pages use `coin-68.webp` (top bar), `coin-300.webp` (hero, About),
  `archive-248.webp` and `oracle-248.webp`. The large `coin.png`/`archive.png`/`oracle.png`
  are the sources; they stay in the repo but no page loads them.
- `worker/` — the Cloudflare Worker that holds the API key and talks to Claude (§4b).
- `dev_server.py` — local no-cache dev server (`python dev_server.py` → http://localhost:8777)
- `BAŞLAT.bat` — double-click launcher for the owner (starts server + opens browser)

**Why split:** the original `poems.json` held all ~30 MB of content in one file the
browser had to fetch in full before showing anything, and GitHub warns above 50 MB /
hard-rejects above 100 MB. As of September 2026 content is split as above: the browser
fetches only the ~4.5 MB index up front, then fetches one poet or work file (usually a
few dozen KB to a few hundred KB) only when that specific poem or work section is opened.

**Deploy (since 15 Oct 2026): Cloudflare R2 + the `poetrycodex-site` Worker.** The site
outgrew GitHub Pages (1.5 GB, 112,000 files; Pages publishes at most 1 GB) and Cloudflare
Pages (100,000 files, 25 MiB a file). The published files now live in the R2 bucket
`poetrycodex-site`, and `site-worker/` (routes `poetrycodex.com/*`, `www.poetrycodex.com/*`)
serves them exactly as GitHub Pages did (folder → index.html, 301 to the slashed address,
404.html, www → apex, 5-minute edge cache). **A publish is now: commit, `git push`, then
`python tools/sync_r2.py`**, which uploads the committed (HEAD) copy of every published
file that changed and deletes what was removed. It needs rclone (installed with winget) and
the owner's R2 key in his user environment (`R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, saved
by him with `tools/save_r2_keys.ps1`; never put a key in the repo or in chat). GitHub stays the
master copy, and the way back: comment out the routes in `site-worker/wrangler.toml` and
`wrangler deploy` (the DNS records still point at GitHub Pages).

The edge keeps poem, poet, work and hub pages for a day. After a publish that rewrites the
pages (a change to the templates), raise `EDGE_EPOCH` in `site-worker/src/index.js` and run
`wrangler deploy` in `site-worker/`, or readers and crawlers get the old pages until tomorrow.
The same Worker sends plain http and www to `https://poetrycodex.com` (301).

Upload cost: a template change in `build_pages.py`, even one blank line (an empty slot such as
`{mention_block(...)}` still leaves one), rewrites every page of that type (about 220,000 for poems).
Leave that blank line alone, and before publishing a template change check how many files the build
changes. R2 allows 1,000,000 writes a month free.

**Shards (fast poem pages, 15 Oct 2026):** `tools/build_shards.py` cuts every poet into
files of 50 poems (`data/c/<poet>/<k>.json`) and every work into one file per section
(`data/ws/<work>/<i>.json`). `app.js` draws a poem page or a work-section page from its shard
at once, before `data/index.json` (32 MB) arrives, and draws it again in place (same scroll)
when the index is in. The shards are derived and NOT in git (`.gitignore`): `sync_r2.py`
builds them from the committed copy it uploads. Where they are missing (a local copy, GitHub
Pages) the app falls back to the whole poet or work file. Run `python tools/build_shards.py`
yourself only to test locally. `POEM_SHARD` in app.js must equal `SHARD` in the script.
A work opened from its shard has only that section (plus its neighbours' titles); the other
places in `sections` are holes, so code that walks a work's sections on a section page must
skip missing ones (`find`/`findIndex` visit holes; `forEach`/`filter`/`some` do not). On a
home page or a poem/section link the index is fetched 2.5 s after the first paint.

**Service worker (`sw.js`, 15 Oct 2026):** a returning reader's browser keeps the site:
pages network-first (the kept copy after 3 s or offline), `app.js?v=N`/`styles.css?v=N` kept
until the number changes, `data/` and images shown from the kept copy and refreshed in the
background. So bump `?v=N` on every app.js/styles.css change (as before); raise `VERSION` in
`sw.js` only to throw away everything kept (a broken file cached by mistake).

**Cache-busting:** `index.html` loads `styles.css?v=N` and `app.js?v=N`. If you change
either file, bump `N` in `index.html` or returning visitors get a stale cached copy.

**Domain, DNS, email (set up 8–9 Oct 2026):** `poetrycodex.com` is registered at Namecheap
(renews 10 Sep 2027). DNS is on **Cloudflare** (Free plan; nameservers leo/meiling), SSL
mode **Full**, Always-HTTPS on, HSTS 6 months (no subdomains, no preload), DNSSEC off. The
site's A/www records are proxied (orange); the mail records are DNS-only (grey) — making
them orange breaks mail. Mail is Namecheap Private Email (`admin@poetrycodex.com`). A full
record list is kept outside the repo in `../poetrycodex-notlar/poetrycodex-dns-yedek.txt`.

**Search engines:** Google Search Console is verified for the domain; the home page is
indexed. The sitemap kept showing "Couldn't fetch" in Search Console (Oct 2026) even though
every sitemap file returns 200 to Googlebot — hence the footer poet links as a second
crawl path. If this recurs, check Cloudflare → Security → Events for blocked Googlebot.

---

## 3. Data schema (`data/poets/<slug>.json`, `data/works/<slug>.json`, `data/index.json`)

**`data/poets/<slug>.json`** (source of truth for a poet + all their short/medium poems):
```json
{ "slug": "keats", "name": "John Keats", "dates": "1795–1821",
  "era": "Romantic", "category": "Romantic",
  "portrait": "poets/keats.jpg",   // or null
  "credit": "Portrait of John Keats by William Hilton (c. 1822) · Public domain (Wikimedia Commons)",
  "bio": ["paragraph 1", "paragraph 2"],
  "order": 730,                   // chronological sort key, spaced by 10 — see below
  "poems": [
    { "id": "keats/0", "title": "Ode on a Grecian Urn", "authorSlug": "keats", "author": "John Keats",
      "primarySubject": "Arts & Sciences", "subjects": ["Arts & Sciences"],
      "collection": null,          // or e.g. "Hesperides (1648)"
      "note": "",                  // optional short critical "Codex Note"; "" hides the section
      "translator": "trans. ...",  // ONLY for translated works; omit for English originals
      "text": "line\nline\n\nnext stanza" }
  ] }
```

**Stable poem ids:** each poem's `id` is `"<authorSlug>/<n>"`, where `n` is that poem's
plain index within its own poet's `poems[]` array (0, 1, 2, …). It is stable across edits
to *other* poets — appending a poem to a different poet's file never changes anyone
else's id. Appending a poem to the *same* poet's file is safe (new poem gets the next
`n`); inserting one in the middle of an existing poet's array would shift later ids, so
prefer appending. `#/poem/<authorSlug>/<n>` is the URL.

**Retired records: `dupOf` and `mergedInto` (21 Oct 2026, Hazlitt's duplicate rulings).** A
record that is only a second copy of a text held elsewhere is never deleted or popped off the
end (that would move ids, or let the next append give an old link a different poem). It is
*retired* instead, with one optional field:
- Poem field `"dupOf"`: `"<poetSlug>/<n>"` (the poem that stays) or `"work:<workSlug>#<i>"`
  (section `i` of a long work, 0-based). The poem stays in its file at its place, so its id
  still equals its position, and its text is kept (a ruling can be undone). But it is left out
  of everything that lists poems: `build_index.py` leaves it out of `poems[]`, `count`, the
  subject tallies and `poemCount` in `data/index.json` and `index-core.json`, so it is also
  absent from `search.json`, the suggest files and `home.json` (poem of the day, random pool),
  which are built from the index; `build_parallel.py` skips a facing-page pair that names it.
  `build_pages.py` writes no page for it: `/poem/<slug>/<n>/` becomes a small redirect page
  (meta refresh, `rel=canonical` to the target, a plain link) and is left out of the sitemap,
  the poet's list, Previous / Next and "More by". In the app `#/poem/<slug>/<n>` goes on to the
  target with `location.replace`, and so does an old `#/poem/<legacyNumber>` whose poem is
  retired. `verify_split.py` checks that the target exists and is not itself retired.
- Poet-file top-level `"mergedInto": "<poetSlug>"`: the whole poet is retired into another
  (same poet, two files). The poet is left out of the indexes, Poets and Eras, the sitemap and
  the `/poet/` list; `/poet/<slug>/` and `#/poet/<slug>` redirect to the target poet. Every poem
  in the file must carry its own `dupOf` (verify_split fails otherwise), and the poet must have
  no works left (move them first).
- The index and the core index carry the redirect maps `"retired": {poem id: dupOf}` and
  `"merged": {slug: slug}`; the shards (`data/c/`) carry `dupOf` on the poem itself.
- **Set these only with `python tools/retire.py rulings.json`** (`--dry-run` to check first).
  `rulings.json` is a list of `{"from": "lazarus/103", "to": "ibn-gabirol/0"}`,
  `{"from": "pope/54", "to": "work:essay-on-man#0"}`, `{"poet": "macdonagh", "mergedInto":
  "macdonagh_t"}`; `"to": null` / `"mergedInto": null` undoes one. It checks every rule before
  writing anything, edits only that one line of each file (indent, line endings and every
  other byte kept), and re-reads each file just before writing it. Then rebuild as after any
  content change (`build_index.py`, `verify_split.py`, `build_pages.py`, …).

**`data/works/<slug>.json`** (source of truth for one long work, full text):
```json
{ "slug": "iliad-butler", "title": "The Iliad", "subtitle": "...",
  "authorSlug": "homer", "author": "Homer", "year": "1898",
  "type": "Epic poem",                       // see "Epics" below
  "translator": "trans. Samuel Butler (1898)",
  "workGroup": "iliad",                      // shared by all translations of one original
  "note": "", "blurb": "one-sentence description",
  "sections": [ { "title": "Book I", "text": "..." } ] }
```

**`data/index.json`** (generated by `tools/build_index.py` — never hand-edit):
`{ count, workCount, poets[] (metadata+counts only), subjects[], works[] (metadata + per
section: title, stanzas, `lines` = verse lines counted as the "Line numbers" switch counts them,
and `prose`/`paras` for a prose translation — no section text), poems[] }`. Each poem entry is
slim (since 11 Oct 2026, C2): `id, title, primarySubject, excerpt`, plus `subjects` only when
there is more than the primary one, `collection` / `translator` only when set, `hasNote` when
the poem has a Codex Note, and `form` ("Sonnet", "Ode", "Ballad", "Elegy", "Hymn", "Song",
"Riddle", "Epigram", "Epitaph", "Ghazal"; `poem_form` in `build_index.py`, from the title, a
"Sonnets…" collection or the sonnet's 8+6 / 4+4+3+3 shape). `author`/`authorSlug` are not
written: the slug is the first half of the id and the author is the poet's name (verify_split
checks this); `app.js` and `build_search_index.py` fill them back in. The file is compact JSON,
one record per line. The legacy map is no longer inside it: `app.js` fetches
`data/legacy_index.json` only when an old `#/poem/<n>` link is opened.
Contents lists say "about 540 lines" or "38 paragraphs" from these (`partSize` in `app.js`,
`part_size` in `build_pages.py`, which shares `is_prose`/`prose_paras`/`verse_lines` with
`build_index.py`).

### Rules when you change data
- **Workflow:** write or extend `data/poets/<slug>.json` (existing poet: append to its
  `poems[]`, each with the next sequential `id`; new poet: include all fields above plus
  an `order` value in the right chronological gap) or `data/works/<slug>.json` (a full
  work with `sections[].text`). Then run `python tools/build_index.py` to regenerate
  `data/index.json`. Then `python tools/verify_split.py` to confirm nothing broke.
  Then preview locally, commit, push.
- `count`, the `subjects[]` tallies, and each poet's `poemCount`/`workCount` in
  `data/index.json` are all derived by `build_index.py` — never hand-compute or hand-edit
  them, just re-run the script.
- Poets are ordered by their `order` field (chronological by birth), spaced by 10 so a
  new poet can be inserted between two existing ones (e.g. `order: 15` between `10` and
  `20`) without renumbering anyone else.
- Keep each poet/work file's `indent=1` pretty-printing (`json.dump(..., ensure_ascii=False,
  indent=1)`) so diffs stay readable. Do not collapse it to one line.
- `primarySubject` must be one of: Living, Love, Nature, Religion, Death & Dying,
  History & Politics, The Mind, Time & Brevity, Arts & Sciences, Social Commentaries,
  Relationships, Mythology & Folklore.

### Multiple translations of one original
The site supports several translations of the same text. Each is its **own work entry**
with a unique `slug` (`iliad-butler`, `iliad-pope`) but a **shared `workGroup`**
(`"iliad"`), plus a `translator` string. The owner intends to add more Homer
translations over time — preserve this pattern. The app treats works as translations of
one another only when they share a `workGroup` **and** have different translators (the
Junius poems and the three parts of *Christ* share a group and one translator, so they
are not): each part page then links the same book in the other translation and offers
"Compare side by side". Books are paired by section title ("Book VI"), else by position
when both have as many sections — give a new translation the same section titles.

### Categories (home page "Browse by Era")
Every poet has a `category`, one of the fifteen in `CATEGORY_ORDER` in `app.js`:
Ancient Greek & Roman · Anglo-Saxon · Medieval · Tudor & Elizabethan ·
Metaphysical & Cavalier · Restoration & Augustan · Romantic · Victorian · American ·
Modern · Turkish & Ottoman · Arabic & Persian · Italian · French · Nordic
(the last four were created by the editor on 10 Oct 2026 for translated world poetry)

**If you introduce a new category you MUST also add it to `CATEGORY_ORDER` and
`CATEGORY_SLUGS` in `app.js`**, or poets in it become invisible on the home page.

"**Epics**" is a cross-cutting home tile (after the era tiles). It is *derived*, not stored:
`isEpicWork(w) = /\b(epic|heroic (?:poems?|lays?))\b/i.test(w.type)` (the same regex is
`EPIC` in `tools/build_home.py`: change both together). Set a work's `type` to
"Epic poem" / "Heroic poem" / "Historical epic" to include it; a didactic poem
(Works and Days, the Georgics) is "Didactic poem", not an epic. The Epics page
(`#/category/epics`, `renderEpics()`) groups the epics by the poet's category, in
`CATEGORY_ORDER`, and gives each workGroup one card that links to every version (the
original text first, then translations by year); the tile's number counts each workGroup once.

---

## 4. Routes (all hash-based, in `app.js`)

`#/` home (two "doors": The Archive → `#/eras`, The Poets → `#/poets` (lyre-248.webp: a Chalcidian League silver tetradrachm with a kithara, BnF, public domain),
then the poem of the day card, drawn from the `hasNote` poems by UTC date, `poemOfTheDay` in
`app.js`, plus era tiles) ·
`#/eras` · `#/poems` full archive (topic filters live here) · `#/poets` · `#/poet/<slug>` ·
`#/poem/<authorSlug>/<n>` · `#/poem/<oldNumericIndex>` (legacy, see below) ·
`#/work/<slug>` (contents) · `#/work/<slug>/<i>` (one section) ·
`#/work/<slug>/<i>/with/<otherSlug>` (the same book in two translations, side by side) ·
`#/category/<slug>` · `#/about` (the old `#/oracle` goes home) · `#/shelf` (the reader's saved texts)

`#/poems` has two chip rows: subjects, and forms (from each entry's `form`; the row is absent
with an index that has none); both combine ("Sonnets on Love"). Under every poem, "Read next"
shows three poems on the same subject from the same category, from other poets where there
are enough (else the subject alone), picked from the poem's id so they never change
(`relatedPoems`). Poems and work sections have an "Aa" switch: three text sizes and Auto /
Light / Dark (`pc-text`, `pc-theme` in `localStorage`, put on `<html>` as `data-text` /
`data-theme` by a one-line script in the `<head>` of `index.html` and of every static page,
`VIEW_PREFS` in `build_pages.py`). The dark palette is a second set of the `:root` tokens in
`styles.css`; never hard-code a colour, use the tokens (`--surface`, `--on-accent`, `--error`).

**Facing pages (Loeb style, Oct 2026):** a poem or work section listed in `data/parallel.json`
gets "Read with the translation" (on an Old English original) or "Read with the original" (on
a translation) beside its label, with a small choice when there are several (Cædmon's Hymn,
Bede's Death Song, Soul and Body). The text becomes two columns at 900px and over, the original
always on the left (`lang="ang"`) with its line numbers every fifth line; below 900px a switch
shows Old English · Translation · Both (interlinear). Facing pages are ON by default (the
owner's wish, 15 Oct 2026): every paired text opens beside its partner unless the reader has
pressed the button to turn them off. The choice is kept in `pc-parallel` (`localStorage`;
`on: false` means off, anything else on). `data/parallel.json` is generated by `python tools/build_parallel.py` from the
Old English specialist's line maps in `data/parallel-oe.json` (its docstring gives the format);
rerun it whenever that file changes, and if a poem's or a work section's text is re-ingested,
its maps in `parallel-oe.json` must be checked again (they count non-empty lines). The view is
app-only; the static pages do not show it. `facingHTML`, `alignRows` and `workFacing` in
`app.js` do the work.

Nav: Poems · Poets · Eras · About. The pre-redesign layout is tagged
`design-before-v2` in git if a rollback is ever wanted.

**Legacy links:** before the September 2026 data-layer split, poem links were a bare
array index into a single `poems[]` array (`#/poem/137`). Those numbers are now frozen
forever in `data/legacy_index.json`, mapping each old index to its new stable id. `app.js`
detects the old numeric route (`#/poem/(\d+)$`), fetches that file (only then; an index
built before 11 Oct 2026 still carried it as `legacyIndex`), and `location.replace()`s to the new
`#/poem/<authorSlug>/<n>` URL — so any old bookmark or external link someone saved still
works. Never reuse or repurpose these numbers; new poems only ever get new stable ids.

**Search limitation:** because `data/index.json` holds only a 3-line excerpt of each poem
(not the full text — that's the whole point of the split), the `#/poems` search box
matches title + author + translator + excerpt + subjects only. It will not find a poem by a
word that appears only later in its body. This is a known, accepted trade-off for load time.
Search folds case, accents, apostrophes and Turkish i/ı/İ and spells out æ/þ/ð/œ (`fold` in
`app.js`: "hasim" finds Haşim, "caedmon" Cædmon), and a query is its words in any order.

**Lists and history:** `#/poems` and `#/category/...` draw 60 cards at a time ("Show 60
more"). Each history entry keeps its scroll position (and, on lists, the number of cards
shown, the search and the subject filter) in `history.state`, so Back returns to the same
card; a fresh visit starts at the top. Cards are `<a href="#/...">` links. Every route sets
`document.title` in the static pages' form ("Title — Author · Poetry Codex"). Poems and
work sections carry "Cite this poem" (MLA + Chicago) and "Copy link", both on the static
page's permanent address (`/poem/<slug>/<n>/`, `/work/<slug>/<i>/`); surname-first
exceptions live in `CITE_NAMES` in `app.js`. The static pages print the same two entries as
plain text (`cite_block` in `build_pages.py`, with its own copy of `CITE_NAMES`: change both);
a small inline script adds the reader's access date. The top bar sticks on inner pages above
780px (the sticky rule is on `.site-head`); on phones it scrolls away.

**The reader's shelf and notes:** "Save to shelf" (under every poem and work section, and on a
work's contents page) and "Add a note" (a private note under a poem or work section, saved as
it is typed) keep their data in the browser's `localStorage` (`pc-shelf`, `pc-notes`) and
nowhere else — no account, nothing sent to the site. `#/shelf` lists saved texts with their
notes, then notes on unsaved texts, and downloads everything as Markdown or JSON with each
text's permanent address. Where the browser keeps no site data the shelf lasts
for the visit and the page says so. The top bar's "Shelf" link appears once something is
saved; the footer always has "Your shelf". The same goes for the reading position in long works
(`pc-reading`: the last book opened in each work and how far down it the reader got): the work's
contents page and the poet page offer "Continue reading", which reopens the book at that place
(or the next book, once one is finished), and "Forget my place" clears it.

**Reader accounts (15 Oct 2026; the owner's go-ahead):** "Continue with Google" on `#/account`
keeps the shelf, notes, reading places and facing-page settings in the reader's account as well
as in the browser. Server: `site-worker/src/accounts.js` on the site Worker (`/api/config`,
`/api/auth/google`, `/api/me`, `PUT /api/data`, `/api/auth/logout`, `DELETE /api/account`), D1
database `poetrycodex-readers` (`site-worker/schema.sql`; apply with `wrangler d1 execute
poetrycodex-readers --remote --file schema.sql`). Google Identity Services gives the page a
signed ID token; the Worker checks it against Google's keys (no client secret exists), keeps an
opaque session token's SHA-256 (cookie `pc_session`, HttpOnly, Path=/api, 180 days), and refuses
any change not sent from the site's own Origin. Client: the "reader accounts" section of app.js;
the browser copy stays the one pages read, the account copy is pulled after load and on return
to the tab, changes are pushed 1.5 s later (`pc-account`, `pc-sync` in localStorage). The public
client id lives in TWO places that must match: `<meta name="pc-google-client">` in index.html and
`GOOGLE_CLIENT_ID` in `site-worker/wrangler.toml`; empty = no sign-in anywhere. The privacy page
is `privacy/index.html` (published by sync_r2.py with the `privacy/` folder). Local tests:
`site-worker/wrangler.localtest.toml` (gitignored, no routes) with `.dev.vars` holding the TEST
client id `test-client.…` and a throwaway DEV_JWKS key — the Worker accepts that key only for a
client id starting `test-client.`, so it can never sign anyone into the real site.
Synced kinds (`SYNC_KINDS` in app.js = `KEYS` in accounts.js): shelf, notes, reading, parallel,
**marks** (notes on lines: select text in a verse poem → "Note on this line"; anchored to the
lines' `data-i`, poemHTML's running index of every rendered line, so never renumber how
poemHTML emits lines; gold rule + dot in the text; listed on the shelf and `#/account`) and
(the old **readings** kind, the engine's texts, is no longer synced or shown since 18 Nov 2026;
accounts.js still accepts the key, harmlessly). `#/account` signed in = "Your library" (medallion
header, Open your shelf, counts, recent saves, line notes, notes, then sign out/delete). The site never shows the owner's
name or a place; it is "run by an international group of academics" (owner, 16 Oct 2026).
The emblem is the Walters Art Museum's Medallion with Alexander the Great (59.1, CC0), credited
in the footer and on About.

---

## 4b. The critical engine (`worker/`) — RETIRED 18 Nov 2026

**Owner's decision, 18 Nov 2026: no AI on the site and no AI spending.** The per-poem panel
("Read with the Codex": lenses, questions, compare, gloss), the Oracle page, its nav links and
home door, and the account's "Readings with the Codex" were removed from app.js, styles.css,
index.html, build_pages.py, privacy and terms. `worker/wrangler.toml` has a master switch
`AI_ENABLED = "false"`: while it is not "true" every route answers 503 before anything runs.
Do not bring any of it back, or add any other paid AI feature, without the owner's explicit
order. The notes below describe the retired engine, for the record.


Live at `https://poetrycodex-engine.poetrycodex.workers.dev`, wired into
`ENGINE_URL` in `app.js`. A Cloudflare Worker: the static site cannot hold an
API key, so every Claude call goes through it.

- `POST /api/analyze` — a reading of a poem through one of eight critical
  traditions (formalist, historicist, feminist, psychoanalytic, postcolonial,
  ecocritical, marxist, reader-response).
- `POST /api/ask` — an answer to the reader's own question about that poem.
- `POST /api/compare` — a reading of two poems against each other.
- `POST /api/gloss` — Old/Middle English rendered line by line into modern
  English, plus a short note on the hard words. Long texts are cut at a line
  break and only the opening is glossed.
- `POST /api/oracle` — open conversation about the archive (the `#/oracle`
  page). The model cannot see the archive, so its prompt carries a catalogue of
  poets and works built from `index.json`, and it finds individual poems with a
  `search_archive` tool backed by `data/search.json`. **It is forbidden to name
  a poem the tool has not returned** — that rule is what keeps recommendations
  real, so do not loosen it. Carrying all 12,000+ titles in the prompt instead
  would cost about $0.65 per request.
- **The Oracle is currently PAUSED** (owner's decision, 8 Oct 2026, to stop API
  spending). Two switches, both off: `ORACLE_LIVE = false` in `app.js` and
  `ORACLE_ENABLED = "false"` under `[vars]` in `worker/wrangler.toml` (the route then
  answers 503 "The Oracle is resting"). The page, nav link and home door stay up and
  read "Resting". To re-enable: flip both, bump the cache-buster, redeploy the Worker.
  The per-poem panel (analyze/ask/compare/gloss) is **still live** and still spends.
- **Costs, measured 8 Oct 2026 on Opus:** Oracle ≈ $0.066 per question, lens reading
  ≈ $0.038, poem question ≈ $0.022, compare ≈ $0.04, gloss ≈ $0.05. Finished lens
  readings are cached in the KV namespace bound as `READINGS` (key = hash of poem +
  lens), so each is paid for once; free-text questions and truncated outputs are not
  cached. Never pre-generate readings for the whole archive (≈ $3,500) — on demand only.
- All five stream `data: {"t": "..."}` SSE lines, terminated by `[DONE]`;
  `/api/oracle` also sends `{"searching": "..."}` as it looks things up.

The panel renders on poem pages and on work sections (`renderDetailReady` and
`renderWorkSectionReady` in `app.js`). The **Modern English** button appears
only where `looksArchaic()` fires: a vocabulary of words that died out before
the 17th century, at 5+ hits per 1000 words, or a thorn/eth/ash character.
Measured over this archive, Middle English scores 9–59 and early modern verse
0–1.6, so Chaucer and Langland get the button and Shakespeare and Spenser do
not. Re-run `tools/`-style calibration before moving that threshold.

Model `claude-opus-5-5`. Guardrails: origin allowlist, six requests per minute
per IP (`ANALYZE_LIMITER`) plus three per minute for the Oracle (`ORACLE_LIMITER`),
a site-wide daily ceiling of paid model calls (`DAILY_PAID_LIMIT` in `wrangler.toml`,
150 ≈ $6/day; counted in the `READINGS` KV under `paid:<UTC date>`, approximate; stored
readings bypass it and the page labels them "Saved reading"),
24,000-character text cap, output caps of 4,000 tokens (8,000 for gloss, 1,100 for
the Oracle), and a cache breakpoint on the stable half of the system prompt.

**The owner wants to co-write the Oracle's persona and every prompt himself.** The
prompts live in `worker/src/index.js` (`SYSTEM_ORACLE`, `SYSTEM_STABLE`, `SYSTEM_ASK`,
`SYSTEM_COMPARE`, `SYSTEM_GLOSS`, the eight `LENSES`); a readable export is kept in
`../poetrycodex-notlar/poetrycodex-promptlar.md`. Do not rewrite a prompt's voice
without him.

**The honesty rule is load-bearing.** All the system prompts forbid invented
quotations, dates, editions and attributed scholarly views. The engine may name
a critical tradition; it may not put a claim in a named scholar's mouth. Do not
relax this — fabricated citation would discredit the project with the
academic collaborators it is being built with. Real citation waits for the
retrieval layer over public-domain criticism and open-access scholarship.

Deploying: `cd worker && npx wrangler deploy`. The API key is an encrypted
Worker secret, never in this repo. See `worker/README.md`.

## 5. ⚠️ Content rules — the most important part

Everything here is **public domain**, and it must stay that way.

1. **Original texts:** only authors long dead (this archive's newest are early-20th-c.).
   Original-language texts (Middle English, Old English, Elizabethan) are always safe.
2. **Translations are separate copyrighted works.** A 2,800-year-old Greek poem is public
   domain; a 1999 translation of it is not. Only use translations that are **published
   before 1931** (verify from the source's own front matter / Gutenberg metadata). The
   owner moved this cut-off from 1929 to 1931 on 13 Oct 2026: works published in 1929 and
   1930 have been public domain in the US since 1 January 2026 (95-year term), matching
   the 1931 rule for English originals below.
   - ✅ Used here: Butler (1898/1900), Pope (1715–20), Gummere (1910), Evelyn-White (1914),
     Riley (1851), Ridley (1896), Southey (1808), Wharton (1885), Gordon (1926),
     Spaeth (1921), Cook & Tinker (1902), Weston (1898), Jewett (1908),
     E. J. W. Gibb (1882/1900–09, Ottoman verse — OCR, not yet checked against print),
     Chodzko (1842, Köroğlu).
   - ❌ Never use: Heaney, Armitage, Tolkien, Borroff, Fagles, Wilson, Crossley-Holland,
     Alexander, Liuzza, Bradley, or any modern named translator. Also avoid modern
     *critical editions* (e.g. Agnes Latham's 1951 Raleigh) — the editorial layer is
     in copyright even when the poem isn't.
   - **If you cannot verify a translation's date, use the original-language text or skip it.**
3. **Always record the `translator` field** on translated poems/works.
3a. **Twentieth-century English-language poets** are allowed only if the book was
   **published before 1931 AND the poet died before 1956** (safe under both US and
   life+70 rules). Yeats, Lawrence etc.: pre-1929/pre-1923 books only. Excluded by this
   rule: Masefield, Sassoon, Graves, de la Mare, T. S. Eliot, Sitwell and anyone later.
3b. **Turkish & Ottoman ("Option 2", owner's decision 10 Oct 2026, replacing Option 1):**
   Turkish originals are allowed if **the author died before 1956** (more than 70 years
   ago — public domain in Turkey under FSEK art. 27); add a short English note. The
   publication year is no longer a bar: the owner was told that post-1930 publications
   stay technically protected in the US until 95 years after publication, and accepted
   that for Turkish originals. Ottoman classics may come through Gibb's translations.
   Explicitly wanted: the complete poems of Rüştü Onur (d. 1942) and Muzaffer Tayyip
   Uslu (d. 1946). Newly admissible: Orhan Veli (d. 1950), Sabahattin Ali (d. 1948),
   Kemalettin Kamu (d. 1948), Ömer Bedrettin Uşaklı (d. 1946), Neyzen Tevfik (d. 1953).
   **Refused and to stay refused:** Nazım Hikmet (d. 1963 — protected in Turkey until
   2034), Orhan Kemal (d. 1970), Dağlarca, Oktay Rifat, Melih Cevdet, Yahya Kemal (d. 1958),
   Cahit Sıtkı (d. 1956) and anyone who died in or after 1956. Do **not** scrape poetry
   websites; use Wikisource, scanned editions, or Gutenberg/Internet Archive with a
   visible publication date. 47 OCR-garbled candidates were rejected on quality in Oct
   2026 — do not re-add them unverified.
3c. **Other languages (Italian, French, Arabic, Nordic, …):** the original must be public
   domain **and** the English translation published before 1931; the translation is what
   the site shows, with `translator` set. Prefer sources where the original is also
   available in clean text.
3d. **World originals (owner's goal, 21 Oct 2026: "the single greatest poetry database … even a
   million poems"; ruling by Hazlitt under the owner's delegation):** poems may now come in in
   their ORIGINAL LANGUAGE for every tradition, on the Turkish rule: the poet died before 1956
   (anonymous, classical and ancient texts are free), and the text is taken from a clean
   public-domain edition or an openly licensed digitisation of public-domain texts (Wikisource,
   Gutenberg and its national sister projects, archive.org scans under the two-scan rule, the
   open classical corpora such as the chinese-poetry / Quan Tangshi datasets, Ganjoor-type
   transcriptions of classical Persian, Aozora Bunko for Japanese). Never take a modern critical
   edition's apparatus, a modern translation, or a living editor's normalisation that is itself
   copyright. Each poem records `"language"` (ISO name, e.g. "French", "Classical Chinese") and,
   where a pre-1931 English translation exists, it may be linked or added as its own record with
   `translator`. Category = the tradition (French, German, Chinese & Japanese, …). Quality rules
   stand: no OCR-garbled text, no apparatus, no duplicates (grep first lines across all files).
4. **Poems only.** Never ingest as "poems": editors' introductions, footnotes, glossaries,
   textual-variant apparatus, transcriber's notes, publisher pages, tables of contents,
   biographies, letters, prose essays, or stage plays. Several sources bundle plays with
   poems (Shakespeare, Jonson, Marlowe, Greene, Lodge) — take the verse only.
   Exception (owner's ruling, 17 Oct 2026): a verse play or poetic prose work in the poetry tradition (e.g. Shakespeare's history plays, Blake's Marriage of Heaven and Hell) may come in as a WORK when an editor's item explicitly assigns it; never on an ingester's own initiative. Novels, history and ordinary prose stay out. Second exception (owner's ruling, 20 Oct 2026): the ANCIENT SOURCES of Greece and Rome (and the ancient Near East) come in whole, whether verse or prose: drama, history, biography, philosophy, oratory and letters (e.g. Herodotus, Thucydides, Plutarch, Livy, Tacitus, Plato, Aristophanes, Plautus), each as a WORK in a pre-1931 English translation with a named translator, when an editor's item assigns it.
5. **Images:** portraits from Wikipedia/Wikimedia (public domain). For anonymous poets,
   use a *relevant historical artifact* instead of a portrait (Beowulf Poet → Sutton Hoo
   helmet; Gawain Poet → Cotton Nero A.x manuscript; El Cid → the Tizona sword) and say
   so honestly in `credit`. `portrait: null` falls back to a monogram tile — that's fine.

---

## 6. Proven extraction methodology

Sources: **Project Gutenberg** (`https://gutendex.com/books?search=...` to find IDs —
it rate-limits, use 60s timeouts and retry; then
`https://www.gutenberg.org/cache/epub/<id>/pg<id>.txt`) and **EEBO-TCP**
(`https://raw.githubusercontent.com/textcreationpartnership/<TCP-ID>/master/<TCP-ID>.xml`,
catalogue at `textcreationpartnership/Texts/master/TCP.csv`, `Status == "Free"` = public domain).

Hard-won lessons — these bugs all actually happened here:

- Work only between Gutenberg's `*** START OF ...` / `*** END OF ...` markers.
- **Front matter vs. real text:** a book's table of contents lists the same headings that
  later mark the real poems. Find a heading's **second occurrence** to locate where the
  body starts. Verify what follows is verse, not another TOC line.
- **Heading detection:** a title is a short (<70 char) blank-line-bounded line, Title-Case
  or ALL-CAPS, not ending in `,;:`, **containing no internal sentence break** (a line with
  `.`/`!`/`?` followed by a capital is mid-poem text, not a title), not mostly lowercase.
- **Double-spaced sources:** some editions put a blank line between *every* verse line.
  There, 1 blank = line break and 2+ blanks = stanza break. Detect before splitting.
- **Truncation:** some sources print only an epigraph under a title and the body elsewhere
  (this silently broke Wilde's *Ballad of Reading Gaol*, Carroll's *Snark*, and others until
  a QA pass caught it). Sanity-check that famous poems are their expected length.
- **Some sources deliberately abridge** (one Seafarer edition stopped at line 64 of ~124).
- **Duplicates:** overlapping volumes by the same poet produce the same poem twice.
- **Untitled poems** (Dickinson, Rossetti's *Sing-Song*, many riddles): use first-line-as-title.
- **Always spot-check 3–5 extracted poems per source** — does each title actually match the
  text under it? **Publishing garbled data is worse than publishing nothing.** If a source
  resists clean parsing after a couple of honest attempts, skip it and say so.
- **Edit JSON surgically.** Loading a poet file and `json.dump`-ing it back rewrites and
  reflows the whole file, producing an unreadable diff and hiding mistakes. Append or
  patch only the lines you mean to change.
- **Prose that is really verse:** R. K. Gordon's 1926 Exeter riddles are printed as prose
  paragraphs — that is the edition, not truncation. Check the source before "fixing" it.

---

## 7. Workflow

```bash
python dev_server.py                       # local preview at :8777
# ...edit data/poets/<slug>.json or data/works/<slug>.json, verify in the browser...
python tools/build_index.py                # regenerates data/index.json
python tools/build_home.py                 # regenerates data/home.json (instant home page)
python tools/build_sources.py              # regenerates data/sources/<poet>.json from data/bibliography.json (the "Source" line and book-aware citations)
python tools/build_search_index.py         # regenerates data/search.json (Oracle lookup)
python tools/verify_split.py               # must print ALL CHECKS PASSED
python tools/build_pages.py                # regenerates poem/, poet/, work/, guide/, blog/, eras/*/, about/, glossary/, sitemap*.xml, 404.html, llms.txt, index.html's counts and links
python tools/shrink_portraits.py           # only if new poets/*.jpg portraits were added
git add data/poets/<slug>.json data/index.json data/home.json data/search.json data/sources poem poet work guide blog eras about glossary sitemap*.xml 404.html llms.txt index.html
git commit -m "Add X"
git push                                   # GitHub, the master copy
python tools/sync_r2.py                    # this deploys: uploads the committed site to Cloudflare R2
```

Commit and push **incrementally** (after each poet/work), not in one big batch at the end —
long ingestion jobs get interrupted and uncommitted work is lost. Every content commit
should include the regenerated `data/index.json`, `data/search.json` and the static pages
alongside the `data/poets/`/`data/works/` file you changed. Stage the files you changed by
name rather than `git add -A`, so stray scratch files never reach the repo.

Worker changes: `cd worker && npx wrangler deploy` (wrangler is OAuth-logged-in on the
owner's PC; the API key is an encrypted Worker secret, never in this repo).

**Shared-file rule.** Several ingesters may write *different* new poet/work files at the
same time, but only **one** process may ever regenerate `data/index.json` /
`data/search.json` / `poem/` / `poet/` / `sitemap*.xml`, edit `app.js` or `index.html`, or
commit and push — the publisher, and only after every ingester has finished. Never run
two publishers, and never run a publisher while an ingester is still writing.

---

## 7b. The editorial team (`.claude/agents/`)

Since 10 Oct 2026 the archive is grown by a team of Claude Code agents, defined in
`.claude/agents/*.md` (each file is the agent's standing brief; edit the file to change
the agent). The owner has given the editor full authority to publish; he reviews the live
site afterwards and asks for changes.

| Agent | Model | Job |
|---|---|---|
| `william-hazlitt` | Fable 5.1 | Editor-in-chief. Decides what enters, creates categories, writes ingestion instructions, spot-checks every file against its source, passes/fixes/rejects. Writes no data himself. |
| `marlowe` | Fable 5.1 | English-literature scout. Audits the archive against the canon, finds missing poets/works/famous poems, sources clean texts. |
| `scout-turkish` | Haiku | Turkish & Ottoman scout (Option 2 rule above). |
| `scout-italian`, `scout-french`, `scout-arabic`, `scout-nordic`, `scout-german`, `scout-spanish`, `scout-persian`, `scout-classical`, `scout-east-asian`, `scout-celtic-slavic` | Haiku (Fable for a first sweep) | Per-language scouts: public-domain originals with pre-1929 English translations. The last six were added on 11 Oct 2026 when the owner asked for more languages. |
| `poem-ingester` | Sonnet | Turns one approved poet/work into `data/poets/<slug>.json` (+ `data/works/`, portrait). Writes only its own files; never builds, never commits. |
| `publisher` | Sonnet | Runs alone after a batch passes: removes rejected files, registers new categories in `app.js`, runs the build/verify chain, commits one poet per commit, pushes, confirms the live site. |
| `site-improver` | Opus | Studies the site as a product and writes prioritised proposals (in Turkish) for the owner. Read-only. |

A round = scouts (parallel) → Hazlitt decides → ingesters (parallel, own files) → Hazlitt
checks each file, one fix round → publisher. Rounds repeat until the scouts run dry. Reports
and backlogs from each run are kept outside the repo in `../poetrycodex-notlar/`.

---

## 8. Current state & known gaps

**Data layer:** content lives in `data/poets/*.json` (158 files) and `data/works/*.json`
(45 files), full text included, with `data/index.json` (~5 MB) as a lightweight generated
startup index. Eight poets exist only through works and have no flat poems (cynewulf, homer,
ovid, lucan, beowulf-poet, el-cid-poet, langland, gawain-poet), which is why there are 150
static poet pages for 158 poets. This replaced the single ~30 MB `poems.json` (which
was approaching GitHub's 50 MB warning threshold and 100 MB hard limit as the archive
grew) — see section 2 and 3 above for the new layout, and `tools/verify_split.py` for the
integrity check that green-lit the migration. `poems.json` itself was deleted from the
working tree after verifying every poem/work byte-for-byte against it; it is still
recoverable from git history at or before commit `b38eab4` if ever needed.

**Done in October 2026:** custom domain + Cloudflare + HTTPS/HSTS; company email; the
Worker engine and the Oracle (paused); redesigned two-door home page; favicons/manifest/share
tags; static pages + sitemap + robots.txt; 58 Medieval short poems; the remaining Romantics
(Hunt, Hemans, Charlotte Smith, Beddoes); the **Modern** category (Owen, Brooke, Rosenberg,
Edward Thomas, Mew, Gurney, Yeats, Chesterton, Belloc, Lawrence, W. H. Davies, Binyon,
Ledwidge, McCrae); twelve more 18th-century poets; Phillis Wheatley (American); the
**Turkish & Ottoman** category (Yunus Emre, Fuzuli, Nedim, Şeyh Galip via Gibb; Köroğlu via
Chodzko; Ahmet Haşim and Mehmet Emin Yurdakul in Turkish).

Not yet done, in rough priority order:
- Owner decisions pending: whether the per-poem AI panel stays live (and Opus vs Sonnet);
  a monthly spend limit in the Anthropic Console; co-writing the Oracle persona.
- Turkish: ~125 more Köroğlu songs in Chodzko; Tevfik Fikret, Mehmet Akif, Ziya Gökalp
  book by book from pre-1931 editions; Karacaoğlan (3 songs in an 1842 book, attribution
  unverified). Spot-check the Gibb OCR against a printed copy.
- Minor Tudor poets: Henry Lok, Deloney, Howell, Griffin, Barnes, Googe, Turberville, Lyly, Dyer
- 18th c.: James Thomson (no clean source), Lady Mary Wortley Montagu, Mary Leapor (corrupt
  source), Gay's *Beggar's Opera* songs, Smart's *Jubilate Agno*
- ~20 obscure Victorian poets (only OCR sources found so far) and Hopkins (his mature poems
  are embedded in Bridges' 1918 editorial notes — needs per-poem work)
- Chaucer's *Troilus and Criseyde*, *House of Fame*, *Legend of Good Women*
- Gawain Poet's *Patience* and *Cleanness*
- Old English: *Descent into Hell*, *Resignation*, *Solomon and Saturn I/II*, and ~60 more
  Exeter Book riddles (only riddles with unambiguous numbering were added — 34 of ~95)
- William Browne (EEBO parser drops `<l>` lines inside `<sp>` speaker blocks — fix first)
- Oliver Wendell Holmes (prose/verse interleaving defeated parsing)
- Known defects: Arnold lacks "Dover Beach"; a Tennyson poem titled "Miscellaneous" should
  be "Tithonus"; Browning has ~40 bare Roman-numeral titles; Newbolt's 118 rebuilt poems
  deserve a human skim
- Codex Notes exist on 1,220 poems; imported poems stay blank by the owner's choice. A
  Batch-API + human-review pass is planned, not started.
- Poet bios are factual placeholders the owner may want to replace with his own text
- Later, at scale (~30k poems): replace the 5 MB `index.json` with a small cover file plus
  Worker-side listing/search; a citation layer over open-access criticism.
