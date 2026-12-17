"""パブリックドメインの昔の絵を、縦動画の1カット（832×1216）にする。#15 で使用。
  python3 tools/edo_ukiyoe.py edo/img/src15 <出力フォルダ>
見えるのは横の中央 約620px、縦 215〜725px（見出しと黄色い帯の間）なので、絵の主役をそこに入れる。"""
import math, os, sys
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFont, ImageOps
src, out = sys.argv[1], sys.argv[2]
FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts", "ZenMaruGothic-Black.ttf")
W, H = 832, 1216
def label(im, s, y=224):
    d = ImageDraw.Draw(im); f = ImageFont.truetype(FONT, 22)
    d.text((150, y), s, font=f, fill=(30, 20, 15), stroke_width=4, stroke_fill=(255, 255, 255)); return im
def save(im, n):
    im.save(f"{out}/{n}.jpg", quality=94); Image.new("L", (W, H), 110).save(f"{out}/{n}_depth.png")
# 初鰹売り（守貞漫稿）：線画を明るい放射の背景にのせる
Z = 2; bg = Image.new("RGB", (W*Z, H*Z), (255, 236, 170)); d = ImageDraw.Draw(bg)
for i in range(0, 36, 2):
    a, b = math.radians(i*10), math.radians(i*10+10); R = 3000*Z
    d.polygon([(W, H*.8), (W+math.cos(a)*R, H*.8+math.sin(a)*R), (W+math.cos(b)*R, H*.8+math.sin(b)*R)], fill=(255, 214, 110))
bg = bg.resize((W, H), Image.LANCZOS)
g = Image.open(f"{src}/047.jpg").convert("L"); w, h = g.size
g = g.crop((int(w*.04), int(h*.05), int(w*.955), h)); ImageDraw.Draw(g).rectangle([int(w*.865), 0, w, int(h*.37)], fill=255)
g = g.point(lambda v: max(0, min(255, int((v-70)*255/110)))); g = ImageOps.contain(g, (615, 520), Image.LANCZOS)
p = Image.new("L", (W, H), 255); x, y = (W-g.width)//2, 232; p.paste(g, (x, y))
halo = Image.new("RGB", (W, H), (255, 255, 255)); m = Image.new("L", (W, H), 0)
ImageDraw.Draw(m).ellipse([x-5, y-5, x+g.width+5, y+g.height+5], fill=210)
from PIL import ImageFilter
bg = Image.composite(halo, bg, m.filter(ImageFilter.GaussianBlur(30)))
save(label(ImageChops.multiply(bg, Image.merge("RGB", (p, p, p))), "絵：『守貞漫稿』初鰹売り"), "vendor_0")
# 魚をさばく魚屋（歌川豊国 1801年ごろ）
def cut(f, box, w2, x, y, lab, n, con=True, col=1.3, bri=1.05):
    """box（割合）を切り出して幅 w2 にし、(x, y) に置く。はみ出す余白は端の色をのばして埋める"""
    import cv2, numpy as np
    im = Image.open(f"{src}/{f}").convert("RGB"); w, h = im.size
    im = im.crop((int(box[0]*w), int(box[1]*h), int(box[2]*w), int(box[3]*h)))
    im = im.resize((w2, round(im.height*w2/im.width)), Image.LANCZOS)
    if con: im = ImageOps.autocontrast(im, cutoff=1)
    im = ImageEnhance.Brightness(ImageEnhance.Color(im).enhance(col)).enhance(bri)
    a = np.array(im); t, b, l, r = max(0, y), max(0, H-y-im.height), max(0, x), max(0, W-x-w2)
    big = cv2.copyMakeBorder(cv2.GaussianBlur(a, (0, 0), 14), t, b, l, r, cv2.BORDER_REPLICATE)
    big = cv2.GaussianBlur(big, (0, 0), 12)
    m = np.zeros(big.shape[:2], np.float32); m[t:t+im.height, l:l+w2] = 1
    k = np.zeros_like(m); k[t+(10 if t else 0):t+im.height-(10 if b else 0), l+(10 if l else 0):l+w2-(10 if r else 0)] = 1
    k = (cv2.GaussianBlur(k, (0, 0), 4) * m)[..., None]; full = big.copy(); full[t:t+im.height, l:l+w2] = a
    o = (full*k + big*(1-k)).astype(np.uint8); ox, oy = max(0, -x), max(0, -y)
    save(label(Image.fromarray(o[oy:oy+H, ox:ox+W]), lab, 690 if n == "fish_0" else 224), n)
cut("037.jpg", (.01, .02, .95, .975), W, 0, -385, "絵：歌川豊国（1801年ごろ）", "fish_0")
cut("051.jpg", (.045, .10, .955, .93), 680, 76, 5, "絵：鈴木春信「水売り」", "vendor2_0", False, 1.0, 1.06)
