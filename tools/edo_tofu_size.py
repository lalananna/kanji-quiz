# 江戸の豆腐1丁（21×18×6cm）と今の1丁（約11×8×5cm＝めやす）を同じ縮尺で描く。  python3 tools/edo_tofu_size.py out.jpg [quarter]（quarter は4分の1の図）
import math, os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont
FONT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts", "ZenMaruGothic-Black.ttf")
S = 3; W, H = 832 * S, 1216 * S
im = Image.new("RGB", (W, H), (255, 236, 170)); d = ImageDraw.Draw(im)
for i in range(0, 36, 2):
    a, b = math.radians(i * 10), math.radians(i * 10 + 10); R = 3000 * S
    d.polygon([(W/2, H*.38), (W/2 + math.cos(a)*R, H*.38 + math.sin(a)*R), (W/2 + math.cos(b)*R, H*.38 + math.sin(b)*R)], fill=(255, 214, 110))
C, N = math.cos(math.radians(28)), math.sin(math.radians(28))
def tofu(cx, top, w, dp, h, u):
    p2 = (cx, top); p0 = (cx + (dp - w) * C * u * -1 * -1, top + (w + dp) * N * u)
    p1 = (p0[0] + w*C*u, p0[1] - w*N*u); p3 = (p0[0] - dp*C*u, p0[1] - dp*N*u); p2 = (p1[0] - dp*C*u, p1[1] - dp*N*u)
    dn = lambda p: (p[0], p[1] + h*u)
    sh = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sh).polygon([(x + 10*S, y + 14*S) for x, y in (dn(p0), dn(p1), dn(p2), dn(p3))], fill=110)
    im.paste((150, 100, 30), (0, 0), sh.filter(ImageFilter.GaussianBlur(10*S)))
    for poly, col in (([p0, p1, p2, p3], (255, 255, 252)), ([p0, p1, dn(p1), dn(p0)], (240, 236, 226)), ([p0, p3, dn(p3), dn(p0)], (222, 216, 204))):
        d.polygon(poly, fill=col); d.line(poly + [poly[0], poly[1]], fill=(60, 45, 30), width=5*S, joint="curve")
    return p0, p1, p2, p3, dn
def txt(x, y, s, sz, col=(30, 20, 15)):
    f = ImageFont.truetype(FONT, sz*S); w = d.textlength(s, font=f)
    d.text((x - w/2, y - sz*S*.72), s, font=f, fill=col, stroke_width=5*S, stroke_fill=(255, 255, 255))
RED = (225, 30, 40); u = 13 * S
if len(sys.argv) > 2:   # 4分の1の図：4つに切って、手前の1つを離す（奥から描く）
    u = 12.5 * S; w, dp = 10.5, 9
    ax, bx = (C*u, -N*u), (-C*u, -N*u)   # 21cm 方向・18cm 方向
    ox, oy = 440*S, 590*S               # 離す1つの手前の角
    def piece(i, j, gap):   # 手前角の位置から上の頂点の高さを求めて描く
        x = ox + i*(w+.5)*ax[0] + j*(dp+.5)*bx[0]; y = oy + i*(w+.5)*ax[1] + j*(dp+.5)*bx[1] - gap
        return tofu(x, y - (w + dp)*N*u, w, dp, 6, u)
    for i, j, g in ((1, 1, 60*S), (1, 0, 60*S), (0, 1, 60*S)):
        piece(i, j, g)
    q = piece(0, 0, -22*S)
    txt(q[0][0], (q[0][1] + q[2][1])/2, "4分の1", 50, RED)
    txt(235*S, 690*S, "13文ほど", 52, RED)
else:
    p0, p1, p2, p3, dn = tofu(416*S, 212*S, 21, 18, 6, u)
    txt((dn(p0)[0] + dn(p1)[0])/2 + 34*S, (dn(p0)[1] + dn(p1)[1])/2 + 30*S, "21cm", 46, RED)
    txt((dn(p0)[0] + dn(p3)[0])/2 - 34*S, (dn(p0)[1] + dn(p3)[1])/2 + 30*S, "18cm", 46, RED)
    txt(p0[0] + 62*S, p0[1] + 22*S, "6cm", 36, RED)
    txt((p0[0] + p2[0])/2, (p0[1] + p2[1])/2, "江戸の1丁", 58)
    q0, q1, q2, q3, dq = tofu(300*S, 540*S, 11, 8, 5, u)
    txt(545*S, 612*S, "今の1丁", 46); txt(545*S, 658*S, "（めやす）", 28)
im = im.resize((832, 1216), Image.LANCZOS); im.save(sys.argv[1], quality=94)
Image.new("L", (832, 1216), 110).save(sys.argv[1][:-4] + "_depth.png")
