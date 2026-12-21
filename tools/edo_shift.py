"""絵を拡大・移動して置き直す（顔やつかみの位置合わせ）。足りないまわりは折り返しで埋める（折り返しに顔が写らないか必ず見る）。
  python3 tools/edo_shift.py <元.jpg> <出力フォルダ> <カット名> <左上x> <左上y> <切り出す幅>   （左上は負でもよい）"""
import sys
import cv2
src, out, name = sys.argv[1:4]; x, y, w = map(int, sys.argv[4:7]); h = round(w * 1216 / 832)
for a in (".jpg", "_depth.png"):
    im = cv2.imread(src[:-4] + a, cv2.IMREAD_UNCHANGED); H, W = im.shape[:2]
    l, t, r, b = max(0, -x), max(0, -y), max(0, x + w - W), max(0, y + h - H)
    im = cv2.copyMakeBorder(im, t, b, l, r, cv2.BORDER_REFLECT_101)[y + t:y + t + h, x + l:x + l + w]
    cv2.imwrite(f"{out}/{name}_0{a}", cv2.resize(im, (832, 1216), interpolation=cv2.INTER_LANCZOS4), [cv2.IMWRITE_JPEG_QUALITY, 94] if a == ".jpg" else [])
