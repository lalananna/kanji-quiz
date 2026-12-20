"""#21 の回文の歌を和紙に縦書きする絵。 python3 tools/edo_poem21.py out.jpg"""
import math, os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FN = lambda s: ImageFont.truetype(os.path.join(R, "fonts", "ZenMaruGothic-Black.ttf"), s)
P = ["なかきよの", "とおのねふりの", "みなめさめ", "なみのりふねの", "おとのよきかな"]
s = "".join(P); assert s == s[::-1]
W, H, Z = 832, 1216, 2
bg = Image.new("RGB", (W*Z, H*Z), (190, 232, 255)); d = ImageDraw.Draw(bg)
for i in range(0, 36, 2):
    a, b = math.radians(i*10), math.radians(i*10+10); L = 3000*Z
    d.polygon([(W, H*.8), (W+math.cos(a)*L, H*.8+math.sin(a)*L), (W+math.cos(b)*L, H*.8+math.sin(b)*L)], fill=(140, 208, 250))
bg = bg.resize((W, H), Image.LANCZOS); d = ImageDraw.Draw(bg)
sh = Image.new("L", (W, H), 0); ImageDraw.Draw(sh).rectangle([192, 242, 658, 752], fill=130)
bg.paste((40, 70, 110), (0, 0), sh.filter(ImageFilter.GaussianBlur(10)))
d.rectangle([182, 228, 648, 740], fill=(255, 250, 232), outline=(214, 170, 60), width=8)
f = FN(58)
for c, t in enumerate(P):
    x = 590 - c*87
    for r, ch in enumerate(t):
        col = (215, 35, 40) if (c, r) in ((0, 0), (4, len(P[4])-1)) else (25, 25, 30)
        d.text((x, 284 + r*64), ch, font=f, fill=col, anchor="mm")
def arrow(x, y0, y1, col):
    k = 1 if y1 > y0 else -1
    d.line([(x, y0), (x, y1 - k*30)], fill=col, width=16)
    d.polygon([(x-26, y1 - k*34), (x+26, y1 - k*34), (x, y1)], fill=col)
arrow(684, 300, 640, (215, 35, 40)); arrow(148, 640, 300, (20, 90, 200))
bg.save(sys.argv[1], quality=95); Image.new("L", (W, H), 110).save(sys.argv[1][:-4] + "_depth.png")
