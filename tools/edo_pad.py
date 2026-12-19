"""端の手などが画面の外に切れるとき、まわりに余白を足し、絵全体を少し小さくして置く。
  python3 tools/edo_pad.py <元.jpg> <出力フォルダ> <カット名> <横に足す画素>   （見える範囲は edo_pick.py の説明と同じ）"""
import sys
import cv2
src, out, name, p = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
for a in (".jpg", "_depth.png"):
    im = cv2.imread(src[:-4] + a, cv2.IMREAD_UNCHANGED)
    q = round(p * im.shape[0] / im.shape[1])
    im = cv2.copyMakeBorder(im, q, q, 0, 0, cv2.BORDER_REPLICATE)   # 上下を折り返すと頭や手が二重に写るので、端の色をのばす
    im = cv2.copyMakeBorder(im, 0, 0, p, p, cv2.BORDER_REFLECT)
    cv2.imwrite(f"{out}/{name}_0{a}", cv2.resize(im, (832, 1216), interpolation=cv2.INTER_AREA))
