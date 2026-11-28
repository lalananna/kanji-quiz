"""ぷよみ（オリジナルキャラ）をフレームごとに描く。
draw(t, mode, mouth, size) -> RGBA 画像（キャラ本体＋エフェクト）
mode: "talk"（しゃべる） / "think"（考える） / "happy"（大喜び） / "idle"
mouth: 0〜1（声の大きさ。口の開き具合）
"""
import math
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFilter

COCOA = (92, 64, 78)
WHITE = (255, 255, 255)
CHEEK = (255, 160, 185)
LAV = (190, 160, 245)
PINK = (240, 110, 150)
YEL = (255, 214, 102)
BLUE = (140, 200, 255)
SS = 2  # 2倍で描いて縮小（なめらかに）


def _blink(t):
    """だいたい3.2秒ごとに0.12秒まばたき"""
    p = (t + 0.7) % 3.2
    return p < 0.12


def _sparkle(d, cx, cy, r, fill):
    pts = []
    for i in range(8):
        a = math.pi / 4 * i - math.pi / 2
        rr = r if i % 2 == 0 else r * 0.3
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=fill)


def _gekiga_hatch(d, cx, cy, bw, bh, s):
    """劇画の影（右下に斜線）"""
    for i in range(22):
        x = cx + bw * (0.0 + i * 0.025)
        d.line([x, cy + bh * 0.55, x + bw * 0.35, cy - bh * 0.1], fill=(0, 0, 0, 255), width=max(2, int(s * 0.008)))


def _gekiga_face(bd, cx, cy, bw, bh, s):
    """劇画調：太い眉・鋭い目・鼻・きりっと結んだ口・斜線の影"""
    K = (0, 0, 0)
    lw = int(s * 0.018)
    for sx in (-1, 1):
        ex, ey = cx + sx * bw * 0.17, cy - bh * 0.05
        # 太い眉
        bd.polygon([(ex - sx * bw * 0.14, ey - bh * 0.15), (ex + sx * bw * 0.12, ey - bh * 0.22),
                    (ex + sx * bw * 0.13, ey - bh * 0.16), (ex - sx * bw * 0.14, ey - bh * 0.10)], fill=K)
        # 鋭い目
        bd.polygon([(ex - bw * 0.1, ey), (ex, ey - bh * 0.05), (ex + bw * 0.1, ey - bh * 0.01), (ex, ey + bh * 0.03)], fill=(255, 255, 255), outline=K)
        bd.line([(ex - bw * 0.1, ey), (ex, ey - bh * 0.05), (ex + bw * 0.1, ey - bh * 0.01)], fill=K, width=lw)
        bd.ellipse([ex - bw * 0.018, ey - bh * 0.03, ex + bw * 0.018, ey + bh * 0.012], fill=K)
        # 目の下のしわ
        bd.line([ex - bw * 0.08, ey + bh * 0.06, ex + bw * 0.06, ey + bh * 0.05], fill=K, width=max(2, lw // 2))
    # 鼻
    bd.line([cx + bw * 0.01, cy - bh * 0.02, cx - bw * 0.03, cy + bh * 0.1, cx + bw * 0.02, cy + bh * 0.11], fill=K, width=lw)
    # 口
    bd.line([cx - bw * 0.12, cy + bh * 0.22, cx + bw * 0.12, cy + bh * 0.2], fill=K, width=lw + 2)
    bd.line([cx - bw * 0.06, cy + bh * 0.3, cx + bw * 0.06, cy + bh * 0.3], fill=K, width=max(2, lw // 2))


@lru_cache(maxsize=4)
def _shadow(w, h):
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([0, 0, w - 1, h - 1], fill=(150, 70, 100, 70))
    return sh.filter(ImageFilter.GaussianBlur(max(2, h // 6)))


def draw(t, mode="talk", mouth=0.0, size=300, qfont=None, shadow=True):
    """size: 体の横幅(px)。返す画像は size*2 x size*2（足元が下から size*0.25 の位置）"""
    W = H = size * 2 * SS
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s = size * SS
    base_x, ground = W / 2, H - s * 0.25

    # ---- 動き（跳ねる・つぶれる・揺れる）----
    if mode == "happy":
        ph = (t * 2.2) % 1.0                    # 1回の大ジャンプ
        hop = math.sin(ph * math.pi)
        jump = hop * s * 0.38
        squash = 1 - 0.22 * max(0, 1 - ph * 6) - 0.22 * max(0, (ph - 0.85) * 6.6)
        sway = 0
        tilt = math.sin(t * 9) * 0.06
    elif mode == "think":
        jump = abs(math.sin(t * 3)) * s * 0.03
        squash = 1 + 0.02 * math.sin(t * 6)
        sway = math.sin(t * 2.4) * s * 0.06
        tilt = math.sin(t * 2.4) * 0.12
    elif mode == "talk":
        b = abs(math.sin(t * 5.5))
        jump = b * s * 0.06 + mouth * s * 0.04
        squash = 1 - 0.06 * (1 - b) + 0.05 * mouth
        sway = math.sin(t * 2.0) * s * 0.02
        tilt = math.sin(t * 2.0) * 0.04
    elif mode == "angry":
        jump = abs(math.sin(t * 30)) * s * 0.04
        squash = 1 + 0.05 * math.sin(t * 40)
        sway = math.sin(t * 57) * s * 0.03
        tilt = math.sin(t * 31) * 0.05
    elif mode in ("gekiga", "deadpan"):
        jump, squash, sway, tilt = 0, 1.0, 0, 0
    elif mode == "burnt":
        jump, squash, sway, tilt = 0, 1.0 + 0.03 * math.sin(t * 3), 0, 0.04
    else:  # idle / smug
        b = abs(math.sin(t * 3.2))
        jump = b * s * 0.03
        squash = 1 - 0.05 * (1 - b)
        sway = 0
        tilt = 0

    bw = s * (1 / squash) ** 0.5
    bh = s * 0.78 * squash
    cx = base_x + sway
    bottom = ground - jump
    cy = bottom - bh / 2

    # 影（ジャンプで小さく）
    k = 1 - min(0.5, jump / (s * 0.8))
    sw, shh = int(s * 0.9 * k), int(s * 0.18 * k)
    if shadow:
        im.alpha_composite(_shadow(max(4, sw), max(4, shh)), (int(base_x - sw / 2), int(ground - shh / 2)))

    # 体（少し傾ける）
    body = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(body)
    body_fill = {"angry": (255, 228, 228), "burnt": (70, 62, 66)}.get(mode, WHITE)
    ow = int((18 if mode == "gekiga" else 7) * SS * size / 300)
    bd.ellipse([cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2], fill=body_fill,
               outline=(0, 0, 0) if mode == "gekiga" else COCOA, width=ow)
    if mode == "gekiga":
        hatch = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        _gekiga_hatch(ImageDraw.Draw(hatch), cx, cy, bw, bh, s)
        m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m).ellipse([cx - bw / 2 + ow, cy - bh / 2 + ow, cx + bw / 2 - ow, cy + bh / 2 - ow], fill=255)
        body.paste(hatch, (0, 0), Image.composite(hatch.split()[3], Image.new("L", (W, H), 0), m))
        _gekiga_face(bd, cx, cy, bw, bh, s)
        if tilt:
            body = body.rotate(math.degrees(tilt), center=(cx, bottom), resample=Image.BICUBIC)
        im.alpha_composite(body)
        return im.resize((size * 2, size * 2), Image.LANCZOS)
    if mode == "burnt":   # アフロ
        for i in range(26):
            a = math.pi * (0.05 + 0.9 * (i % 13) / 12)
            rr = bw * (0.42 + 0.12 * (i // 13))
            ax, ay = cx - math.cos(a) * rr, cy - bh * 0.25 - math.sin(a) * rr * 0.8
            r0 = bw * 0.14
            bd.ellipse([ax - r0, ay - r0, ax + r0, ay + r0], fill=(25, 20, 22))
    # ほっぺ
    for sx in (-1, 1) if mode not in ("deadpan", "burnt") else ():
        chx, chy = cx + sx * bw * 0.28, cy + bh * 0.12
        bd.ellipse([chx - bw * 0.095, chy - bh * 0.065, chx + bw * 0.095, chy + bh * 0.065], fill=CHEEK)
    # 目
    eye_y = cy - bh * 0.04
    look = (math.sin(t * 1.3) * 0.02 if mode != "think" else -0.03)
    er = bw * 0.048
    lw = int(5 * SS * size / 300)
    for sx in (-1, 1):
        ex = cx + sx * bw * 0.16 + look * bw
        if mode == "happy":
            bd.arc([ex - er * 1.3, eye_y - er * 1.2, ex + er * 1.3, eye_y + er * 1.4], 200, 340, fill=COCOA, width=lw + 2)
        elif mode == "angry":
            # 吊り上がった眉と、つり目
            bd.line([ex + sx * er * 1.7, eye_y - er * 2.7, ex - sx * er * 1.5, eye_y - er * 1.1], fill=COCOA, width=lw + 5)
            bd.polygon([(ex + sx * er * 1.4, eye_y - er * 1.0), (ex - sx * er * 1.3, eye_y - er * 0.1), (ex, eye_y + er * 1.1)], fill=COCOA)
        elif mode == "deadpan":
            bd.ellipse([ex - er * 0.45, eye_y - er * 0.45, ex + er * 0.45, eye_y + er * 0.45], fill=COCOA)
        elif mode == "burnt":
            if _blink(t * 1.7):
                bd.line([ex - er, eye_y, ex + er, eye_y], fill=WHITE, width=lw)
            else:
                bd.ellipse([ex - er * 0.8, eye_y - er * 0.8, ex + er * 0.8, eye_y + er * 0.8], fill=WHITE)
        elif mode == "smug":
            bd.line([ex - er * 1.3, eye_y, ex + er * 1.3, eye_y], fill=COCOA, width=lw + 2)
            bd.arc([ex - er * 1.3, eye_y - er * 1.6, ex + er * 1.3, eye_y + er * 0.2], 20, 160, fill=COCOA, width=lw)
        elif _blink(t):
            bd.line([ex - er * 1.1, eye_y, ex + er * 1.1, eye_y], fill=COCOA, width=lw)
        else:
            ey = eye_y - (bh * 0.03 if mode == "think" else 0)
            bd.ellipse([ex - er, ey - er * 1.3, ex + er, ey + er * 1.3], fill=COCOA)
            bd.ellipse([ex - er * 0.25 + er * 0.2, ey - er * 0.95, ex + er * 0.45, ey - er * 0.3], fill=WHITE)
    # 口
    mx, my = cx, cy + bh * 0.13
    mw = bw * 0.06
    if mode == "angry":
        h = bh * (0.22 + 0.06 * math.sin(t * 50))
        bd.polygon([(mx - mw * 3, my - h * 0.1), (mx + mw * 3, my - h * 0.1), (mx + mw * 2, my + h), (mx - mw * 2, my + h)], fill=COCOA)
        bd.rectangle([mx - mw * 2.6, my - h * 0.1, mx + mw * 2.6, my + h * 0.08], fill=WHITE)
    elif mode in ("deadpan", "burnt"):
        bd.line([mx - mw * 1.3, my + bh * 0.02, mx + mw * 1.3, my + bh * 0.02], fill=WHITE if mode == "burnt" else COCOA, width=lw)
    elif mode == "smug":
        bd.arc([mx - mw * 2.2, my - mw * 1.5, mx + mw * 2.2, my + mw * 1.2], 20, 120, fill=COCOA, width=lw + 1)
    elif mode == "happy" or mouth > 0.08:
        op = max(mouth, 0.7 if mode == "happy" else 0)
        h = bh * (0.04 + 0.13 * op)
        bd.rounded_rectangle([mx - mw * 1.4, my - h * 0.2, mx + mw * 1.4, my + h], int(mw * 1.2), fill=COCOA)
        if h > bh * 0.08:
            bd.ellipse([mx - mw * 0.9, my + h * 0.45, mx + mw * 0.9, my + h * 0.95], fill=(255, 130, 150))
    elif mode == "think":
        bd.line([mx - mw, my + bh * 0.02, mx + mw, my], fill=COCOA, width=lw)
    else:
        bd.arc([mx - 2 * mw, my - mw * 0.6, mx, my + mw * 1.4], 0, 180, fill=COCOA, width=lw)
        bd.arc([mx, my - mw * 0.6, mx + 2 * mw, my + mw * 1.4], 0, 180, fill=COCOA, width=lw)
    if tilt:
        body = body.rotate(math.degrees(tilt), center=(cx, bottom), resample=Image.BICUBIC)
    im.alpha_composite(body)

    # ---- エフェクト ----
    if mode == "think":
        # 「？」の吹き出しがふわふわ
        r = s * 0.16
        qx, qy = cx + bw * 0.46, cy - bh * 0.62 + math.sin(t * 4) * s * 0.03
        d.ellipse([qx - r, qy - r, qx + r, qy + r], fill=LAV, outline=COCOA, width=int(5 * SS * size / 300))
        d.polygon([(qx - r * 0.6, qy + r * 0.6), (qx - r * 1.1, qy + r * 1.2), (qx - r * 0.2, qy + r * 0.9)], fill=LAV)
        if qfont is not None:
            bb = d.textbbox((0, 0), "?", font=qfont)
            d.text((qx - (bb[0] + bb[2]) / 2, qy - (bb[1] + bb[3]) / 2), "?", font=qfont, fill=WHITE)
        # 汗
        sx, sy = cx - bw * 0.42, cy - bh * 0.25 + (t * 40 % 20) * SS
        d.polygon([(sx, sy - s * 0.07), (sx - s * 0.04, sy + s * 0.02), (sx + s * 0.04, sy + s * 0.02)], fill=BLUE)
        d.ellipse([sx - s * 0.04, sy - s * 0.01, sx + s * 0.04, sy + s * 0.06], fill=BLUE)
    if mode == "angry":
        vx, vy, vr = cx + bw * 0.42, cy - bh * 0.5, s * 0.17
        for ang in (45, 135, 225, 315):
            a = math.radians(ang)
            px, py = vx + math.cos(a) * vr * 0.55, vy + math.sin(a) * vr * 0.55
            d.arc([px - vr * 0.5, py - vr * 0.5, px + vr * 0.5, py + vr * 0.5], ang + 90, ang + 270, fill=(230, 40, 60), width=int(12 * SS * size / 300))
    if mode == "happy":
        for i in range(6):
            a = t * 2.5 + i * math.pi / 3
            rr = s * (0.62 + 0.08 * math.sin(t * 6 + i))
            px, py = cx + math.cos(a) * rr, cy + math.sin(a) * rr * 0.75
            _sparkle(d, px, py, s * (0.06 + 0.03 * math.sin(t * 8 + i)), YEL if i % 2 else PINK)

    return im.resize((size * 2, size * 2), Image.LANCZOS)


SKIN = (236, 196, 160)
SKIN_D = (205, 155, 120)


def muscle(t, size=300, qfont=None):
    """地面からせり上がるマッチョボディ＋ぷよみの顔（ドヤ顔）。t=このギャグが始まってからの秒数
    返す画像は size*3.8 x size*4、足元は画像の下端"""
    Wm, Hm = int(size * 3.8) * SS, size * 4 * SS
    im = Image.new("RGBA", (Wm, Hm), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s = size * SS
    rise = min(1.0, t / 0.45)
    rise = 1 - (1 - rise) ** 3
    flex = 0.5 + 0.5 * math.sin(max(0, t - 0.45) * 9)   # 力こぶがピクピク
    cx = Wm / 2
    top = Hm - (Hm - s * 0.3) * rise                     # せり上がる
    lw = int(6 * SS * size / 300)
    # 胴体（逆三角形）
    sh_y = top + s * 0.62
    waist_y = top + s * 1.9
    d.polygon([(cx - s * 0.95, sh_y), (cx + s * 0.95, sh_y), (cx + s * 0.42, waist_y), (cx - s * 0.42, waist_y)], fill=SKIN, outline=COCOA, width=lw)
    # 胸筋
    for sx in (-1, 1):
        d.chord([cx + sx * s * 0.02 - (s * 0.55 if sx < 0 else 0), sh_y + s * 0.05, cx + sx * s * 0.02 + (s * 0.55 if sx > 0 else 0), sh_y + s * 0.55],
                0, 180, fill=SKIN_D, outline=COCOA, width=lw)
    # 腹筋（6つ）
    for r in range(3):
        for sx in (-1, 1):
            x0 = cx + (0.02 if sx > 0 else -0.26) * s
            y0 = sh_y + s * (0.68 + r * 0.24)
            d.rounded_rectangle([x0, y0, x0 + s * 0.24, y0 + s * 0.2], int(s * 0.06), fill=SKIN, outline=COCOA, width=lw)
    # パンツ
    d.rectangle([cx - s * 0.46, waist_y - s * 0.05, cx + s * 0.46, waist_y + s * 0.35], fill=(240, 110, 150), outline=COCOA, width=lw)
    # 足
    for sx in (-1, 1):
        d.rounded_rectangle([cx + sx * s * 0.05 - (s * 0.4 if sx < 0 else 0), min(waist_y + s * 0.3, Hm + s - 1),
                             cx + sx * s * 0.05 + (s * 0.4 if sx > 0 else 0), Hm + s], int(s * 0.15), fill=SKIN, outline=COCOA, width=lw)
    # 腕（ダブルバイセップス）：先に太めの線（ふち）、上から肌色
    arms = []
    for sx in (-1, 1):
        sh = (cx + sx * s * 0.85, sh_y + s * 0.12)
        el = (cx + sx * s * 1.42, sh_y - s * 0.02)
        fi = (cx + sx * s * 1.36, sh_y - s * (0.82 + 0.04 * flex))
        bi = ((sh[0] + el[0]) / 2, sh_y - s * (0.1 + 0.05 * flex))
        arms.append((sh, el, fi, bi))
    for layer, col, extra in ((0, COCOA, lw * 2), (1, SKIN, 0)):
        for sh, el, fi, bi in arms:
            d.line([sh, el], fill=col, width=int(s * 0.3) + extra)
            d.line([el, fi], fill=col, width=int(s * 0.24) + extra)
            for (px, py), r in ((sh, 0.15), (el, 0.15), (fi, 0.17)):
                rr = s * r + extra / 2
                d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=col)
            rx, ry = s * (0.27 + 0.05 * flex) + extra / 2, s * (0.21 + 0.04 * flex) + extra / 2
            d.ellipse([bi[0] - rx, bi[1] - ry, bi[0] + rx, bi[1] + ry], fill=col)
    # 力こぶのハイライト
    for sh, el, fi, bi in arms:
        d.arc([bi[0] - s * 0.16, bi[1] - s * 0.13, bi[0] + s * 0.16, bi[1] + s * 0.1], 200, 330, fill=(255, 235, 215), width=lw)
    im = im.resize((int(size * 3.8), size * 4), Image.LANCZOS)
    # 顔（ぷよみ・ドヤ顔）を首の位置に
    head = draw(t, "smug", 0, int(size * 0.95), qfont, shadow=False)
    hx = int(size * 3.8) // 2 - head.width // 2
    hy = int(sh_y / SS) - head.height + int(size * 0.95 * 0.25) + int(size * 0.18)
    im.alpha_composite(head, (hx, max(-head.height, hy)))
    return im
