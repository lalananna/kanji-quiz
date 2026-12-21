"""昔の絵（PD）を紙に貼ったように、明るい放射の背景にのせる。 python3 tools/edo_frame.py in.jpg x0,y0,x1,y1(0〜1) ラベル out.jpg"""
import math, os, sys
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts", "ZenMaruGothic-Black.ttf")
W, H, Z = 832, 1216, 2


def rays(c0, c1):
    bg = Image.new("RGB", (W*Z, H*Z), c0); d = ImageDraw.Draw(bg)
    for i in range(0, 36, 2):
        a, b = math.radians(i*10), math.radians(i*10+10); R = 3000*Z
        d.polygon([(W, H*.8), (W+math.cos(a)*R, H*.8+math.sin(a)*R), (W+math.cos(b)*R, H*.8+math.sin(b)*R)], fill=c1)
    return bg.resize((W, H), Image.LANCZOS)


if __name__ == "__main__":
    bg = rays((255, 236, 170), (255, 214, 110)); im = Image.open(sys.argv[1]).convert("RGB"); w, h = im.size
    b = im.crop([int(v*s) for v, s in zip(map(float, sys.argv[2].split(",")), (w, h, w, h))]); hh = 640
    b = b.resize((int(b.width*hh/b.height), hh), Image.LANCZOS)
    b = ImageEnhance.Brightness(ImageEnhance.Color(b).enhance(1.25)).enhance(float(os.environ.get("BRIGHT", "1.3")))
    b = ImageOps.expand(b, 12, (255, 255, 250)).convert("RGBA").rotate(-3, expand=True, resample=Image.BICUBIC)
    x, y = (W-b.width)//2, 190
    sh = Image.new("L", (W, H), 0); sh.paste(b.split()[3].point(lambda v: v//2), (x+12, y+14)); bg.paste((90, 60, 20), (0, 0), sh.filter(ImageFilter.GaussianBlur(10)))
    bg.paste(b, (x, y), b)
    ImageDraw.Draw(bg).text((W//2, 688), sys.argv[3], anchor="mm", font=ImageFont.truetype(FONT, 24), fill=(30, 20, 15), stroke_width=5, stroke_fill=(255, 255, 255))
    bg.save(sys.argv[4], quality=94); Image.new("L", (W, H), 110).save(sys.argv[4][:-4]+"_depth.png")
