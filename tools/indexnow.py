"""Tell Bing (and the other IndexNow engines: Yandex, Seznam, Naver; Bing's index also serves
ChatGPT search, Copilot and DuckDuckGo) which pages of poetrycodex.com are new or changed,
so they are crawled within days instead of weeks. Free, no account: https://www.indexnow.org

The key below is public by design: the file /<KEY>.txt on the site proves the site is ours.

usage (from the repository root, after a publish, when the pages are live):
    python tools/indexnow.py --changed <old-commit> [<new-commit>]
        every static page (poem/, poet/, work/, guide/, blog/, eras/, about/, glossary/) added or changed between the two commits
    python tools/indexnow.py --all
        every URL in the live sitemaps (a one-time first submission; the engines may take weeks)
    python tools/indexnow.py --dry-run ...   list what would be sent, send nothing
"""
import json, os, re, subprocess, sys, time, urllib.request

KEY = "1dbcd8556ca3a8a6560514858a13f04c"
HOST = "poetrycodex.com"
SITE = "https://" + HOST
ENDPOINT = "https://api.indexnow.org/indexnow"
BATCH = 10000          # the protocol's maximum per request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = "PoetryCodex-IndexNow/1.0"
PAGE_DIRS = ("poem/", "poet/", "work/", "guide/", "blog/", "eras/", "about/", "glossary/")


def changed_urls(old, new="HEAD"):
    out = subprocess.run(["git", "diff", "--name-only", "--diff-filter=AM", old, new, "--", *PAGE_DIRS, "index.html"],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    urls = []
    for f in out:
        if f == "index.html":
            urls.append(SITE + "/")
        elif f.endswith("/index.html"):
            urls.append(SITE + "/" + f[:-len("index.html")])
    return sorted(set(urls))


def sitemap_urls():
    def get(url):
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        return urllib.request.urlopen(req, timeout=60).read().decode("utf-8")
    index = get(SITE + "/sitemap.xml")
    urls = []
    for sm in re.findall(r"<loc>([^<]+)</loc>", index):
        urls += re.findall(r"<loc>([^<]+)</loc>", get(sm))
    return urls


def submit(urls, dry):
    print(f"{len(urls)} URLs to submit")
    for i in range(0, len(urls), BATCH):
        part = urls[i:i + BATCH]
        if dry:
            print("would send", len(part), "from", part[0]); continue
        body = json.dumps({"host": HOST, "key": KEY, "keyLocation": f"{SITE}/{KEY}.txt", "urlList": part}).encode()
        req = urllib.request.Request(ENDPOINT, data=body, method="POST",
                                     headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                print(f"batch {i // BATCH + 1}: {len(part)} URLs -> HTTP {r.status}")
        except urllib.error.HTTPError as e:
            print(f"batch {i // BATCH + 1}: HTTP {e.code} {e.read()[:200]!r}")
            if e.code in (403, 422):   # key not found yet / URLs not on this host: stop, do not hammer
                return
        time.sleep(2)


def main():
    a = sys.argv[1:]
    dry = "--dry-run" in a
    a = [x for x in a if x != "--dry-run"]
    if a[:1] == ["--all"]:
        urls = sitemap_urls()
    elif a[:1] == ["--changed"] and len(a) >= 2:
        urls = changed_urls(a[1], a[2] if len(a) > 2 else "HEAD")
    else:
        print(__doc__); sys.exit(1)
    if urls:
        submit(urls, dry)
    else:
        print("nothing to submit")


if __name__ == "__main__":
    main()
