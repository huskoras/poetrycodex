#!/usr/bin/env python3
"""
Make the wide link-preview images (og:image, 1200 x 630 JPEG) in og/: one for every tradition
(og/<era-slug>.jpg) and one general (og/poetry-codex.jpg). tools/build_pages.py uses them on every
page that has no portrait to show: poems and poets without one, long works, study guides,
articles, the glossary and the hubs.

Each shows the tradition's artwork (eras/<slug>-1200.webp, the object of its era page) beside its
name; a tradition without artwork, and Ancient Greek & Roman (whose agate photograph is the
excavators'), shows the Codex's own medallion. The credit of the photograph is printed small on
the image, because a shared image travels without the page that credits it.

Run by hand when an era image or a tradition is added (needs Pillow and the fonts in fonts/); the
JPEGs are committed. An image that comes out the same is not written again.

    python tools/make_share_images.py
"""
import io
import json
import os
import re

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 1200, 630
GROUND, GOLD, INK, SOFT = (22, 28, 37), (203, 166, 80), (240, 236, 226), (172, 176, 182)


def font(name, size, weight=None):
    f = ImageFont.truetype(os.path.join(ROOT, "fonts", name + ".woff2"), size)
    if weight:
        try:
            axes = f.get_variation_axes()
            f.set_variation_by_axes([weight if (a.get("name") or b"").lower().startswith(b"weight") else a["default"] for a in axes])
        except OSError:
            pass
    return f


def categories():
    """CATEGORY_ORDER's names and CATEGORY_SLUGS from app.js."""
    src = io.open(os.path.join(ROOT, "app.js"), encoding="utf-8").read()
    block = re.search(r"const CATEGORY_SLUGS = \{(.*?)\};", src, re.S).group(1)
    return re.findall(r'"([^"]+)": "([^"]+)"', block)


def wrap(draw, text, f, width):
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if cur and draw.textlength(t, font=f) > width:
            lines.append(cur)
            cur = word
        else:
            cur = t
    return lines + [cur]


def card(title, art, line, credit=""):
    im = Image.new("RGB", (W, H), GROUND)
    d = ImageDraw.Draw(im)
    pic = Image.open(art).convert("RGBA")
    box_w, box_h = 560, 530
    k = min(box_w / pic.width, box_h / pic.height)
    pic = pic.resize((round(pic.width * k), round(pic.height * k)), Image.LANCZOS)
    im.paste(pic, (50 + (box_w - pic.width) // 2, 50 + (box_h - pic.height) // 2), pic)
    x, width = 660, W - 660 - 50
    d.line((x, 118, x + 70, 118), fill=GOLD, width=3)
    d.text((x, 140), "POETRY CODEX", font=font("inter-normal-latin", 24, 600), fill=GOLD, spacing=6)
    big = font("fraunces-normal-latin", 68, 500)
    lines = wrap(d, title, big, width)
    if len(lines) > 3:
        big = font("fraunces-normal-latin", 56, 500)
        lines = wrap(d, title, big, width)
    y = 196
    for ln in lines:
        d.text((x, y), ln, font=big, fill=INK)
        y += round(big.size * 1.16)
    small = font("inter-normal-latin", 25, 400)
    y += 24
    for ln in wrap(d, line, small, width):
        d.text((x, y), ln, font=small, fill=SOFT)
        y += 36
    if credit:
        tiny = font("inter-normal-latin", 14, 400)
        cl = wrap(d, credit, tiny, width)
        y = H - 40 - 19 * (len(cl) - 1)
        for ln in cl:
            d.text((x, y), ln, font=tiny, fill=(130, 136, 144))
            y += 19
    return im


def save(im, name):
    os.makedirs(os.path.join(ROOT, "og"), exist_ok=True)
    path = os.path.join(ROOT, "og", name + ".jpg")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=84, optimize=True, progressive=True)
    new = buf.getvalue()
    if os.path.exists(path) and open(path, "rb").read() == new:
        return
    with open(path, "wb") as f:
        f.write(new)
    print(f"og/{name}.jpg  {len(new) // 1024} KB")


def main():
    coin = os.path.join(ROOT, "coin.png")
    line = "Complete poems, free to read, in the public domain"
    credits = json.load(io.open(os.path.join(ROOT, "data", "era-art.json"), encoding="utf-8"))
    save(card("The world’s poetry, from Gilgamesh to the moderns", coin, line), "poetry-codex")
    for name, slug in categories():
        art = os.path.join(ROOT, "eras", slug + "-1200.webp")
        info = credits.get(slug) or {}
        if os.path.exists(art):
            credit = (info.get("title", "") + ". " + info.get("credit", "")).strip(". ") + "."
        else:
            art, credit = coin, ""
        save(card(name + " poetry", art, line, credit), slug)


if __name__ == "__main__":
    main()
