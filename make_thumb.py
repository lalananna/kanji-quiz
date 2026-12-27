"""「江戸の常識」のサムネを作る。

  python3 make_thumb.py short edo/ep001.json out.jpg      … ショート用 1080x1920（4:5 で切られても文字が残る配置）
  python3 make_thumb.py long  edo/week01.json out.jpg     … 横長用 1280x720

参考にした型（2026-12 調査：ガチ江戸時代・雑学道場の人気上位）
- 絵は1枚・寄りのアップ（料理なら湯気・炎・照り、人なら表情）。明るく色が濃い。
- 文字は「小さい問い1行」＋「特大のキーワード2〜6字」。赤・黄＋太い黒フチ＋白の外フチ。
- 毎回同じ位置にシリーズ名（看板）。数字（○選・#N）。
- ショートは真ん中（4:5 の範囲）に文字。下の 1/6 はボタンに隠れるので何も置かない。
"""
import json
import os
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import make_video_puyomi as V
from make_edo3 import grade

ROOT = os.path.dirname(os.path.abspath(__file__))
F, MARU_K = V.F, V.MARU_K
RED = (230, 30, 35)
YEL = (255, 222, 0)
WHITE = (255, 255, 255)


def hero(path, w, h, focus=(0.5, 0.45), zoom=1.08):
    im = cv2.cvtColor(cv2.imread(os.path.join(ROOT, path)), cv2.COLOR_BGR2RGB)
    im = grade(im)
    hsv = cv2.cvtColor(im, cv2.COLOR_RGB2HSV).astype(np.float32)
    hsv[..., 1] = np.clip(hsv[..., 1] * 1.1, 0, 255)
    im = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)
    s = max(w / im.shape[1], h / im.shape[0]) * zoom
    im = cv2.resize(im, (int(im.shape[1] * s), int(im.shape[0] * s)), interpolation=cv2.INTER_LANCZOS4)
    x = int((im.shape[1] - w) * focus[0])
    y = int((im.shape[0] - h) * focus[1])
    return Image.fromarray(im[y:y + h, x:x + w])


def big_text(base, xy_center, lines, sizes, colors, maxw, stroke=None):
    """太い黒フチ＋白い外フチの特大文字（行ごとに大きさ・色）"""
    W, H = base.size
    lay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    cx, y = xy_center
    for s, size, col in zip(lines, sizes, colors):
        f = F(MARU_K, size)
        while d.textlength(s, font=f) > maxw and size > 40:
            size -= 6
            f = F(MARU_K, size)
        w = d.textlength(s, font=f)
        sw = stroke or max(8, size // 9)
        d.text((cx - w / 2, y), s, font=f, fill=WHITE, stroke_width=sw + max(6, size // 16), stroke_fill=WHITE)
        d.text((cx - w / 2, y), s, font=f, fill=col, stroke_width=sw, stroke_fill=(0, 0, 0))
        y += int(size * 1.12)
    sh = lay.split()[3].filter(ImageFilter.GaussianBlur(10))
    shadow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    shadow.putalpha(sh.point(lambda v: int(v * 0.5)))
    base.paste((0, 0, 0), (6, 10), shadow)
    base.paste(lay, (0, 0), lay)
    return y


def badge(d, x, y, text, size, fill=RED, color=WHITE, pad=18):
    f = F(MARU_K, size)
    w = d.textlength(text, font=f)
    d.rounded_rectangle([x, y, x + w + pad * 2, y + size + pad * 1.2], radius=14, fill=fill)
    d.text((x + pad, y + pad * 0.5), text, font=f, fill=color)
    return x + w + pad * 2


def cover_short(ep, out):
    no = f"ep{ep['no']:03d}"
    th = ep.get("thumb", {})
    shot = th.get("shot") or ep["lines"][0]["shots"][0]
    f = ep.get("pick", {}).get(shot, shot + "_0")
    W, H = 1080, 1920
    im = hero(f"{ep.get('ai_dir', 'edo/ai/' + no)}/{f}.jpg", W, H, tuple(th.get("focus", (0.5, 0.45))), th.get("zoom", 1.08)).convert("RGB")
    d = ImageDraw.Draw(im)
    # 看板（4:5 の範囲の上端より下に置く）
    x = badge(d, 60, 300, ep.get("series", "江戸の常識"), 58)
    badge(d, x + 12, 300, f"#{ep['no']}", 58, fill=(20, 20, 20))
    q = th.get("question") or ep.get("topline", "")
    big_text(im, (W // 2, 470), [q], [70], [YEL], 980)
    words = th.get("words") or ep["punch"]
    big_text(im, (W // 2, 620), words, [210, 190], [WHITE, RED], 1000)
    im.save(out, quality=92)
    return out


def cover_long(wk, out):
    """横長：右に絵、左に特大2行。wk = {"title":[..], "sub": "..", "img": "edo/ai/..jpg", "count": "7選"}"""
    W, H = 1280, 720
    im = hero(wk["img"], W, H, tuple(wk.get("focus", (0.6, 0.45))), wk.get("zoom", 1.05)).convert("RGB")
    d = ImageDraw.Draw(im)
    x = badge(d, 34, 30, wk.get("series", "江戸の常識"), 40)
    if wk.get("count"):
        badge(d, x + 10, 30, wk["count"], 40, fill=(20, 20, 20))
    big_text(im, (400, 150), wk["title"], [150, 130], [WHITE, YEL], 740)
    if wk.get("sub"):
        big_text(im, (400, 500), [wk["sub"]], [56], [YEL], 740)
    im.save(out, quality=92)
    return out


if __name__ == "__main__":
    kind, src, out = sys.argv[1:4]
    data = json.load(open(src, encoding="utf-8"))
    print(cover_short(data, out) if kind == "short" else cover_long(data, out))
