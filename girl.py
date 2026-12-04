"""オリジナルのアニメ立ち絵風キャラクター（プログラムで描画）。
draw(t, expr="normal", mouth=0.0, talking=False) → RGBA（幅 W0 × 高さ H0）
表情: normal / smile / surprise / pout / sad / wink / closed / doya
"""
import math
from PIL import ImageChops
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFilter

W0, H0 = 1000, 1500          # キャラ画像の大きさ（腰から上）
SS = 2                       # 2倍で描いて縮小（線をなめらかに）
NECK = (500, 690)            # 首の付け根（頭を傾ける中心）

# ---- 色 ----
LINE = (88, 60, 54)
SKIN, SKIN_S, SKIN_L = (255, 238, 228), (244, 206, 192), (212, 156, 140)
HAIR, HAIR_S, HAIR_D, HAIR_H, HAIR_L = (104, 76, 66), (82, 58, 52), (58, 40, 38), (168, 128, 112), (64, 44, 40)
EYE_T, EYE_M, EYE_B, EYE_D = (96, 88, 108), (140, 134, 156), (206, 204, 220), (46, 40, 54)
BLUSH = (255, 150, 150)
SKY, SKY_D = (150, 200, 240), (100, 150, 210)
WHITE, CLOTH_S = (255, 255, 255), (226, 222, 240)
NAVY, NAVY_L = (70, 74, 140), (100, 106, 180)
PINK, PINK_D = (255, 140, 180), (220, 90, 140)
GOLD = (255, 214, 110)


def P(pts):
    return [(x * SS, y * SS) for x, y in pts]


def spline(pts, closed=True, n=10):
    """Catmull-Rom でなめらかな線にする"""
    out = []
    m = len(pts)
    rng = range(m) if closed else range(m - 1)
    for i in rng:
        p0 = pts[(i - 1) % m] if closed or i > 0 else pts[0]
        p1, p2 = pts[i], pts[(i + 1) % m]
        p3 = pts[(i + 2) % m] if closed or i + 2 < m else pts[-1]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 +
                                    (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in range(2)))
    if not closed:
        out.append(pts[-1])
    return out


def shape(d, pts, fill, line=LINE, w=2.4, closed=True, n=10):
    sp = P(spline(pts, closed, n))
    if fill is not None:
        d.polygon(sp, fill=fill)
    if line is not None:
        d.line(sp + ([sp[0]] if closed else []), fill=line, width=int(w * SS), joint="curve")


def stroke(d, pts, col=LINE, w=3.0, n=10):
    d.line(P(spline(pts, False, n)), fill=col, width=int(w * SS), joint="curve")


def ell(d, cx, cy, rx, ry, fill, line=None, w=2.5):
    d.ellipse([(cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS], fill=fill,
              outline=line, width=int(w * SS) if line else 0)


def layer():
    return Image.new("RGBA", (W0 * SS, H0 * SS), (0, 0, 0, 0))


def down(im):
    return im.resize((W0, H0), Image.LANCZOS)


def clip_to(im, mask_im):
    a = im.split()[3]
    from PIL import ImageChops
    im.putalpha(ImageChops.multiply(a, mask_im.split()[3]))
    return im


# ============ 体 ============
@lru_cache(None)
def body_layer():
    im = layer()
    d = ImageDraw.Draw(im)
    # 首・肩（オフショルダーで鎖骨が見える）
    neck = [(470, 600), (530, 600), (534, 700), (590, 730), (660, 752), (712, 786), (726, 860), (274, 860),
            (288, 786), (340, 752), (410, 730), (466, 700)]
    shape(d, neck, SKIN, n=8)
    shape(d, [(468, 640), (532, 640), (534, 690), (500, 708), (466, 690)], SKIN_S, None)
    for sx in (-1, 1):   # 鎖骨
        stroke(d, [(500 + sx * 30, 760), (500 + sx * 90, 748), (500 + sx * 150, 752)], SKIN_L, 2.2)
    # ブラウス（白・フリル）
    blouse = [(262, 852), (340, 840), (420, 846), (500, 852), (580, 846), (660, 840), (738, 852), (742, 1000),
              (700, 1200), (716, 1500), (284, 1500), (300, 1200), (258, 1000)]
    shape(d, blouse, WHITE, n=8)
    # 胸元のフリル
    fr = []
    for i in range(18):
        x = 262 + i * 27
        y = 852 + (abs(500 - x) / 300) ** 2 * -14
        fr += [(x, y), (x + 13.5, y + 16)]
    stroke(d, fr, CLOTH_S, 3, n=2)
    stroke(d, [(262, 860), (500, 856), (738, 860)], LINE, 2.2)
    # ふんわり袖（肩の下）
    for sx in (-1, 1):
        # 腕（肌）と袖
        shape(d, [(500 + sx * 236, 1000), (500 + sx * 280, 1010), (500 + sx * 262, 1500), (500 + sx * 214, 1500)], SKIN, n=6)
        stroke(d, [(500 + sx * 244, 1080), (500 + sx * 236, 1300)], SKIN_S, 6)
        sl = [(500 + sx * 222, 848), (500 + sx * 262, 850), (500 + sx * 292, 900), (500 + sx * 296, 1000),
              (500 + sx * 276, 1040), (500 + sx * 228, 1030), (500 + sx * 218, 940)]
        shape(d, sl, WHITE, n=8)
        for k in range(3):
            stroke(d, [(500 + sx * (236 + k * 16), 880), (500 + sx * (240 + k * 16), 1010)], CLOTH_S, 2.2)
        stroke(d, [(500 + sx * 228, 1026), (500 + sx * 280, 1034)], SKY_D, 3.5)
    # 服のしわ・かげ
    for x0, x1 in ((400, 380), (600, 620), (470, 455), (535, 550)):
        stroke(d, [(x0, 900), ((x0 + x1) / 2, 1150), (x1, 1450)], CLOTH_S, 3)
    # 胸元の小さなリボン（水色）
    for sx in (-1, 1):
        shape(d, [(500, 880), (500 + sx * 42, 858), (500 + sx * 48, 896), (500 + sx * 30, 906)], SKY)
        stroke(d, [(500 + sx * 6, 888), (500 + sx * 26, 950)], SKY_D, 3)
    ell(d, 500, 882, 10, 10, SKY_D, LINE, 2)
    # ネックレス
    d.arc([440 * SS, 690 * SS, 560 * SS, 800 * SS], 20, 160, fill=(210, 200, 190), width=2 * SS)
    ell(d, 500, 800, 5, 6, SKY, LINE, 1.5)
    return down(im)


def star(d, cx, cy, r, col, line=LINE):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append(((cx + math.cos(a) * rr) * SS, (cy + math.sin(a) * rr) * SS))
    d.polygon(pts, fill=col, outline=line)


# ============ 頭（後ろ髪・顔・前髪） ============
@lru_cache(None)
def hair_back_layer():
    im = layer()
    d = ImageDraw.Draw(im)
    back = [(500, 150), (680, 205), (765, 380), (790, 620), (820, 900), (850, 1180), (870, 1330), (820, 1300),
            (790, 1360), (740, 1250), (700, 1060), (640, 900), (500, 860), (360, 900), (300, 1060), (260, 1250),
            (210, 1360), (180, 1300), (130, 1330), (150, 1180), (180, 900), (210, 620), (235, 380), (320, 205)]
    shape(d, back, HAIR_S, n=12)
    # 毛の流れ（細い線をたくさん）
    import random
    r = random.Random(3)
    for sx in (-1, 1):
        for k in range(14):
            x0 = 500 + sx * r.uniform(150, 270)
            x1 = 500 + sx * r.uniform(190, 340)
            y1 = r.uniform(1050, 1320)
            col = HAIR_D if k % 3 else HAIR
            stroke(d, [(x0, r.uniform(400, 600)), ((x0 + x1) / 2 + sx * r.uniform(-10, 20), (y1 + 600) / 2), (x1, y1)], col, r.uniform(1.4, 2.6))
    return down(im)


@lru_cache(None)
def soft_shadow():
    """あごの下・髪の内側のやわらかい影"""
    sh = Image.new("RGBA", (W0, H0), (0, 0, 0, 0))
    d = ImageDraw.Draw(sh)
    d.ellipse([450, 650, 550, 715], fill=SKIN_L + (70,))
    return sh.filter(ImageFilter.GaussianBlur(18))


@lru_cache(None)
def face_layer():
    im = layer()
    d = ImageDraw.Draw(im)
    # 耳
    for sx in (-1, 1):
        shape(d, [(500 + sx * 165, 440), (500 + sx * 192, 455), (500 + sx * 190, 510), (500 + sx * 160, 525)], SKIN)
    # 顔の輪郭
    face = [(500, 250), (618, 280), (668, 380), (664, 480), (634, 568), (570, 636), (500, 672), (430, 636),
            (366, 568), (336, 480), (332, 380), (382, 280)]
    shape(d, face, SKIN, n=12)
    return down(im)


def qcurve(a, b, bulge, n=8):
    """a→b を、外側に bulge だけふくらませた曲線で結ぶ"""
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1
    cx, cy = mx - dy / L * bulge, my + dx / L * bulge
    return [((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * cx + t * t * b[0],
             (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * cy + t * t * b[1]) for t in [k / n for k in range(n + 1)]]


def poly(d, pts, fill, line=LINE, w=3.2):
    pp = P(pts)
    d.polygon(pp, fill=fill)
    if line:
        d.line(pp + [pp[0]], fill=line, width=int(w * SS), joint="curve")


def strand(d, root, tip, wr, col=None, bend=0.0):
    """根元 root から先 tip へ細くなる髪の束"""
    col = col or HAIR
    (x0, y0), (x1, y1) = root, tip
    mx, my = (x0 + x1) / 2 + bend, (y0 + y1) / 2
    left = [(x0 - wr, y0), (mx - wr * 0.7 + bend * 0.2, my), (x1, y1)]
    right = [(x1, y1), (mx + wr * 0.7 + bend * 0.2, my), (x0 + wr, y0)]
    pts = spline(left, False, 8) + spline(right, False, 8)
    d.polygon(P(pts), fill=col)
    d.line(P(spline(left, False, 8)), fill=LINE, width=int(2 * SS))
    d.line(P(spline(right, False, 8)), fill=LINE, width=int(2 * SS))


@lru_cache(None)
def bangs_layer():
    im = layer()
    d = ImageDraw.Draw(im)
    dome = [(305, 470), (300, 340), (345, 245), (420, 185), (500, 165), (580, 185), (655, 245), (700, 340), (695, 470),
            (640, 380), (500, 345), (360, 380)]
    shape(d, dome, HAIR, n=12)
    # シースルー前髪：細い束を少しずつ重ねる（すき間からおでこが見える）
    bangs = [((340, 300), (322, 470), 26, -6), ((372, 290), (366, 446), 24, -4), ((404, 282), (398, 470), 22, -2),
             ((436, 278), (432, 432), 20, 2), ((466, 276), (458, 462), 22, 0), ((498, 274), (500, 430), 20, 2),
             ((530, 276), (540, 466), 22, 4), ((562, 278), (570, 436), 20, 4), ((594, 282), (604, 470), 22, 6),
             ((626, 290), (636, 444), 24, 6), ((660, 300), (680, 470), 26, 8)]
    for root, tip, wr, bend in bangs:
        strand(d, root, tip, wr, HAIR, bend)
    for root, tip, wr, bend in bangs[::2]:   # 束の中の細い線
        stroke(d, [(root[0], root[1] + 30), ((root[0] + tip[0]) / 2 + bend, (root[1] + tip[1]) / 2), (tip[0], tip[1] - 30)], HAIR_D, 1.6)
    # ツヤ（やわらかい光の帯）
    hl = Image.new("RGBA", im.size, (0, 0, 0, 0))
    hd = ImageDraw.Draw(hl)
    hd.arc([350 * SS, 200 * SS, 650 * SS, 400 * SS], 215, 325, fill=HAIR_H + (150,), width=int(16 * SS))
    im.alpha_composite(hl.filter(ImageFilter.GaussianBlur(4 * SS)))
    # 顔の横に垂れる髪（細い束を重ねる）
    for sx in (-1, 1):
        strand(d, (500 + sx * 175, 320), (500 + sx * 205, 860), 30, HAIR, sx * 26)
        strand(d, (500 + sx * 168, 360), (500 + sx * 180, 720), 18, HAIR, sx * 14)
        strand(d, (500 + sx * 190, 330), (500 + sx * 245, 940), 26, HAIR_S, sx * 34)
    # 細いアホ毛
    stroke(d, [(498, 170), (512, 120), (548, 98)], LINE, 3.4)
    stroke(d, [(498, 170), (512, 120), (548, 98)], HAIR, 1.6)
    # 水色の花の髪かざり（右耳の上）
    fx, fy = 676, 330
    for i in range(5):
        a_ = i * 2 * math.pi / 5 - math.pi / 2
        ell(d, fx + math.cos(a_) * 20, fy + math.sin(a_) * 20, 16, 16, SKY, LINE, 1.6)
    ell(d, fx, fy, 8, 8, (255, 245, 210), LINE, 1.4)
    stroke(d, [(fx + 22, fy + 18), (fx + 34, fy + 70)], SKY_D, 2.4)
    stroke(d, [(fx + 12, fy + 22), (fx + 18, fy + 80)], WHITE, 2.4)
    return down(im)


# ============ 目・口・眉（表情） ============
def eye(d, cx, cy, state, side):
    """state: open / half / closed / smile / wide / wink_closed。side=-1 左目, +1 右目（外側の向き）"""
    w, h = 54, 62
    X = lambda u: cx + side * u      # u>0 が目じり側

    if state in ("closed", "wink_closed"):
        stroke(d, [(X(-w), cy + 8), (X(-w * 0.4), cy + 22), (X(w * 0.4), cy + 22), (X(w), cy + 6), (X(w + 16), cy - 4)], LINE, 5)
        return
    if state == "smile":
        stroke(d, [(X(-w), cy + 18), (X(-w * 0.45), cy - 10), (X(w * 0.45), cy - 12), (X(w), cy + 16)], LINE, 6)
        return
    sq = {"open": 1.0, "half": 0.55, "wide": 1.1}[state]
    top = cy - h * sq
    upper = [(X(-w), cy - h * 0.46 * sq), (X(-w * 0.8), top + h * 0.18), (X(-w * 0.45), top + 6), (X(w * 0.35), top),
             (X(w), cy - h * 0.42 * sq)]
    white = upper + [(X(w * 0.8), cy + h * 0.6), (X(0), cy + h * 0.86), (X(-w * 0.8), cy + h * 0.56)]
    shape(d, white, WHITE, None)
    ir_w, ir_h = (w * 0.62, h * 0.74) if state == "wide" else (w * 0.76, h * 0.92)
    icy = cy + 8
    ir = Image.new("RGBA", (int(ir_w * 2 * SS), int(ir_h * 2 * SS)), (0, 0, 0, 0))
    gd = ImageDraw.Draw(ir)
    for k in range(ir.height):
        f = k / ir.height
        if f < 0.45:
            c = tuple(int(EYE_D[j] * (1 - f / 0.45) + EYE_T[j] * (f / 0.45)) for j in range(3))
        else:
            g = (f - 0.45) / 0.55
            c = tuple(int(EYE_M[j] * (1 - g) + EYE_B[j] * g) for j in range(3))
        gd.line([(0, k), (ir.width, k)], fill=c + (255,))
    m = Image.new("L", ir.size, 0)
    ImageDraw.Draw(m).ellipse([0, 0, ir.width - 1, ir.height - 1], fill=255)
    ir.putalpha(m)
    base = d._image
    clip = Image.new("L", base.size, 0)
    ImageDraw.Draw(clip).polygon(P(spline(white)), fill=255)
    tmp = Image.new("RGBA", base.size, (0, 0, 0, 0))
    tmp.paste(ir, (int((cx - ir_w) * SS), int((icy - ir_h) * SS)), ir)
    td = ImageDraw.Draw(tmp)
    ell(td, cx, icy + 6, ir_w * 0.36, ir_h * 0.4, EYE_D)
    ell(td, cx, icy, ir_w * 0.56, ir_h * 0.56, None, (170, 165, 190), 1.2)
    # 上まぶたの影
    shape(td, upper[2:] + [(X(w * 0.5), top + 22), (X(-w * 0.45), top + 26)], (70, 60, 110, 90), None)
    from PIL import ImageChops
    tmp.putalpha(ImageChops.multiply(tmp.split()[3], clip))
    base.alpha_composite(tmp)
    ell(d, cx - side * w * 0.26, icy - ir_h * 0.36, 9, 11, WHITE)      # 大きいハイライト（目頭側の上）
    ell(d, cx + side * w * 0.3, icy + ir_h * 0.42, 4, 4, (255, 255, 255, 200))
    ell(d, cx + side * w * 0.05, icy + ir_h * 0.05, 4, 4, (225, 248, 255))
    # 上まつげ（太い線）＋目じりのはね
    stroke(d, upper[:3], LINE, 2.6)     # 目頭は細く
    stroke(d, [(X(-w * 0.62), top + h * 0.1)] + upper[2:4] + [(X(w + 4), cy - h * 0.42 * sq)], LINE, 7.5)
    ox, oy = X(w + 2), cy - h * 0.42 * sq
    stroke(d, [(ox, oy), (X(w + 24), oy - 10)], LINE, 4.5)
    stroke(d, [(X(w * 0.75), top + h * 0.12), (X(w + 16), oy - 22)], LINE, 3)
    # 下まつげ
    stroke(d, [(X(-w * 0.55), cy + h * 0.78), (X(0), cy + h * 0.88), (X(w * 0.6), cy + h * 0.76)], SKIN_L, 2.5)


def mouth(d, cx, cy, shape_):
    """shape_: smile / a / i / u / o / e / grin / pout / wavy / cat"""
    if shape_ == "smile":
        stroke(d, [(cx - 22, cy - 4), (cx, cy + 8), (cx + 22, cy - 4)], LINE, 3.2)
    elif shape_ == "cat":
        stroke(d, [(cx - 26, cy - 2), (cx - 13, cy + 8), (cx, cy), (cx + 13, cy + 8), (cx + 26, cy - 2)], LINE, 3.2)
    elif shape_ == "pout":
        shape(d, [(cx - 12, cy), (cx, cy - 8), (cx + 12, cy), (cx, cy + 8)], (240, 140, 150), LINE, 2.5)
    elif shape_ == "wavy":
        stroke(d, [(cx - 26, cy), (cx - 13, cy - 6), (cx, cy + 4), (cx + 13, cy - 6), (cx + 26, cy)], LINE, 3)
    else:
        size = {"a": (30, 30), "i": (32, 12), "u": (14, 16), "o": (20, 26), "e": (28, 18), "grin": (38, 26)}[shape_]
        mw, mh = size
        pts = [(cx - mw, cy - mh * 0.3), (cx, cy - mh * 0.45), (cx + mw, cy - mh * 0.3), (cx + mw * 0.6, cy + mh * 0.6),
               (cx, cy + mh), (cx - mw * 0.6, cy + mh * 0.6)]
        shape(d, pts, (190, 70, 90), LINE, 2.6)
        if mh > 14:
            ell(d, cx, cy + mh * 0.6, mw * 0.5, mh * 0.28, (255, 150, 160))
        if shape_ in ("a", "grin", "e"):
            shape(d, [(cx - mw * 0.75, cy - mh * 0.25), (cx, cy - mh * 0.38), (cx + mw * 0.75, cy - mh * 0.25),
                      (cx, cy - mh * 0.08)], WHITE, None)


def brows(d, kind):
    for sx in (-1, 1):
        cx = 500 + sx * 82
        if kind == "angry":
            stroke(d, [(cx - sx * 50, 404), (cx + sx * 40, 420)], HAIR_L, 4.5)
        elif kind == "sad":
            stroke(d, [(cx - sx * 50, 420), (cx + sx * 40, 404)], HAIR_L, 4.5)
        elif kind == "up":
            stroke(d, [(cx - 44, 392), (cx, 380), (cx + 44, 390)], HAIR_L, 4.5)
        else:
            stroke(d, [(cx - 44, 408), (cx, 398), (cx + 44, 406)], HAIR_L, 4.5)


EXPR = {   # 表情 → (左目, 右目, 眉, 口(閉じ), ほお)
    "normal": ("open", "open", "normal", "smile", 1),
    "smile": ("smile", "smile", "normal", "smile", 2),
    "surprise": ("wide", "wide", "up", "o", 1),
    "pout": ("half", "half", "angry", "pout", 2),
    "sad": ("open", "open", "sad", "wavy", 1),
    "wink": ("open", "wink_closed", "normal", "cat", 2),
    "closed": ("closed", "closed", "normal", "smile", 1),
    "doya": ("half", "half", "up", "cat", 1),
}
TALK = ["a", "i", "u", "e", "o"]


@lru_cache(maxsize=256)
def face_parts(expr, blink, mouth_shape):
    im = layer()
    d = ImageDraw.Draw(im)
    le, re_, br, mc, bl = EXPR[expr]
    if blink and le in ("open", "half", "wide"):
        le = "closed"
    if blink and re_ in ("open", "half", "wide"):
        re_ = "closed"
    # ほお
    for sx in (-1, 1):
        ell(d, 500 + sx * 108, 572, 40, 14, BLUSH + (55 if bl == 1 else 100,))
        if bl >= 3:
            for k in range(3):
                stroke(d, [(500 + sx * 112 - 24 + k * 16, 573), (500 + sx * 112 - 14 + k * 16, 556)], (240, 120, 140), 1.8)
    eye(d, 420, 500, le, -1)
    eye(d, 580, 500, re_, 1)
    brows(d, br)
    stroke(d, [(504, 566), (499, 578)], SKIN_L, 2)    # 鼻
    mouth(d, 500, 618, mouth_shape or mc)
    if expr == "pout":   # ぷくっとほお
        for sx in (-1, 1):
            stroke(d, [(500 + sx * 150, 520), (500 + sx * 162, 560), (500 + sx * 150, 600)], LINE, 2.5)
    return down(im)


@lru_cache(None)
def bangs_shadow():
    """前髪の形を少し下にずらした、おでこのかげ（顔の中だけ）"""
    a = bangs_layer().split()[3]
    sh = Image.new("RGBA", (W0, H0), SKIN_S + (0,))
    moved = Image.new("L", (W0, H0), 0)
    moved.paste(a, (0, 12))
    from PIL import ImageChops
    sh.putalpha(ImageChops.multiply(moved, face_layer().split()[3]).point(lambda v: int(v * 0.85)))
    return sh


@lru_cache(maxsize=256)
def head_image(expr, blink, mouth_shape):
    im = Image.new("RGBA", (W0, H0), (0, 0, 0, 0))
    im.alpha_composite(face_layer())
    # 前髪の下のかげ（おでこ）
    im.alpha_composite(bangs_shadow())
    im.alpha_composite(face_parts(expr, blink, mouth_shape))
    im.alpha_composite(bangs_layer())
    return im


def blink_at(t):
    ph = t % 3.7
    return ph < 0.12 or (int(t / 3.7) % 3 == 1 and 0.3 < ph < 0.4)


def draw(t, expr="normal", mouth_open=0.0, talking=False, tilt=0.0, bounce=0.0):
    """t 秒のキャラ画像。mouth_open 0〜1（口パク）"""
    if talking and mouth_open > 0.12:
        ms = TALK[int(t * 9) % len(TALK)] if mouth_open > 0.45 else ("u" if mouth_open < 0.28 else "e")
    else:
        ms = None
    head = head_image(expr, blink_at(t) and expr not in ("smile", "closed"), ms)
    ang = tilt + math.sin(t * 1.3) * 1.4
    head = head.rotate(ang, resample=Image.BICUBIC, center=NECK)
    hb = hair_back_layer().rotate(ang * 0.6, resample=Image.BICUBIC, center=NECK)
    breath = math.sin(t * 2.2) * 4
    out = Image.new("RGBA", (W0, H0 + 40), (0, 0, 0, 0))
    y0 = int(20 - bounce + breath * 0.3)
    out.alpha_composite(hb, (0, y0))
    out.alpha_composite(body_layer(), (0, int(20 - bounce)))
    sh = soft_shadow()
    m = body_layer().split()[3]
    sh2 = sh.copy(); sh2.putalpha(ImageChops.multiply(sh.split()[3], m))
    out.alpha_composite(sh2, (0, int(20 - bounce)))
    out.alpha_composite(head, (0, y0))
    return out


if __name__ == "__main__":
    import sys
    tiles = []
    for e in ["normal", "smile", "surprise", "pout", "sad", "wink", "closed", "doya"]:
        tiles.append(draw(1.0, e).resize((400, 616)))
    tiles.append(draw(1.0, "normal", 0.8, True).resize((400, 616)))
    tiles.append(draw(0.05, "normal").resize((400, 616)))
    sheet = Image.new("RGB", (2000, 1232), (250, 240, 246))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % 5) * 400, (i // 5) * 616), t)
    sheet.save(sys.argv[1] if len(sys.argv) > 1 else "/tmp/girl.png")
