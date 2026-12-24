"""絵を少し小さくして置き、まわりは同じ絵をぼかしてうめる（端の手や物が画面の外に切れるとき。edo_pad の折り返し・縦の筋が出ない版）。
  python3 tools/edo_fit.py <元.jpg> <出力フォルダ> <カット名> <倍率 例0.8> [左上x 左上y（出力の画素。負でもよい。省略時は中央）]
見える範囲は横 106〜726、縦 215〜745（edo_pick.py の説明と同じ）。"""
import sys
from PIL import Image, ImageEnhance, ImageFilter
src, out, name, s = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
W, H = 832, 1216
for a, b in ((".jpg", ".jpg"), ("_depth.png", "_depth.png")):
    im = Image.open(src[:-4] + a)
    bg = im.resize((int(W * 1.15), int(H * 1.15))).crop((int(W * .075), int(H * .075), int(W * .075) + W, int(H * .075) + H))
    if a == ".jpg":
        bg = ImageEnhance.Brightness(bg.filter(ImageFilter.GaussianBlur(18))).enhance(1.08)
    else:
        bg = Image.new(im.mode, (W, H), 60)
    fg = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    x, y = (int(sys.argv[5]), int(sys.argv[6])) if len(sys.argv) > 6 else ((W - fg.width) // 2, (H - fg.height) // 2)
    bg.paste(fg, (x, y))
    bg.save(f"{out}/{name}_0{b}", **({"quality": 94} if a == ".jpg" else {}))
