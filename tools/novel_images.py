#!/usr/bin/env python3
"""サウンドノベル試作：場面ごとの写真の候補を Pixabay から集め、一覧画像を作る（2027-01-02）
  使い方: python3 tools/novel_images.py novel/n001.json 出力フォルダ"""
import json, os, sys, urllib.parse, urllib.request
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

ep = json.load(open(sys.argv[1], encoding="utf-8"))
out = sys.argv[2]
os.makedirs(out, exist_ok=True)
KEY = os.environ["PIXABAY_API_KEY"]
UA = {"User-Agent": "kanji-quiz-novel/1.0"}


def get(url, binary=False):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
        b = r.read()
    return b if binary else json.loads(b)


def dark(im):
    """確認用に、本番に近い暗さで見せる"""
    im = ImageEnhance.Color(im).enhance(0.45)
    im = ImageEnhance.Brightness(im).enhance(0.55)
    return ImageEnhance.Contrast(im).enhance(1.25)


cand = {}
for sc, qs in ep["scenes"].items():
    if sc in ep.get("pick", {}):
        continue
    seen, items = set(), []
    for q in qs:
        url = "https://pixabay.com/api/?" + urllib.parse.urlencode({"key": KEY, "q": q, "image_type": "photo", "orientation": "horizontal",
                                                                    "per_page": 6, "safesearch": "true", "min_width": 1600})
        for h in get(url).get("hits", []):
            if h["id"] in seen:
                continue
            seen.add(h["id"]); items.append(h)
            if len([i for i in items]) >= 12:
                break
    items = items[:12]
    thumbs = []
    for i, h in enumerate(items):
        fn = os.path.join(out, f"{sc}_{h['id']}.jpg")
        open(fn, "wb").write(get(h["largeImageURL"], True))
        im = dark(Image.open(fn).convert("RGB")); im.thumbnail((400, 225))
        thumbs.append((h["id"], im))
    cand[sc] = [{"id": h["id"], "user": h.get("user"), "page": h["pageURL"], "tags": h["tags"]} for h in items]
    W = 4
    S = Image.new("RGB", (W * 400, ((len(thumbs) + W - 1) // W) * 245), "black")
    d = ImageDraw.Draw(S)
    for i, (pid, im) in enumerate(thumbs):
        x, y = (i % W) * 400, (i // W) * 245
        S.paste(im, (x, y)); d.text((x + 6, y + 228), str(pid), fill="yellow")
    S.save(os.path.join(out, f"sheet_{sc}.jpg"), quality=85)
    print(sc, len(items), "枚", flush=True)
json.dump(cand, open(os.path.join(out, "candidates.json"), "w"), ensure_ascii=False, indent=1)
