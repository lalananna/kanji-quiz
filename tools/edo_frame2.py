"""edo_frame の版：絵を maxw×maxh に収めて見える範囲（縦225〜745）に置き、ラベルは絵の下に出す（ラベルが絵に重ならない）。
  python3 tools/edo_frame2.py in.jpg x0,y0,x1,y1(0〜1) ラベル out.jpg maxw maxh"""
import sys, os
sys.path.insert(0, "/home/claude/kanji-quiz/tools")
from edo_frame import rays, W, H, FONT
from PIL import Image, ImageEnhance, ImageOps, ImageDraw, ImageFilter, ImageFont
src, box, lab, out, maxw, maxh = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), int(sys.argv[6])
bg = rays((255, 236, 170), (255, 214, 110)); im = Image.open(src).convert("RGB"); w, h = im.size
b = im.crop([int(v*s) for v, s in zip(map(float, box.split(",")), (w, h, w, h))])
sc = min(maxw/b.width, maxh/b.height); b = b.resize((int(b.width*sc), int(b.height*sc)), Image.LANCZOS)
b = ImageOps.expand(b, 12, (255, 255, 250)).convert("RGBA").rotate(-2, expand=True, resample=Image.BICUBIC)
x, y = (W-b.width)//2, 225 + (480 - b.height)//2 if b.height < 480 else 225
sh = Image.new("L", (W, H), 0); sh.paste(b.split()[3].point(lambda v: v//2), (x+12, y+14)); bg.paste((90, 60, 20), (0, 0), sh.filter(ImageFilter.GaussianBlur(10)))
bg.paste(b, (x, y), b)
ImageDraw.Draw(bg).text((W//2, y+b.height+22), lab, anchor="mm", font=ImageFont.truetype(FONT, 22), fill=(30, 20, 15), stroke_width=5, stroke_fill=(255, 255, 255))
bg.save(out, quality=94); Image.new("L", (W, H), 110).save(out[:-4] + "_depth.png")
