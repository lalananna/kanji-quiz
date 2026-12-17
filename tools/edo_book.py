"""本の写真（国立国会図書館・パブリックドメイン）を明るい放射の背景にのせる。 python3 tools/edo_book.py in.jpg out.jpg"""
import math, os, sys
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts", "ZenMaruGothic-Black.ttf")
W, H, Z = 832, 1216, 2
bg = Image.new("RGB", (W*Z, H*Z), (255, 236, 170)); d = ImageDraw.Draw(bg)
for i in range(0, 36, 2):
    a, b = math.radians(i*10), math.radians(i*10+10); R = 3000*Z
    d.polygon([(W, H*.8), (W+math.cos(a)*R, H*.8+math.sin(a)*R), (W+math.cos(b)*R, H*.8+math.sin(b)*R)], fill=(255, 214, 110))
bg = bg.resize((W, H), Image.LANCZOS)
im = Image.open(sys.argv[1]).convert("RGB"); w, h = im.size
x0, y0, x1, y1 = map(float, sys.argv[3].split(","))
b = im.crop((int(w*x0), int(h*y0), int(w*x1), int(h*y1))); hh = 660; b = b.resize((int(b.width*hh/b.height), hh), Image.LANCZOS)
b = ImageEnhance.Brightness(ImageEnhance.Contrast(b).enhance(1.15)).enhance(1.35).convert("RGBA").rotate(4, expand=True, resample=Image.BICUBIC)
x, y = (W-b.width)//2, 205
sh = Image.new("L", (W, H), 0); sh.paste(b.split()[3].point(lambda v: v//2), (x+12, y+14)); bg.paste((90, 60, 20), (0, 0), sh.filter(ImageFilter.GaussianBlur(10)))
bg.paste(b, (x, y), b)
ImageDraw.Draw(bg).text((290, 716), "国立国会図書館 所蔵", font=ImageFont.truetype(FONT, 22), fill=(30, 20, 15), stroke_width=4, stroke_fill=(255, 255, 255))
bg.save(sys.argv[2], quality=94); Image.new("L", (W, H), 110).save(sys.argv[2][:-4]+"_depth.png")
