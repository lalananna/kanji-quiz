import sys
#!/usr/bin/env python3
"""横長サムネイル（1280x720）：背景の実写＋当時の写真＋題名。  python3 tools/poster.py 設定.json 出力.jpg"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = lambda w, s: ImageFont.truetype(os.path.join(R, "fonts", f"ShipporiMincho-{w}.ttf"), s)
cfg = json.load(open(sys.argv[1], encoding="utf-8"))
W, H = 1280, 720

def sepia(im):
    g = ImageOps.grayscale(im)
    return Image.merge("RGB", [g.point(lambda v: min(255, int(v * 1.08))), g.point(lambda v: int(v * .98)), g.point(lambda v: int(v * .82))])

def fade(size, l=0, r=0, t=0, b=0):
    w, h = size
    x = np.ones((h, w), np.float32)
    for n, ax, rev in ((l, 1, False), (r, 1, True), (t, 0, False), (b, 0, True)):
        if not n: continue
        ramp = np.clip(np.arange(w if ax else h) / n, 0, 1)
        if rev: ramp = ramp[::-1]
        x *= ramp[None, :] if ax else ramp[:, None]
    return Image.fromarray((x * 255).astype(np.uint8))

bg = Image.open(os.path.join(R, cfg["bg"])).convert("RGB")
bg = ImageOps.fit(bg, (W, H), centering=tuple(cfg.get("bg_center", (0.5, 0.5))))
bg = ImageEnhance.Brightness(ImageEnhance.Color(bg).enhance(cfg.get("bg_color", 0.85))).enhance(cfg.get("bg_bright", 0.6))
img = bg.convert("RGBA")
for p in cfg.get("photos", []):
    im = Image.open(os.path.join(R, p["file"])).convert("RGB")
    if p.get("crop"):
        x0, y0, x1, y1 = p["crop"]; im = im.crop((int(x0 * im.width), int(y0 * im.height), int(x1 * im.width), int(y1 * im.height)))
    if p.get("sepia", True): im = sepia(im)
    im = ImageEnhance.Contrast(im).enhance(1.1)
    w = p["w"]; im = im.resize((w, int(w * im.height / im.width)), Image.LANCZOS)
    e = p.get("fade", [40, 40, 30, 60])
    img.paste(im, tuple(p["pos"]), fade(im.size, *e))
sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(sh)
for y in range(H):
    d.line([(0, y), (W, y)], fill=(0, 0, 0, int(230 * max(0, (y - 380) / 340) ** 1.1)))
img.alpha_composite(sh)

def text(xy, s, f, fill, sw=4):
    g = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).text((xy[0] + 3, xy[1] + 5), s, font=f, fill=(0, 0, 0, 230), anchor="mm", stroke_width=sw + 4, stroke_fill=(0, 0, 0, 230))
    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(7)))
    ImageDraw.Draw(img).text(xy, s, font=f, fill=fill, anchor="mm", stroke_width=sw, stroke_fill=(25, 15, 8))

EN_ONLY = "--en" in sys.argv                # 英語版の動画のサムネ（英語だけ）
text((640, 52), "A  TRUE  STORY" if EN_ONLY else "本 当 に あ っ た 物 語", F("Medium", 30), (238, 226, 200), 2)
if EN_ONLY:
    es = 120
    while F("SemiBold", es).getlength(cfg["en"]) > 1180: es -= 4
    text((640, 610), cfg["en"], F("SemiBold", es), (255, 255, 255), 6)
    img.convert("RGB").save(sys.argv[2], quality=93); print("ok", sys.argv[2]); sys.exit(0)
size = 170
while F("SemiBold", size).getlength(cfg["title"]) > 1100: size -= 4
# 2026-12-30：サムネの文字は1行10文字以内（スマホの縮小表示で読める大きさ）。2行目は使わない
assert len(cfg["title"]) <= 10, f"サムネの文字が10文字を超えています: {cfg['title']}"
if not cfg.get("en"): sys.exit("サムネに英語（\"en\"）がない")  # 2026-12-30 必須
if cfg.get("en"):                       # 2026-12-30：英語も入れる（日本語の下に、スマホで読める大きさ）
    text((640, 560), cfg["title"], F("SemiBold", size), (255, 255, 255), 6)
    es = 64
    while F("SemiBold", es).getlength(cfg["en"]) > 1150: es -= 2
    text((640, 668), cfg["en"], F("SemiBold", es), (246, 214, 150), 4)
else:
    text((640, 600), cfg["title"], F("SemiBold", size), (255, 255, 255), 6)
img.convert("RGB").save(sys.argv[2], quality=93)
print("ok", sys.argv[2])
