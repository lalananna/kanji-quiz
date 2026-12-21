"""#23・#24 の図：一分判（PDの写真）・富くじの箱とキリ・禁止から復活までの年表。 python3 tools/edo_figs23.py"""
import math, os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from edo_frame import rays, FONT
W, H, Z = 832, 1216, 2
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = lambda s: ImageFont.truetype(FONT, s * Z)
INK = (45, 25, 10)


def save(im, p):
    im.convert("RGB").resize((W, H), Image.LANCZOS).save(f"{R}/edo/ai/{p}_0.jpg", quality=94)
    Image.new("L", (W, H), 110).save(f"{R}/edo/ai/{p}_0_depth.png")


def bg(a=(255, 236, 170), b=(255, 214, 110)):
    return rays(a, b).resize((W * Z, H * Z), Image.LANCZOS)


def label(d, t, y):
    d.text((W * Z // 2, y * Z), t, anchor="mm", font=F(24), fill=(30, 20, 15), stroke_width=5 * Z, stroke_fill="white")


# 一分判
im = bg((255, 226, 226), (255, 196, 196)); src = Image.open(f"{R}/edo/img/src23/ichibuban.jpg").convert("RGB")
for i, box in enumerate(((14, 18, 133, 212), (165, 18, 282, 212))):
    s = src.width / 300 if src.width != 300 else 1
    c = src.crop([int(v * src.width / 300) for v in box])
    c = c.resize((250 * Z, int(250 * Z * c.height / c.width)), Image.LANCZOS)
    m = Image.new("L", c.size, 0); ImageDraw.Draw(m).rounded_rectangle([4, 4, c.width - 4, c.height - 4], 20 * Z, fill=255)
    x, y = (150 + i * 282) * Z, 245 * Z
    sh = Image.new("L", im.size, 0); sh.paste(m, (x + 10 * Z, y + 12 * Z)); im.paste((150, 90, 60), (0, 0), sh.filter(ImageFilter.GaussianBlur(12)).point(lambda v: v // 2))
    im.paste(c, (x, y), m)
d = ImageDraw.Draw(im); label(d, "一分判（表と裏・本物の写真）", 700); save(im, "ep023/coin")

# 箱とキリ
im = bg(); d = ImageDraw.Draw(im); P = lambda *a: [(x * Z, y * Z) for x, y in a]
d.polygon(P((206, 520), (290, 440), (626, 440), (542, 520)), fill=(238, 190, 120), outline=INK, width=5 * Z)
d.polygon(P((542, 520), (626, 440), (626, 690), (542, 770)), fill=(176, 116, 58), outline=INK, width=5 * Z)
d.rectangle([206 * Z, 520 * Z, 542 * Z, 770 * Z], fill=(212, 154, 86), outline=INK, width=5 * Z)
for y in (580, 640, 700): d.line(P((216, y), (532, y + 3)), fill=(186, 126, 64), width=3 * Z)
d.text((374 * Z, 632 * Z), "富", anchor="mm", font=F(150), fill=INK)
d.ellipse([376 * Z, 460 * Z, 456 * Z, 500 * Z], fill=(70, 38, 15), outline=INK, width=4 * Z)
# キリ（長い柄）と、突き刺さった木札
d.rounded_rectangle([407 * Z, 60 * Z, 427 * Z, 330 * Z], 8 * Z, fill=(190, 60, 50), outline=INK, width=4 * Z)
d.polygon(P((411, 330), (423, 330), (417, 452)), fill=(225, 230, 238), outline=INK, width=3 * Z)
tag = Image.new("RGBA", (260 * Z, 84 * Z), (0, 0, 0, 0)); t = ImageDraw.Draw(tag)
t.rounded_rectangle([3 * Z, 3 * Z, 257 * Z, 81 * Z], 8 * Z, fill=(255, 238, 200), outline=INK, width=5 * Z)
t.text((130 * Z, 42 * Z), "松 百八番", anchor="mm", font=F(46), fill=(200, 30, 30))
tag = tag.rotate(6, expand=True, resample=Image.BICUBIC); im.paste(tag, (287 * Z, 342 * Z), tag)
d.polygon(P((413, 405), (421, 405), (417, 462)), fill=(225, 230, 238), outline=INK, width=3 * Z)
for x0, y0, x1, y1 in ((250, 330, 205, 290), (235, 385, 175, 380), (585, 330, 630, 290), (600, 385, 660, 380)):
    d.line(P((x0, y0), (x1, y1)), fill=(235, 45, 45), width=9 * Z)
save(im, "ep024/box")

# 年表
im = bg((214, 240, 255), (180, 224, 250)); d = ImageDraw.Draw(im)
for y, yr, tx, col in ((235, "1842年", "全面禁止", (60, 60, 70)), (570, "1945年", "復活！", (225, 45, 45))):
    d.rounded_rectangle([140 * Z, y * Z, 692 * Z, (y + 150) * Z], 26 * Z, fill="white", outline=col, width=9 * Z)
    d.text((290 * Z, (y + 75) * Z), yr, anchor="mm", font=F(68), fill=INK); d.text((548 * Z, (y + 75) * Z), tx, anchor="mm", font=F(58), fill=col)
d.polygon(P((376, 400), (456, 400), (456, 480), (520, 480), (416, 558), (312, 480), (376, 480)), fill=(255, 200, 0), outline=INK, width=5 * Z)
d.text((580 * Z, 470 * Z), "約100年", anchor="mm", font=F(52), fill=INK, stroke_width=6 * Z, stroke_fill="white")
save(im, "ep024/century")
