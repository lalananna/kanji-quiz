"""絵を1枚ずつ大きく見るための画像を作る（縮小一覧で見落とさないため）。
  python3 tools/inspect_images.py <画像...>  →  /tmp/inspect/<名前>_top.jpg と _bottom.jpg
縦1216pxの絵を上下2つに分け、それぞれ元の大きさ（832×約700）で書き出す。
見るときに数えること：手の数・指の数・腕の数・目の数（人と魚）・脚の数、時代に合わない物、食べ物の形、文字。"""
import os, sys
from PIL import Image
os.makedirs("/tmp/inspect", exist_ok=True)
for f in sys.argv[1:]:
    im = Image.open(f); w, h = im.size; n = os.path.basename(f).rsplit(".", 1)[0]
    im.crop((0, 0, w, h * 6 // 10)).save(f"/tmp/inspect/{n}_top.jpg", quality=90)
    im.crop((0, h * 4 // 10, w, h)).save(f"/tmp/inspect/{n}_bottom.jpg", quality=90)
    print(f"/tmp/inspect/{n}_top.jpg", f"/tmp/inspect/{n}_bottom.jpg")
