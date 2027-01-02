#!/usr/bin/env python3
"""サウンドノベル：物語に合った正しい日本語の小道具の絵を作る（2027-01-02）
  宿帳・破れた古い宿帳・千代の日記・曇った鏡の「かえして」・スマホに写った宿帳
  紙は手で作る（写真の文字化けを避ける）。筆文字は Yuji Syuku（OFL）。
  python3 tools/novel_props.py 筆文字のフォント 写真フォルダ 出力フォルダ"""
import glob, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BRUSH, IMG, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)
W, H = 2200, 1240
rng = np.random.default_rng(3)
F = lambda s: ImageFont.truetype(BRUSH, s)


def paper(w, h, tone=(226, 214, 186), age=0.0):
    a = np.ones((h, w, 3), np.float32) * np.array(tone, np.float32)
    a += rng.normal(0, 6, (h, w, 1))                                             # 紙のざらつき
    fib = Image.fromarray(np.clip(rng.normal(128, 40, (h // 8, w // 8)), 0, 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    a += (np.asarray(fib, np.float32)[..., None] - 128) * 0.12                 # 繊維のむら
    if age:
        yy, xx = np.mgrid[0:h, 0:w]
        r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
        a *= (1 - age * np.clip(r - 0.5, 0, 1))[..., None]                       # 古びた縁
        a[..., 2] *= 1 - age * 0.25
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def vtext(d, x, y, s, size, fill=(25, 22, 20), gap=1.08):
    """縦書き（右から左へ列を置く呼び出し側で x を決める）"""
    f = F(size)
    for ch in s:
        if ch in "　 ":
            y += size * 0.6; continue
        w = d.textlength(ch, font=f)
        if ch in "、。":                                   # 縦書きの句読点は右上に寄せる
            d.text((x - w / 2 + size * 0.42, y - size * 0.45), ch, font=f, fill=fill)
        else:
            d.text((x - w / 2, y), ch, font=f, fill=fill)
        y += size * gap
    return y


def ledger(rows, tone, age, smear_row=None, header="宿泊者名簿", red=None, torn=False):
    im = paper(W, H, tone, age); d = ImageDraw.Draw(im)
    # 罫線（縦）
    x0, cw = W - 170, 250
    d.line((W - 120, 70, W - 120, H - 70), fill=(150, 60, 50), width=3)
    vtext(d, W - 75, 110, header, 56, fill=(120, 40, 35))
    for k in range(len(rows) + 2):
        x = x0 - k * cw
        d.line((x, 70, x, H - 70), fill=(170, 150, 120), width=2)
    for k, (date, name, addr) in enumerate(rows):
        cx = x0 - k * cw - cw / 2
        vtext(d, cx + 62, 110, date, 40)
        vtext(d, cx - 10, 330, name, 96)
        vtext(d, cx - 88, 110, addr, 38)
    if smear_row is not None:                                                      # 水ににじんだ行
        cx = x0 - smear_row * cw - cw / 2
        box = (int(cx - 125), 90, int(cx + 125), H - 80)
        part = im.crop(box).filter(ImageFilter.GaussianBlur(14))
        a = np.asarray(part, np.float32)
        im.paste(Image.fromarray(a.astype(np.uint8)), box)
        blot = Image.new("L", im.size, 0); bd = ImageDraw.Draw(blot)
        for _ in range(9):
            r = rng.uniform(40, 110); px = cx + rng.uniform(-60, 60); py = rng.uniform(250, H - 250)
            bd.ellipse((px - r, py - r * 1.4, px + r, py + r * 1.4), fill=int(rng.uniform(70, 140)))
        blot = blot.filter(ImageFilter.GaussianBlur(30))
        im = Image.composite(Image.new("RGB", im.size, (60, 55, 62)), im, blot)
        d = ImageDraw.Draw(im)
    if red:
        x, s = red
        vtext(d, x, 240, s, 120, fill=(170, 20, 20))
    if torn:                                                                       # 破れた紙
        mask = Image.new("L", im.size, 255); md = ImageDraw.Draw(mask)
        pts = [(0, 0)] + [(int(W * 0.42 + rng.uniform(-40, 40)), int(y)) for y in np.linspace(0, H, 24)] + [(0, H)]
        md.polygon(pts, fill=0)
        bg = Image.new("RGB", im.size, (12, 10, 10))
        im = Image.composite(im, bg, mask.filter(ImageFilter.GaussianBlur(2)))
    return im


# 1. 今の宿帳（にじんだ行あり）
cur = [("令和九年九月十三日", "加納　美咲", "東京都"), ("令和九年九月十四日", "", ""), ("令和九年九月十四日", "高野　悠", "神奈川県")]
cur_smear = [("令和九年九月十三日", "加納　美咲", "東京都"), ("令和九年九月十四日", "加納　千代", "汐見島"), ("令和九年九月十四日", "高野　悠", "神奈川県")]
ledger(cur_smear, (228, 218, 192), 0.25, smear_row=1).save(f"{OUT}/yadocho.jpg", quality=92)
# 2. 二十年前の破れた宿帳
ledger([("平成十九年九月十四日", "高野　和也", "神奈川県")], (214, 196, 150), 0.6, header="宿泊者名簿", torn=True).save(f"{OUT}/torn.jpg", quality=92)
# 3. スマホの写真（にじんだまま／読めるように＋赤い字）
def phone(inner):
    bg = Image.new("RGB", (W, H), (6, 6, 8)); d = ImageDraw.Draw(bg)
    pw, ph = 620, 1160; x0, y0 = (W - pw) // 2, 40
    d.rounded_rectangle((x0, y0, x0 + pw, y0 + ph), radius=70, fill=(20, 20, 22), outline=(60, 60, 66), width=6)
    sc = inner.resize((pw - 40, int((pw - 40) * inner.height / inner.width)))
    sc = sc.rotate(90, expand=True).resize((pw - 40, ph - 120))
    bg.paste(sc, (x0 + 20, y0 + 60))
    return bg
phone(ledger(cur_smear, (228, 218, 192), 0.25, smear_row=1)).save(f"{OUT}/photo1.jpg", quality=92)
phone(ledger([cur[0], ("令和九年九月十四日", "加納　千代", "汐見島"), cur[2]], (228, 218, 192), 0.25,
             red=(W - 170 - 3 * 250 - 125, "つぎは、だれ？"))).save(f"{OUT}/photo2.jpg", quality=92)
# 4. 千代の日記
im = paper(W, H, (232, 224, 204), 0.35); d = ImageDraw.Draw(im)
for k in range(14):
    x = W - 200 - k * 130
    d.line((x, 90, x, H - 90), fill=(160, 170, 190), width=2)
lines = ["平成十九年　九月十四日　台風", "ご主人が、金庫から", "お客様のお金を持ち出して", "いるのを、見てしまった。", "二階のお客様の高野さんにも", "相談した。あしたの船が出たら、",
         "二人で警察へ行く。", "", "美咲に、会いたい。"]
for k, s in enumerate(lines):
    vtext(d, W - 265 - k * 130, 120, s, 74, fill=(35, 30, 40), gap=1.02)
im.save(f"{OUT}/diary.jpg", quality=92)
# 5. 曇った鏡に「かえして」
base = Image.open(sorted(glob.glob(os.path.join(IMG, "*_1846980.jpg")))[0]).convert("RGB").resize((W, H))
a = np.asarray(base, np.float32) * 0.45
fog = np.asarray(Image.fromarray(np.clip(rng.normal(150, 25, (H // 6, W // 6)), 0, 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32)
a = a * 0.45 + fog[..., None] * 0.55                                              # 湯気のくもり
im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
def finger(im, words, size):
    m = Image.new("L", im.size, 0); md = ImageDraw.Draw(m)
    for (x, y, s, sz) in words:
        vtext(md, x, y, s, sz, fill=255)
    drip = np.asarray(m, np.float32)
    for _ in range(2):                                                             # 垂れ
        drip = np.maximum(drip, np.roll(drip, 10, axis=0) * 0.6)
    m = Image.fromarray(drip.astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
    clear = Image.fromarray(np.clip(np.asarray(base, np.float32) * 0.35, 0, 255).astype(np.uint8))
    return Image.composite(clear, im, m)
finger(im, [(W / 2, 120, "かえして", 230)], 230).save(f"{OUT}/fogtext.jpg", quality=92)
words = [(W / 2, 120, "かえして", 230)] + [(rng.uniform(200, W - 200), rng.uniform(40, 500), "かえして", int(rng.uniform(90, 170))) for _ in range(12)]
finger(im, words, 0).save(f"{OUT}/fogtext2.jpg", quality=92)
print("小道具を作った", sorted(os.listdir(OUT)))
