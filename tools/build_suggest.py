"""Build the search box's small indexes (the type-ahead and the results page), so a search
never has to load the 35 MB archive index.

data/suggest/core.json   every work (translations of one original grouped, as on the Epics
                         page) and every poet: [kind, label, sub, href, weight, extra]; a work known by
                         other titles too (the original's, another translator's) has them in
                         a seventh field, a list
data/suggest/p/<k>.json  poem titles, filed under the first three letters of each word of three
                         letters or more in the title (common words left out), so a search
                         reads one small file: [[title, author, id], ...]

Run after build_index.py (it reads data/index.json). Usage: python -I tools/build_suggest.py
"""
import io, json, os, re, unicodedata
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "suggest")


def fold(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


# Windows cannot make files with these names: they get a trailing "_" (as in app.js sgShard).
RESERVED = {"con", "prn", "aux", "nul"}
STOP = set("the and for from with that this into upon unto your thou thee thy his her our their its was are not but all who what when where which".split())


def keys_of(title):
    ws = [w for w in fold(title).split() if len(w) >= 3 and w not in STOP] or [w for w in fold(title).split()][:1]
    return {w[:3] for w in ws if len(w) >= 3} or {"___"}


def base_title(w):
    return re.sub(r"\s*\([^)]*\)\s*$", "", w["title"])


def group_names():
    """GROUP_NAMES in app.js: the works readers know by another title than their translators'."""
    src = io.open(os.path.join(ROOT, "app.js"), encoding="utf-8").read()
    return json.loads(re.search(r"const GROUP_NAMES = (\{.*?\});", src, re.S).group(1))


def group_title(ws, names):
    """groupTitle() in app.js: its name in GROUP_NAMES, else the title most of the translators use (the shortest of equals),
    so the Iliad is filed as "The Iliad" and not as its Greek name. A work held only in another
    script keeps its whole title, with the Latin spelling in brackets."""
    if len(ws) > 1 and ws[0].get("workGroup") in names:
        return names[ws[0]["workGroup"]]
    pool = [base_title(w) for w in ws if w.get("translator")] or [base_title(w) for w in ws]
    c = Counter(t for t in pool if fold(t))
    return min(c, key=lambda t: (-c[t], len(t))) if c else ws[0]["title"]


# What stands in brackets after an original's title is its name in Latin letters, or a note like these.
NOT_A_NAME = re.compile(r"\b(text|English|Latin|original|selection|fragments?|Wikisource|série)\b|^\W*\d", re.I)


def other_titles(ws, title):
    out = []
    for w in ws:
        out.append(base_title(w))
        m = re.search(r"\(([^)]*)\)\s*$", w["title"])
        if m and not w.get("translator"):
            out += [s.strip() for s in m.group(1).split(",") if not NOT_A_NAME.search(s)]
    # The group's own name ("trojan-women"), unless the author's name is part of it ("plato-ion").
    slug = fold(ws[0].get("workGroup"))
    if len(ws) > 1 and not set(slug.split()) & set(fold(ws[0].get("author")).split()):
        out.append(slug)
    seen = {fold(title)}
    names = []
    for t in dict.fromkeys(out):
        if t and t != title and (not fold(t) or fold(t) not in seen):
            seen.add(fold(t))
            names.append(t)
    return names


def main():
    idx = json.load(io.open(os.path.join(ROOT, "data", "index.json"), encoding="utf-8"))
    poets = {p["slug"]: p for p in idx["poets"]}
    works = idx.get("works") or []
    core = []
    # Works: one entry per group of translations (workGroup), else per work.
    groups, names = {}, group_names()
    for w in works:
        groups.setdefault(w.get("workGroup") or w["slug"], []).append(w)
    for g, ws in groups.items():
        title = group_title(ws, names)
        lead = ws[0]
        n = len(ws)
        href = f"#/versions/{g}" if n > 1 else f"#/work/{lead['slug']}"
        sub = lead.get("author", "")
        tr = sum(1 for w in ws if w.get("translator"))
        extra = f"{tr} translations" if tr > 1 else (f"{n} versions" if n > 1 else lead.get("type", ""))
        alt = other_titles(ws, title)
        core.append(["w", title, sub, href, 3 + min(n, 20) / 4, extra] + ([alt] if alt else []))
    for slug, p in poets.items():
        size = (p.get("poemCount") or 0) + (p.get("workCount") or 0)
        if not size:
            continue
        core.append(["p", p["name"], p.get("dates", ""), f"#/poet/{slug}", min(size, 2000) ** 0.5 / 10, p.get("category", "")])
    os.makedirs(os.path.join(OUT, "p"), exist_ok=True)
    io.open(os.path.join(OUT, "core.json"), "w", encoding="utf-8").write(json.dumps(core, ensure_ascii=False, separators=(",", ":")))
    shards = {}
    for p in idx["poems"]:
        for k in keys_of(p["title"]):
            shards.setdefault(k, []).append([p["title"], poets.get(p["id"].rsplit("/", 1)[0], {}).get("name", ""), p["id"]])
    old = set(os.listdir(os.path.join(OUT, "p")))
    for k, rows in shards.items():
        name = k + ("_" if k in RESERVED else "") + ".json"
        io.open(os.path.join(OUT, "p", name), "w", encoding="utf-8").write(json.dumps(rows, ensure_ascii=False, separators=(",", ":")))
        old.discard(name)
    for f in old:
        os.remove(os.path.join(OUT, "p", f))
    size = os.path.getsize(os.path.join(OUT, "core.json"))
    print(f"suggest: {len(core)} works and poets ({size // 1024} KB), {len(idx['poems'])} poem titles in {len(shards)} files")


if __name__ == "__main__":
    main()
