"""#22「1か月で96枚」：墨絵風にした猫の絵を紙に貼り、96枚並べる（手前に大きく3枚）。 python3 tools/edo_cards22.py out.jpg 猫の絵.jpg:x,y,w,h ..."""
import os, sys
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from edo_frame import rays
out, *src = sys.argv[1:]
cats = []
for s in src:
    f, r = s.split(":"); im = cv2.imread(f); m = np.zeros(im.shape[:2], np.uint8); x, y, w, h = map(int, r.split(","))
    cv2.grabCut(im, m, (x, y, w, h), np.zeros((1, 65)), np.zeros((1, 65)), 6, cv2.GC_INIT_WITH_RECT)
    m = ((m == 1) | (m == 3)).astype(np.uint8); n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    m = (lab == 1 + st[1:, 4].argmax()).astype(np.uint8)*255
    g = cv2.bilateralFilter(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), 9, 40, 9).astype(np.float32)
    g = np.clip((g-50)/120, 0, 1)*255
    edge = cv2.morphologyEx(m, cv2.MORPH_GRADIENT, np.ones((7, 7), np.uint8)) > 0; g[edge] = 20
    paper = np.array([250, 242, 220], np.float32); a = cv2.GaussianBlur(m, (0, 0), 1)[..., None]/255.
    ink = np.array([45, 40, 45])+(paper-[45, 40, 45])*(g[..., None]/255); c = ink*a+paper*(1-a)
    x, y, w, h = cv2.boundingRect(m); p = Image.new("RGB", (500, 660), (250, 242, 220))
    t = Image.fromarray(c.astype(np.uint8)).crop((x, y, x+w, y+h)); k = min(430/w, 590/h); t = t.resize((int(w*k), int(h*k)), Image.LANCZOS)
    p.paste(t, ((500-t.width)//2, 630-t.height)); ImageDraw.Draw(p).rectangle([0, 0, 499, 659], outline=(120, 90, 50), width=10); cats.append(p)
bg = rays((255, 190, 170), (250, 150, 130)); rng = np.random.default_rng(3); n = 0
for r in range(8):
    for c in range(12):
        t = cats[(r*5+c) % len(cats)]; t = t.resize((64, 84), Image.LANCZOS).convert("RGBA").rotate(rng.uniform(-5, 5), expand=True, resample=Image.BICUBIC)
        x, y = 20+c*65, 196+r*86
        sh = Image.new("RGBA", bg.size, (0, 0, 0, 0)); sh.paste((60, 20, 20, 120), (x+3, y+4), t.split()[3]); bg.paste(sh, (0, 0), sh); bg.paste(t, (x, y), t); n += 1
assert n == 96
for i, (x, a) in enumerate([(95, 8), (470, -8), (280, 0)]):   # 手前に大きく3枚
    t = cats[i % len(cats)].resize((270, 356), Image.LANCZOS).convert("RGBA").rotate(a, expand=True, resample=Image.BICUBIC)
    sh = Image.new("L", bg.size, 0); sh.paste(t.split()[3].point(lambda v: v*2//3), (x+10, 330+14)); bg.paste((60, 20, 20), (0, 0), sh.filter(ImageFilter.GaussianBlur(9))); bg.paste(t, (x, 330), t)
bg.save(out, quality=95); Image.new("L", bg.size, 110).save(out[:-4]+"_depth.png")
