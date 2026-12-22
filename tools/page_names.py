"""What a static page calls a poem (used by tools/build_pages.py and tools/hub_pages.py).

Several thousand poems have a title that names nothing: "(untitled)", "XLIII", "Sonnet 18",
"Song.", "Amoretti: Sonnet LXXV"; and some poets have several poems with one title. Readers know
and search for those by their first line, so wherever a page names a poem away from its own text
(<title>, link previews, the poet's list, "More by", Previous / Next) the first line is added:
"Sonnet 18: Shall I compare thee to a summer's day?". The titles stored in data/ are untouched, and
the page's heading still prints the title of the source, with the first line under it.

data/page-titles.json ({poem id: name}) overrules this for single poems; an id whose name in
data/famous.json ("as") differs from its title also gets its first line.
"""
import re
import unicodedata
from collections import Counter

NUM = r"(?:[IVXLCDMivxlcdm]+|\d+[a-z]?)"
# Words that say what kind of thing a poem is, not which one.
KIND = (r"(?:sonn?ets?|sonetto|soneto|songs?|odes?|another|no|number|nr|canto|cantos|poems?|fragments?|epigrams?|hymns?|psalms?|"
        r"elegy|elegie|elegies|quatrains?|lines|stanzas?|verses?|ballad|ballade|ballads|lyrics?|madrigals?|canzone|rondeau|rondel|rondo|"
        r"chanson|chansons|epitaph|riddles?|carmen|ghazals?|ghazel|gazel|rubai|impromptu|villanelle|triolet|sestina|parts?|books?|"
        r"chapters?|laments?|pastoral|catch|round|air|glee|duet|chorus|untitled|the same|a song|an ode|a sonnet|an epigram|a ballad|"
        r"a fragment|an elegy|a hymn|an epitaph|to the same|lied|lieder|romance|rima|rimas|poema|poemas|cancion|canción|letrilla|sijo|tanka|haiku)")
WHOLE = re.compile(rf"\(?\W*(?:{KIND}|{NUM})(?:[\s,.:()\-]+(?:{KIND}|{NUM}))*\W*(?:\([^()]*\))?\W*", re.I)
ENDS_NUM = re.compile(r"(?:^|[\s,:.#(])(" + NUM + r")[.)\s]*(?:\([^()]*\))?\s*$")
YEAR = re.compile(r"[12]\d{3}$")
HEADING = re.compile(r"(?:the\s+)?(?:argument|book|canto|part|chapter|act|scene|stanza|strophe|antistrophe|epode|chorus|incipit)\b[\s\divxlc.:]*$", re.I)


def tidy(s):
    """One line, single spaces, and the typewriter's dash as a dash ("If--")."""
    return re.sub(r"\s+", " ", (s or "").replace("--", "—")).strip()


def fold(s):
    s = "".join(c for c in unicodedata.normalize("NFKD", (s or "").lower()) if not unicodedata.combining(c))
    return re.sub(r"[^\w]+", " ", s).strip()


def untitled(title):
    return "untitled" in (title or "").lower()


def generic(title):
    """The title says what kind of poem this is, or its number, and not which poem it is."""
    t = tidy(title)
    if not re.search(r"\w", t) or untitled(t) or WHOLE.fullmatch(t):
        return True
    m = ENDS_NUM.search(t)
    if not m or YEAR.search(m.group(1)):
        return False
    n = m.group(1)
    if n.isalpha():
        if not n.isupper() or not re.fullmatch(r"M{0,3}(CM|CD|D?C{0,4})(XC|XL|L?X{0,4})(IX|IV|V?I{0,4})", n):
            return False          # "Mix", "di": a word, not a numeral
        if len(n) == 1:           # "Thou and I", "To M.": a numeral only after a mark or a kind-word
            return bool(re.search(rf"(?:[,:.(]|\b{KIND})\s*{n}\W*(?:\([^()]*\))?\s*$", t, re.I))
    return True


def uncap(line):
    """A printer's opening ("COme live", "SHALL I compare", "I CAUGHT this") in ordinary letters."""
    m = re.match(r"(\W*)([A-Z])([A-Z])(?=[a-z'’])", line)
    if m:
        line = m.group(1) + m.group(2) + m.group(3).lower() + line[m.end():]
    m = re.match(r"(\W*(?:[IAO]\s+)?)([A-Z][A-Z'’]+)(?=[\s,;:.!?])", line)
    if m and re.search(r"[a-z]", line) and m.group(2) not in ("LORD", "GOD", "II", "III", "IV"):
        word = m.group(2)
        first = not re.search(r"\w", m.group(1))
        line = m.group(1) + (word[0] + word[1:].lower() if first else word.lower()) + line[m.end():]
    return re.sub(r"^(\W*I )([A-Z])(?=[a-z])", lambda x: x.group(1) + x.group(2).lower(), line)


def first_line(text, limit=62):
    """The poem's first line of real words, without headings, trimmed to a readable length."""
    for raw in (text or "").split("\n"):
        line = tidy(raw).replace("_", "")
        line = re.sub(r"^\W*\d+[.)]?\s+", "", line)
        letters = [c for c in line if c.isalpha()]
        wide = sum(1 for c in letters if unicodedata.east_asian_width(c) in "WF")
        if (len(letters) < 9 or len(line.split()) < 2) and wide < 4:
            continue
        if not wide and any(c.isupper() for c in letters) and not any(c.islower() for c in letters):
            continue                       # a heading in capitals
        if HEADING.match(line) or re.match(r"[\[(].*[\])]\W*$", line):
            continue                       # "Canto I.", "[A fragment]"
        line = uncap(line).strip(" \"“”‘«»*—-")
        if len(line) > limit:
            cut = line[:limit]
            line = (cut.rsplit(" ", 1)[0] if " " in cut[limit // 2:] else cut).rstrip(" ,;:.—-") + "…"
        return line.rstrip(" ,;:.—-") if not line.endswith("…") else line
    return ""


class Names:
    """The names of one poet's poems. For poem j: full(j), what lists, links and <title> say;
    heading(j), the page's h1; line(j), the first line printed under the h1 ("" when the title
    already names the poem)."""

    def __init__(self, slug, poems, overrides=None, forced=()):
        self.poems, self.slug = poems, slug
        self.overrides, self.forced = overrides or {}, forced
        self.count = Counter(tidy(p["title"]).casefold() for p in poems if not p.get("dupOf"))
        self.cache = {}

    def _make(self, j):
        p = self.poems[j]
        title, pid = tidy(p["title"]), f"{self.slug}/{j}"
        over = self.overrides.get(pid)
        if over:
            return (over, over, "") if untitled(title) else (over, title, first_line(p.get("text")))
        need = generic(title) or self.count[title.casefold()] > 1 or pid in self.forced
        line = first_line(p.get("text")) if need else ""
        if not line:
            return title, title, ""
        if untitled(title):
            return line, line, ""
        a, b = fold(line)[:24], fold(title)
        if a and (a in b or (len(b) > 12 and fold(line).startswith(b))):
            return title, title, ""        # "Song: When I am dead, my dearest" says it already
        return re.sub(r"[\s.:,;]+$", "", title) + ": " + line, title, line

    def _get(self, j):
        if j not in self.cache:
            self.cache[j] = self._make(j)
        return self.cache[j]

    def full(self, j):
        return re.sub(r"(?<=[a-z]{3})\.$", "", self._get(j)[0])      # "The good-morrow." closes no sentence here

    def heading(self, j):
        return self._get(j)[1]

    def line(self, j):
        return self._get(j)[2]
