"""選んだ絵を edo/ai/epNNN/ に置く。必要なら一部を切り出して拡大する（顔や物を見える範囲に入れるため）。
  python3 tools/edo_pick.py <元.jpg> <出力フォルダ> <カット名> [x0 y0 幅]   （幅から縦横比 832:1216 で切り出す）
見える範囲（832×1216 の絵の中で）：横 106〜726、縦 215〜745（見出しと黄色い帯の間）。つかみの1行目は文字が縦 355〜640 に乗る。"""
import sys
from PIL import Image, ImageOps
src, out, name = sys.argv[1:4]
for a, b in ((".jpg", ".jpg"), ("_depth.png", "_depth.png")):
    im = Image.open(src[:-4] + a)
    if len(sys.argv) > 4:
        x, y, w = map(float, sys.argv[4:7]); h = w * 1216 / 832
        assert x >= 0 and y >= 0 and x + w <= im.width + 1 and y + h <= im.height + 160, (x + w, y + h)
        over = int(y + h) - im.height
        if over > 0:   # 下が少し足りないときは、地面を折り返してのばす（字幕の下になる所だけ）
            big = Image.new(im.mode, (im.width, im.height + over)); big.paste(im, (0, 0))
            big.paste(ImageOps.flip(im.crop((0, im.height - over, im.width, im.height))), (0, im.height)); im = big
        im = im.crop((int(x), int(y), int(x + w), int(y + h))).resize((832, 1216), Image.LANCZOS)
    im.save(f"{out}/{name}_0{b}", **({"quality": 94} if a == ".jpg" else {}))
