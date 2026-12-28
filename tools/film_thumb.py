#!/usr/bin/env python3
"""映画のポスター風サムネイル（1280x720）を本編の1コマから作る。
使い方: python3 tools/film_thumb.py film.mp4 秒 "題名" "副題" out.jpg"""
import os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = lambda w, s: ImageFont.truetype(os.path.join(ROOT, "fonts", f"ShipporiMincho-{w}.ttf"), s)
mp4, t, title, sub, out = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]
fr = os.path.join(tempfile.mkdtemp(), "f.png")
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", t, "-i", mp4, "-frames:v", "1", fr], check=True)
im = Image.open(fr).convert("RGB")
W, H = im.size
b = round(H * 138 / 1080)
im = im.crop((0, b, W, H - b))                           # 黒帯を外す
im = im.resize((1280, int(1280 * im.height / im.width)))
bg = im.resize((1280, 720)) if im.height < 720 else im.crop((0, (im.height - 720) // 2, 1280, (im.height - 720) // 2 + 720))
bg = ImageEnhance.Contrast(bg).enhance(1.12)
bg = ImageEnhance.Brightness(bg).enhance(0.92)
lay = Image.new("RGBA", (1280, 720), (0, 0, 0, 0))
d = ImageDraw.Draw(lay)
for y in range(720):                                     # 下に向かって暗く（文字を立たせる）
    a = int(210 * max(0, (y - 250) / 470) ** 1.2)
    d.line([(0, y), (1280, y)], fill=(0, 0, 0, a))
img = bg.convert("RGBA")
img.alpha_composite(lay)
d = ImageDraw.Draw(img)
def text(xy, s, f, fill, sw):
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((xy[0] + 3, xy[1] + 5), s, font=f, fill=(0, 0, 0, 220), anchor="mm", stroke_width=sw, stroke_fill=(0, 0, 0, 220))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
    ImageDraw.Draw(img).text(xy, s, font=f, fill=fill, anchor="mm", stroke_width=sw, stroke_fill=(20, 12, 6))
size = 150
while F("SemiBold", size).getlength(title) > 1180:
    size -= 6
text((640, 470), title, F("SemiBold", size), (255, 255, 255), 4)
text((640, 600), sub, F("SemiBold", 58), (244, 205, 120), 3)
d = ImageDraw.Draw(img)
d.text((640, 60), "本 当 に あ っ た 物 語", font=F("Medium", 34), fill=(235, 225, 205), anchor="mm")
img.convert("RGB").save(out, quality=92)
print("thumb", out)
