"""パブリックドメインの昔の絵から一部を切り出して、縦動画の1カット（832×1216）にする汎用版（#17 から）。
  python3 tools/edo_cut.py <元の絵> <x0,y0,x1,y1 px> <横幅> <置くx> <置くy> <ラベル> <出力 .jpg>
見えるのは横の中央 約620px、縦 215〜745px（見出しと黄色い帯の間）。そこに主役を入れる。余白は端の色をのばして埋める。"""
import os, sys
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont
FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts", "ZenMaruGothic-Black.ttf")
W, H = 832, 1216; LX, LY = map(int, os.environ.get("LABEL", "130,226").split(","))
src, box, w2, x, y, lab, out = sys.argv[1:8]
w2, x, y = int(w2), int(x), int(y)
im = Image.open(src).convert("RGB").crop(tuple(int(v) for v in box.split(",")))
im = im.resize((w2, round(im.height * w2 / im.width)), Image.LANCZOS)
im = ImageEnhance.Brightness(ImageEnhance.Color(im).enhance(1.2)).enhance(1.08)
a = np.array(im); t, b, l, r = max(0, y), max(0, H - y - im.height), max(0, x), max(0, W - x - w2)
big = cv2.GaussianBlur(cv2.copyMakeBorder(a, t, b, l, r, cv2.BORDER_REPLICATE), (0, 0), 60)
full = big.copy(); full[t:t + im.height, l:l + w2] = a
m = np.zeros(big.shape[:2], np.float32)   # つぎ目をぼかす
m[t + (14 if t else 0):t + im.height - (14 if b else 0), l + (14 if l else 0):l + w2 - (14 if r else 0)] = 1
k = cv2.GaussianBlur(m, (0, 0), 5)[..., None]; big = (full * k + big * (1 - k)).astype(np.uint8)
ox, oy = max(0, -x), max(0, -y)
o = Image.fromarray(big[oy:oy + H, ox:ox + W]); d = ImageDraw.Draw(o)
d.text((LX, LY), lab, font=ImageFont.truetype(FONT, 22), fill=(30, 20, 15), stroke_width=4, stroke_fill=(255, 255, 255))
o.save(out, quality=94); Image.new("L", (W, H), 110).save(out[:-4] + "_depth.png")
