#!/usr/bin/env python3
"""第1話 横長サムネイル（1280x720）：日本とトルコの国旗・使節団・オスマン・パシャ・題名"""
import os, sys
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WM = os.path.join(R, "story/footage/wm")
F = lambda w, s: ImageFont.truetype(os.path.join(R, "fonts", f"ShipporiMincho-{w}.ttf"), s)
FLAG_TR, FLAG_JP, out = sys.argv[1], sys.argv[2], sys.argv[3]
W, H = 1280, 720

def sepia(im, k=1.0):
    g = ImageOps.grayscale(im)
    return Image.merge("RGB", [g.point(lambda v: min(255, int(v * 1.08 * k))), g.point(lambda v: int(v * 0.98 * k)), g.point(lambda v: int(v * 0.82 * k))])

def fade_mask(size, l=0, r=0, t=0, b=0):
    w, h = size
    m = Image.new("L", size, 255)
    d = ImageDraw.Draw(m)
    for i in range(max(l, r, t, b)):
        if i < l: d.line([(i, 0), (i, h)], fill=int(255 * i / l))
        if i < r: d.line([(w - 1 - i, 0), (w - 1 - i, h)], fill=int(255 * i / r))
    m2 = Image.new("L", size, 255); d2 = ImageDraw.Draw(m2)
    for i in range(max(t, b)):
        if i < t: d2.line([(0, i), (w, i)], fill=int(255 * i / t))
        if i < b: d2.line([(0, h - 1 - i), (w, h - 1 - i)], fill=int(255 * i / b))
    return Image.fromarray(__import__("numpy").minimum(__import__("numpy").array(m), __import__("numpy").array(m2)))

# 背景：嵐の海をゆくエルトゥールル号の絵（暗く）
bg = Image.open(os.path.join(WM, "wm_Voyage_of_frigate_Ertugrul_to_Japan_by_Commodore_Mirliva_Nur.jpg")).convert("RGB")
bg = ImageOps.fit(bg, (W, H), centering=(0.5, 0.55))
bg = ImageEnhance.Brightness(ImageEnhance.Color(bg).enhance(0.75)).enhance(0.55)
img = bg.convert("RGBA")

# 国旗：右上にトルコ、左上に日本（はためく実写から切り出し、端をぼかす）
def flag(path, box, size, pos, l=0, r=0, t=0, b=0):
    f = Image.open(path).convert("RGB")
    f = f.crop(box) if box else f
    f = ImageOps.fit(f, size)
    f = ImageEnhance.Brightness(f).enhance(0.85)
    img.paste(f, pos, fade_mask(size, l, r, t, b))
tr = Image.open(FLAG_TR); jp = Image.open(FLAG_JP)
flag(FLAG_TR, (int(tr.width * 0.1), int(tr.height * 0.05), int(tr.width * 0.58), int(tr.height * 0.75)), (600, 400), (W - 600, 0), l=200, b=170)
flag(FLAG_JP, None, (560, 380), (0, 0), r=220, b=160)

# 使節団（エルトゥールル号の士官と日本の士官）：中央下、額縁風
grp = Image.open(os.path.join(WM, "wm_Ertu_rul_F_rkateyni_m_rettebat_ve_Japon_subaylar_1890_civar_.jpg")).convert("RGB")
grp = sepia(grp).resize((560, int(560 * grp.height / grp.width)), Image.LANCZOS)
grp = ImageEnhance.Contrast(grp).enhance(1.1)
gx, gy = 360, 300
img.paste(grp, (gx, gy), fade_mask(grp.size, 40, 40, 30, 60))

# オスマン・パシャ：右側に大きく
op = Image.open(os.path.join(WM, "wm_Admiral_Ali_Osman_Pasha_close_jpg.jpg")).convert("RGB")
op = op.crop((0, 0, op.width, int(op.height * 0.86)))          # 下の文字を外す
op = sepia(op).resize((300, int(300 * op.height / op.width)), Image.LANCZOS)
m = Image.new("L", op.size, 0)
ImageDraw.Draw(m).ellipse([int(op.width * 0.14), int(op.height * 0.06), int(op.width * 0.86), int(op.height * 0.98)], fill=255)
m = m.filter(ImageFilter.GaussianBlur(18))
img.paste(op, (W - op.width - 20, 300), m)

# 下を暗く（題名を立たせる）
sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(sh)
for y in range(H):
    d.line([(0, y), (W, y)], fill=(0, 0, 0, int(225 * max(0, (y - 380) / 340) ** 1.1)))
img.alpha_composite(sh)

def text(xy, s, f, fill, sw=4, glow=(0, 0, 0, 230)):
    g = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).text((xy[0] + 3, xy[1] + 5), s, font=f, fill=glow, anchor="mm", stroke_width=sw + 4, stroke_fill=glow)
    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(7)))
    ImageDraw.Draw(img).text(xy, s, font=f, fill=fill, anchor="mm", stroke_width=sw, stroke_fill=(25, 15, 8))

text((640, 52), "本 当 に あ っ た 物 語", F("Medium", 30), (238, 226, 200), 2)
size = 158
while F("SemiBold", size).getlength("95年後の恩返し") > 1180: size -= 4
text((610, 560), "95年後の恩返し", F("SemiBold", size), (255, 255, 255), 6)
text((610, 668), "Repaid 95 Years Later", F("SemiBold", 64), (246, 214, 150), 4)   # 英語（2026-12-30）
img.convert("RGB").save(out, quality=93)
print("ok", out)
