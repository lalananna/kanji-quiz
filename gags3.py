"""突発ギャグ 追加の150種類（合計200種類）。8つの「型」に、それぞれ別のネタを入れて作る。
型：costume（衣装・小道具）/ mochi（おもち変身）/ drop（降ってくる）/ screen（番組パロディ）/
    motion（動き）/ emotion（感情）/ nature（自然）/ crowd（ぷよみ大集合）
"""
import math, random
import numpy as np
from PIL import Image, ImageDraw, ImageOps

from gags import (gag, GAGS, mix, stamp, paste_c, char, place, camera, shake, tint, sparkle, ease_out, font,
                  sfx_boing, sfx_don, sfx_rumble, sfx_whoosh, sfx_pop, sfx_scratch, sfx_glass, sfx_party,
                  sfx_musicbox, sfx_chiptune, sfx_wind, sfx_fall, sfx_explosion, noise, _t, _norm, speed_change,
                  W, H, SR, PINK, WHITE, COCOA, _C)
from gags2 import (sfx_ding, sfx_buzzer_ok, sfx_kiran, sfx_kick_loop, sfx_inflate, sfx_pettan, sfx_kon, sfx_tarai,
                   sfx_jingle, sfx_glitch)

YEL, BLUE, GREEN, RED, BLACK, GRAY = (255, 214, 90), (110, 180, 255), (120, 200, 140), (225, 50, 60), (25, 22, 26), (150, 150, 160)
BROWN, ORANGE, PURPLE, SKIN = (150, 100, 60), (255, 150, 60), (160, 110, 230), (240, 205, 170)
NAMES = {}   # 日本語名（確認リール用）

# ギャグは画面下の「ステージ」の中だけで動かす（問題文・選択肢・吹き出しの文字にかぶらないように）
ST = (24, 1180, W - 24, 1700)   # ステージの枠
SG = 1668                       # ステージの地面
SCX = 300                       # ステージでのぷよみの位置
STAMP = (730, 1262)             # 決め文字の位置
STAGE_BG = (255, 244, 248)


def staged(render, slot):
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle(ST, 48, fill=255)

    def r(frame, tl, p, ctx):
        sub = Image.new("RGB", (W, H), STAGE_BG)
        out = render(sub, tl, p, dict(ctx, ground=SG, cx=SCX)).convert("RGB")
        frame = frame.copy()
        frame.paste(out, (0, 0), mask)
        d = ImageDraw.Draw(frame)
        d.rounded_rectangle(ST, 48, outline=COCOA, width=5)
        if slot == "countdown":   # カウントダウンの数字は右上に小さく残す
            n = str(max(1, min(3, 3 - int(tl))))
            d.ellipse([W - 170, 1205, W - 50, 1325], fill=WHITE, outline=PINK, width=6)
            d.text((W - 110, 1265), n, font=font(84), fill=PINK, anchor="mm")
        return frame
    return r


def _fit3(fn):
    """カウントダウン用：音をぴったり3秒に収める"""
    def wrapped(info, rng):
        a, p = fn(info, rng)
        n = int(SR * 3.0)
        a = np.asarray(a, dtype=np.float32)[:n]
        if len(a) < n:
            a = np.concatenate([a, np.zeros(n - len(a), dtype=np.float32)])
        a[-int(SR * 0.05):] *= np.linspace(1, 0, int(SR * 0.05))
        return a, p
    return wrapped


def reg(name, slot, jp, cls):
    if slot == "countdown":
        cls.audio = _fit3(cls.audio)
    cls.name, cls.slot = name, slot
    GAGS[name] = cls
    NAMES[name] = jp


def head(ctx, s=None, cx=None, ground=None):
    s = s or ctx["size"]
    cx = ctx["cx"] if cx is None else cx
    g = ctx["ground"] if ground is None else ground
    return dict(cx=cx, top=g - s * 0.8, eye=g - s * 0.42, mouth=g - s * 0.3, s=s, g=g)


def face(d, cx, cy, s, mode="happy"):
    """物の上にぷよみの顔だけ描く（cy=目の高さ、s=顔の幅）"""
    er = s * 0.05
    for sx in (-1, 1):
        ex = cx + sx * s * 0.17
        if mode == "happy":
            d.arc([ex - er * 1.4, cy - er * 1.2, ex + er * 1.4, cy + er * 1.5], 200, 340, fill=COCOA, width=max(2, int(s * 0.02)))
        else:
            d.ellipse([ex - er, cy - er * 1.3, ex + er, cy + er * 1.3], fill=COCOA)
        d.ellipse([ex + sx * s * 0.1 - s * 0.07, cy + s * 0.08, ex + sx * s * 0.1 + s * 0.07, cy + s * 0.15], fill=(255, 160, 185))
    d.arc([cx - s * 0.06, cy + s * 0.04, cx + s * 0.06, cy + s * 0.14], 0, 180, fill=COCOA, width=max(2, int(s * 0.018)))


def poof(d, cx, cy, k, r=220):
    """ドロン（白いけむり）。k=0→1"""
    for i in range(10):
        a = i * math.pi / 5
        rr = r * (0.4 + 0.6 * k)
        x, y = cx + math.cos(a) * rr * 0.6, cy + math.sin(a) * rr * 0.4
        q = r * 0.45 * (1 - k)
        d.ellipse([x - q, y - q, x + q, y + q], fill=(250, 250, 250))


def voice(info, line, style="normal"):
    return info["tts"](line.format(a=info["ans_say"]), style)


# ============================================================
# 1) costume：小道具が降ってきて装着 → 決めゼリフ（30）
# ============================================================
def _p_chef(d, h, t):
    cx, top, s = h["cx"], h["top"], h["s"]
    d.rectangle([cx - s * 0.22, top - s * 0.25, cx + s * 0.22, top + s * 0.05], fill=WHITE, outline=GRAY, width=3)
    for dx in (-0.18, 0, 0.18):
        d.ellipse([cx + s * (dx - 0.16), top - s * 0.5, cx + s * (dx + 0.16), top - s * 0.18], fill=WHITE, outline=GRAY, width=3)


def _p_wizard(d, h, t):
    cx, top, s = h["cx"], h["top"], h["s"]
    d.polygon([(cx - s * 0.32, top + s * 0.08), (cx + s * 0.32, top + s * 0.08), (cx + s * 0.05, top - s * 0.7)], fill=PURPLE)
    d.ellipse([cx - s * 0.48, top - s * 0.02, cx + s * 0.48, top + s * 0.14], fill=(120, 80, 200))
    sparkle(d, cx, top - s * 0.3, s * 0.07, YEL)


def _p_cap(d, h, t):
    cx, top, s = h["cx"], h["top"], h["s"]
    d.chord([cx - s * 0.36, top - s * 0.25, cx + s * 0.36, top + s * 0.3], 180, 360, fill=(40, 90, 200))
    d.ellipse([cx + s * 0.05, top + s * 0.0, cx + s * 0.6, top + s * 0.12], fill=(30, 70, 170))


def _p_hachimaki(d, h, t):
    cx, top, s = h["cx"], h["top"], h["s"]
    d.rectangle([cx - s * 0.47, top + s * 0.12, cx + s * 0.47, top + s * 0.22], fill=WHITE, outline=GRAY)
    d.ellipse([cx - s * 0.06, top + s * 0.13, cx + s * 0.06, top + s * 0.21], fill=RED)
    d.line([cx + s * 0.45, top + s * 0.17, cx + s * 0.65, top + s * 0.05 + math.sin(t * 10) * 10], fill=WHITE, width=10)


def _p_ribbon(d, h, t):
    cx, top, s = h["cx"] + h["s"] * 0.22, h["top"] + h["s"] * 0.02, h["s"]
    d.polygon([(cx, top), (cx - s * 0.2, top - s * 0.12), (cx - s * 0.2, top + s * 0.12)], fill=(255, 100, 150))
    d.polygon([(cx, top), (cx + s * 0.2, top - s * 0.12), (cx + s * 0.2, top + s * 0.12)], fill=(255, 100, 150))
    d.ellipse([cx - s * 0.05, top - s * 0.05, cx + s * 0.05, top + s * 0.05], fill=(220, 60, 110))


def _p_straw(d, h, t):
    cx, top, s = h["cx"], h["top"], h["s"]
    d.ellipse([cx - s * 0.62, top + s * 0.0, cx + s * 0.62, top + s * 0.16], fill=(235, 200, 110), outline=BROWN, width=3)
    d.chord([cx - s * 0.3, top - s * 0.22, cx + s * 0.3, top + s * 0.2], 180, 360, fill=(235, 200, 110), outline=BROWN, width=3)
    d.rectangle([cx - s * 0.3, top - s * 0.0, cx + s * 0.3, top + s * 0.05], fill=RED)


def _p_nightcap(d, h, t):
    cx, top, s = h["cx"], h["top"], h["s"]
    d.polygon([(cx - s * 0.35, top + s * 0.1), (cx + s * 0.35, top + s * 0.1), (cx + s * 0.55, top - s * 0.25)], fill=(110, 150, 230))
    d.ellipse([cx + s * 0.48, top - s * 0.33, cx + s * 0.64, top - s * 0.17], fill=WHITE)
    d.text((cx + s * 0.55, top - s * 0.55), "Zz", font=font(int(s * 0.25)), fill=BLUE)


def _p_santa(d, h, t):
    cx, top, s = h["cx"], h["top"], h["s"]
    d.polygon([(cx - s * 0.36, top + s * 0.08), (cx + s * 0.36, top + s * 0.08), (cx - s * 0.45, top - s * 0.4)], fill=RED)
    d.rectangle([cx - s * 0.4, top + s * 0.02, cx + s * 0.4, top + s * 0.14], fill=WHITE)
    d.ellipse([cx - s * 0.55, top - s * 0.48, cx - s * 0.38, top - s * 0.31], fill=WHITE)


def _p_oni(d, h, t):
    cx, top, s = h["cx"], h["top"], h["s"]
    for sx in (-1, 1):
        d.polygon([(cx + sx * s * 0.15, top + s * 0.08), (cx + sx * s * 0.3, top + s * 0.08), (cx + sx * s * 0.26, top - s * 0.25)], fill=YEL, outline=BROWN)
    d.rectangle([cx - s * 0.4, top + s * 0.05, cx + s * 0.4, top + s * 0.11], fill=(220, 180, 60))


def _p_halo(d, h, t):
    cx, top, s = h["cx"], h["top"] - h["s"] * 0.15 + math.sin(t * 3) * 6, h["s"]
    d.ellipse([cx - s * 0.3, top - s * 0.06, cx + s * 0.3, top + s * 0.06], outline=YEL, width=int(s * 0.05))
    for sx in (-1, 1):   # 羽
        d.ellipse([h["cx"] + sx * s * 0.45 - s * 0.18, h["eye"] - s * 0.15, h["cx"] + sx * s * 0.45 + s * 0.18, h["eye"] + s * 0.15], fill=WHITE, outline=GRAY)


def _p_devil(d, h, t):
    cx, top, s = h["cx"], h["top"], h["s"]
    for sx in (-1, 1):
        d.polygon([(cx + sx * s * 0.18, top + s * 0.1), (cx + sx * s * 0.32, top + s * 0.08), (cx + sx * s * 0.36, top - s * 0.18)], fill=(120, 30, 60))
    tx = cx + s * 0.5
    d.line([cx + s * 0.35, h["g"] - s * 0.15, tx, h["g"] - s * 0.4 + math.sin(t * 6) * 15], fill=(120, 30, 60), width=8)
    d.polygon([(tx - 15, h["g"] - s * 0.45), (tx + 25, h["g"] - s * 0.42), (tx, h["g"] - s * 0.3)], fill=(120, 30, 60))


def _p_chonmage(d, h, t):
    cx, top, s = h["cx"], h["top"], h["s"]
    d.rounded_rectangle([cx - s * 0.05, top - s * 0.22, cx + s * 0.25, top - s * 0.1], 10, fill=BLACK)
    d.line([cx - s * 0.02, top - s * 0.1, cx - s * 0.02, top + s * 0.03], fill=BLACK, width=10)


def _p_glasses(d, h, t):
    cx, ey, s = h["cx"], h["eye"], h["s"]
    for sx in (-1, 1):
        d.ellipse([cx + sx * s * 0.17 - s * 0.12, ey - s * 0.1, cx + sx * s * 0.17 + s * 0.12, ey + s * 0.1], outline=BLACK, width=6)
    d.line([cx - s * 0.05, ey, cx + s * 0.05, ey], fill=BLACK, width=6)
    if int(t * 3) % 2 == 0:
        sparkle(d, cx + s * 0.26, ey - s * 0.06, s * 0.05, WHITE)


def _p_mustache(d, h, t):
    cx, my, s = h["cx"], h["mouth"] - h["s"] * 0.03, h["s"]
    for sx in (-1, 1):
        d.chord([cx + (0 if sx > 0 else -s * 0.25), my - s * 0.06, cx + (s * 0.25 if sx > 0 else 0), my + s * 0.08], 180, 360, fill=BLACK)


def _p_bowtie(d, h, t):
    cx, y, s = h["cx"], h["g"] - h["s"] * 0.02, h["s"]
    d.polygon([(cx, y), (cx - s * 0.16, y - s * 0.08), (cx - s * 0.16, y + s * 0.08)], fill=RED)
    d.polygon([(cx, y), (cx + s * 0.16, y - s * 0.08), (cx + s * 0.16, y + s * 0.08)], fill=RED)


def _p_eyepatch(d, h, t):
    cx, ey, s = h["cx"] + h["s"] * 0.17, h["eye"], h["s"]
    d.line([h["cx"] - s * 0.45, h["top"] + s * 0.25, h["cx"] + s * 0.45, ey - s * 0.12], fill=BLACK, width=5)
    d.ellipse([cx - s * 0.1, ey - s * 0.09, cx + s * 0.1, ey + s * 0.09], fill=BLACK)


def _p_headphones(d, h, t):
    cx, top, ey, s = h["cx"], h["top"], h["eye"], h["s"]
    d.arc([cx - s * 0.5, top - s * 0.12, cx + s * 0.5, ey + s * 0.4], 180, 360, fill=BLACK, width=int(s * 0.05))
    for sx in (-1, 1):
        d.rounded_rectangle([cx + sx * s * 0.5 - s * 0.08, ey - s * 0.1, cx + sx * s * 0.5 + s * 0.08, ey + s * 0.14], 12, fill=(240, 80, 120))
    d.text((cx + s * 0.55, top - s * 0.2 - (t * 60 % 40)), "♪", font=font(int(s * 0.2)), fill=COCOA)


def _p_flowers(d, h, t):
    cx, top, s = h["cx"], h["top"] + h["s"] * 0.06, h["s"]
    for i in range(7):
        x = cx - s * 0.36 + i * s * 0.12
        col = [(255, 140, 180), (255, 230, 120), (190, 160, 255)][i % 3]
        d.ellipse([x - s * 0.06, top - s * 0.06, x + s * 0.06, top + s * 0.06], fill=col)
        d.ellipse([x - s * 0.02, top - s * 0.02, x + s * 0.02, top + s * 0.02], fill=YEL)


def _p_ninja(d, h, t):
    cx, ey, s, top = h["cx"], h["eye"], h["s"], h["top"]
    d.chord([cx - s * 0.5, top - s * 0.02, cx + s * 0.5, ey + s * 0.35], 180, 360, fill=(40, 40, 60))
    d.rectangle([cx - s * 0.5, ey + s * 0.08, cx + s * 0.5, h["g"] - s * 0.02], fill=(40, 40, 60))
    d.line([cx + s * 0.45, top + s * 0.2, cx + s * 0.7, top + s * 0.1 + math.sin(t * 9) * 10], fill=(40, 40, 60), width=12)


def _p_cowboy(d, h, t):
    cx, top, s = h["cx"], h["top"], h["s"]
    d.ellipse([cx - s * 0.6, top + s * 0.0, cx + s * 0.6, top + s * 0.14], fill=BROWN)
    d.rounded_rectangle([cx - s * 0.27, top - s * 0.28, cx + s * 0.27, top + s * 0.06], 20, fill=(170, 115, 70))


def _p_beret(d, h, t):
    cx, top, s = h["cx"] + h["s"] * 0.1, h["top"], h["s"]
    d.ellipse([cx - s * 0.36, top - s * 0.12, cx + s * 0.32, top + s * 0.1], fill=(200, 40, 70))
    d.line([cx, top - s * 0.12, cx, top - s * 0.2], fill=(200, 40, 70), width=6)
    d.rectangle([h["cx"] + s * 0.42, h["g"] - s * 0.5, h["cx"] + s * 0.7, h["g"] - s * 0.15], fill=(250, 245, 230), outline=BROWN, width=3)
    for i, c in enumerate([(240, 90, 90), (90, 160, 240), (250, 210, 80)]):
        d.ellipse([h["cx"] + s * (0.47 + i * 0.07), h["g"] - s * 0.4, h["cx"] + s * (0.52 + i * 0.07), h["g"] - s * 0.35], fill=c)


def _p_gakusei(d, h, t):
    cx, top, s = h["cx"], h["top"], h["s"]
    d.rectangle([cx - s * 0.3, top - s * 0.18, cx + s * 0.3, top + s * 0.06], fill=BLACK)
    d.ellipse([cx - s * 0.05, top - s * 0.1, cx + s * 0.05, top - s * 0.0], fill=YEL)
    d.chord([cx - s * 0.3, top - s * 0.0, cx + s * 0.3, top + s * 0.14], 0, 180, fill=(20, 20, 20))


def _p_police(d, h, t):
    cx, top, s = h["cx"], h["top"], h["s"]
    d.polygon([(cx - s * 0.35, top - s * 0.18), (cx + s * 0.35, top - s * 0.18), (cx + s * 0.3, top + s * 0.06), (cx - s * 0.3, top + s * 0.06)], fill=(30, 50, 120))
    d.chord([cx - s * 0.3, top - s * 0.0, cx + s * 0.3, top + s * 0.14], 0, 180, fill=BLACK)
    sparkle(d, cx, top - s * 0.07, s * 0.05, YEL)


def _p_detective(d, h, t):
    cx, top, s = h["cx"], h["top"], h["s"]
    d.chord([cx - s * 0.36, top - s * 0.2, cx + s * 0.36, top + s * 0.25], 180, 360, fill=(140, 110, 70))
    for sx in (-1, 1):
        d.polygon([(cx + sx * s * 0.3, top + s * 0.02), (cx + sx * s * 0.5, top + s * 0.05), (cx + sx * s * 0.32, top - s * 0.06)], fill=(140, 110, 70))
    mx, my = cx + s * 0.08, h["mouth"]
    d.line([mx, my, mx + s * 0.25, my + s * 0.04], fill=BROWN, width=8)
    d.rectangle([mx + s * 0.22, my - s * 0.06, mx + s * 0.32, my + s * 0.06], fill=BROWN)
    for i in range(3):
        yy = my - s * 0.15 - ((t * 80 + i * 30) % 90)
        d.ellipse([mx + s * 0.25, yy, mx + s * 0.31, yy + s * 0.06], fill=(220, 220, 220))


def _p_prince(d, h, t):
    cx, top, s = h["cx"], h["top"] - h["s"] * 0.05, h["s"]
    d.polygon([(cx - s * 0.2, top + s * 0.08), (cx - s * 0.2, top - s * 0.06), (cx - s * 0.1, top + s * 0.02), (cx, top - s * 0.1),
               (cx + s * 0.1, top + s * 0.02), (cx + s * 0.2, top - s * 0.06), (cx + s * 0.2, top + s * 0.08)], fill=YEL)
    d.text((h["cx"] + s * 0.4, h["eye"] - s * 0.3), "♥", font=font(int(s * 0.2)), fill=RED)
    d.line([h["cx"] - s * 0.55, h["g"] - s * 0.3, h["cx"] - s * 0.4, h["g"] - s * 0.6], fill=GREEN, width=6)
    d.ellipse([h["cx"] - s * 0.48, h["g"] - s * 0.72, h["cx"] - s * 0.32, h["g"] - s * 0.56], fill=RED)


def _p_hardhat(d, h, t):
    cx, top, s = h["cx"], h["top"], h["s"]
    d.chord([cx - s * 0.36, top - s * 0.22, cx + s * 0.36, top + s * 0.25], 180, 360, fill=YEL, outline=(180, 140, 30), width=3)
    d.rectangle([cx - s * 0.45, top + s * 0.0, cx + s * 0.45, top + s * 0.06], fill=(230, 180, 40))
    d.text((cx - s * 0.1, top - s * 0.18), "安全", font=font(int(s * 0.1)), fill=(30, 120, 60))


def _p_party(d, h, t):
    cx, top, s = h["cx"] + h["s"] * 0.1, h["top"], h["s"]
    d.polygon([(cx - s * 0.18, top + s * 0.06), (cx + s * 0.18, top + s * 0.06), (cx, top - s * 0.42)], fill=(80, 190, 255))
    for i in range(4):
        d.line([cx - s * 0.14 + i * s * 0.07, top - s * 0.05 - i * s * 0.08, cx - s * 0.06 + i * s * 0.07, top - s * 0.05 - i * s * 0.08], fill=YEL, width=6)
    d.ellipse([cx - s * 0.05, top - s * 0.5, cx + s * 0.05, top - s * 0.4], fill=PINK)


def _p_bunny(d, h, t):
    cx, top, s = h["cx"], h["top"], h["s"]
    for sx in (-1, 1):
        ang = sx * 0.15 + math.sin(t * 5 + sx) * 0.06
        x = cx + sx * s * 0.18
        d.ellipse([x - s * 0.08, top - s * 0.55, x + s * 0.08, top + s * 0.05], fill=WHITE, outline=COCOA, width=4)
        d.ellipse([x - s * 0.04, top - s * 0.45, x + s * 0.04, top - s * 0.02], fill=(255, 180, 200))


def _p_bear(d, h, t):
    cx, top, s = h["cx"], h["top"], h["s"]
    for sx in (-1, 1):
        x = cx + sx * s * 0.33
        d.ellipse([x - s * 0.13, top - s * 0.1, x + s * 0.13, top + s * 0.16], fill=BROWN)
        d.ellipse([x - s * 0.07, top - s * 0.04, x + s * 0.07, top + s * 0.1], fill=(230, 190, 150))


def _p_mortar(d, h, t):
    cx, top, s = h["cx"], h["top"], h["s"]
    d.polygon([(cx - s * 0.42, top - s * 0.1), (cx, top - s * 0.24), (cx + s * 0.42, top - s * 0.1), (cx, top + s * 0.04)], fill=BLACK)
    d.rectangle([cx - s * 0.22, top - s * 0.06, cx + s * 0.22, top + s * 0.08], fill=BLACK)
    d.line([cx, top - s * 0.12, cx + s * 0.35, top + s * 0.1], fill=YEL, width=5)


COSTUMES = [
    # name, 日本語, slot, 小道具, 決めの文字, セリフ, 声, 背景の色
    ("chef", "シェフ", "reveal", _p_chef, "ボナペティ！", "……本日のおすすめは。正解の、{a}だ。", "whisper", None),
    ("wizard", "魔法使い", "reveal", _p_wizard, "魔法発動！", "……魔法で、答えを出そう。{a}。", "whisper", (60, 30, 90)),
    ("cap", "野球帽", "after", _p_cap, "かっとばせ！", "……今のは、場外ホームランだ。", "normal", None),
    ("hachimaki", "ハチマキ", "after", _p_hachimaki, "気合い！", "……気合い、入れていけ。", "shout", None),
    ("ribbon", "リボン", "after", _p_ribbon, "かわいい？", "……似合う、だろう？", "whisper", None),
    ("straw", "麦わら帽子", "after", _p_straw, "夏だ！", "……夏、だな。", "calm", (255, 240, 180)),
    ("nightcap", "ナイトキャップ", "after", _p_nightcap, "おやすみ…", "……おやすみ。……あ、まだ起きてた。", "whisper", (40, 50, 100)),
    ("santa", "サンタ", "reveal", _p_santa, "メリー正解！", "……プレゼントだ。正解は、{a}。", "normal", None),
    ("oni", "鬼", "after", _p_oni, "がおー", "……悪い子は、いねえか。", "shout", None),
    ("angel", "天使", "reveal", _p_halo, "天のお告げ", "……天からの、答えだ。{a}。", "whisper", (255, 250, 220)),
    ("devil", "小悪魔", "after", _p_devil, "ふふふ…", "……ふふ。ちょっと、悪いこと考えた。", "whisper", (90, 40, 70)),
    ("chonmage", "ちょんまげ", "reveal", _p_chonmage, "ござる！", "……正解は、{a}で、ござる。", "normal", None),
    ("glasses", "メガネ", "reveal", _p_glasses, "クイッ", "……データによると。正解は、{a}。", "calm", None),
    ("mustache", "ヒゲ", "after", _p_mustache, "ダンディ", "……ダンディ、だろう？", "whisper", None),
    ("bowtie", "蝶ネクタイ", "after", _p_bowtie, "今夜はパーティー", "……今夜は、パーティーだ。", "calm", None),
    ("eyepatch", "眼帯", "after", _p_eyepatch, "右目がうずく", "……くっ、右目が、うずく。", "whisper", None),
    ("headphones", "ヘッドホン", "after", _p_headphones, "ノリノリ♪", "……いい曲だ。", "calm", None),
    ("flowers", "花かんむり", "after", _p_flowers, "春が来た", "……春、来たな。", "calm", (255, 235, 245)),
    ("ninja", "忍者", "reveal", _p_ninja, "ニンニン", "……ニンニン。正解は、{a}。", "whisper", (60, 60, 80)),
    ("cowboy", "カウボーイ", "after", _p_cowboy, "ヒーハー！", "……ここは、俺の荒野だ。", "normal", (240, 200, 140)),
    ("beret", "画家", "after", _p_beret, "芸術だ", "……今日の作品は、これだ。", "calm", None),
    ("gakusei", "学生帽", "after", _p_gakusei, "押忍！", "……押忍。", "shout", None),
    ("police", "おまわりさん", "after", _p_police, "ちょっと署まで", "……ちょっと、署まで来てもらおうか。", "normal", None),
    ("detective", "名探偵", "reveal", _p_detective, "推理完了", "……推理するまでもない。正解は、{a}。", "whisper", (60, 50, 40)),
    ("prince", "王子様", "after", _p_prince, "迎えに来たよ", "……姫。迎えに、来たよ。", "whisper", (255, 230, 240)),
    ("hardhat", "工事中", "after", _p_hardhat, "脳内工事中", "……ただいま、脳内を、工事中。", "normal", None),
    ("partyhat", "パーティー帽", "after", _p_party, "おめでとう！", "……おめでとう。……何がとは、言わない。", "normal", None),
    ("bunny", "うさ耳", "after", _p_bunny, "ぴょん", "……ぴょん。", "whisper", None),
    ("bear", "くま耳", "after", _p_bear, "がおー", "……がおー。", "normal", None),
    ("mortar", "博士帽", "reveal", _p_mortar, "博士の答え", "……博士として、言おう。正解は、{a}。", "calm", None),
]


def make_costume(name, jp, slot, prop, word, line, style, bg):
    class Costume:
        def audio(self, info, rng):
            v = voice(info, line, style)
            return mix((0, sfx_fall(0.35)), (0.35, sfx_pop() * 2), (0.6, v)), dict(word=word)

        def render(self, frame, tl, p, ctx):
            if bg:
                frame = tint(frame, bg, 0.35)
            s = int(ctx["size"] * 1.25)
            cx, g = ctx["cx"], ctx["ground"]
            sp = char(ctx, ctx["t"], "smug", s)
            place(frame, sp, cx, g, s)
            d = ImageDraw.Draw(frame)
            k = ease_out(tl / 0.35)
            h = head(ctx, s, cx, g - (1 - k) * 900)
            prop(d, h, tl)
            if tl > 0.4:
                paste_c(frame, stamp(p["word"], 110, PINK, WHITE, angle=-6, max_w=600), *STAMP, ease_out((tl - 0.4) / 0.15))
            return frame
    return Costume()


for spec in COSTUMES:
    reg(spec[0], spec[2], spec[1], make_costume(*spec))


# ============================================================
# 2) mochi：ドロンとおもち・食べ物などに変身（22）
# ============================================================
def _m_sanshoku(d, cx, g, s):
    d.line([cx, g + s * 0.1, cx, g - s * 1.5], fill=(200, 170, 120), width=10)
    for i, col in enumerate([(130, 190, 110), WHITE, (255, 170, 190)]):
        y = g - s * 0.25 - i * s * 0.42
        d.ellipse([cx - s * 0.24, y - s * 0.22, cx + s * 0.24, y + s * 0.22], fill=col, outline=COCOA, width=4)
    return g - s * 1.07


def _m_daifuku(d, cx, g, s, col=WHITE, top=None):
    d.ellipse([cx - s * 0.5, g - s * 0.75, cx + s * 0.5, g], fill=col, outline=COCOA, width=5)
    for i in range(12):
        x, y = cx + (i * 37 % 60 - 30) * s / 120, g - s * (0.2 + (i * 53 % 40) / 100)
        d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(235, 235, 235))
    if top:
        top(d, cx, g, s)
    return g - s * 0.4


def _m_ichigo(d, cx, g, s):
    def strawberry(d, cx, g, s):
        d.polygon([(cx - s * 0.15, g - s * 0.72), (cx + s * 0.15, g - s * 0.72), (cx, g - s * 0.98)], fill=RED)
        d.rectangle([cx - s * 0.08, g - s * 0.98, cx + s * 0.08, g - s * 0.94], fill=GREEN)
    return _m_daifuku(d, cx, g, s, top=strawberry)


def _m_sakura(d, cx, g, s):
    d.ellipse([cx - s * 0.55, g - s * 0.7, cx + s * 0.55, g], fill=(255, 190, 205), outline=COCOA, width=5)
    d.chord([cx - s * 0.65, g - s * 0.55, cx + s * 0.05, g + s * 0.05], 90, 270, fill=(120, 170, 90))
    return g - s * 0.38


def _m_kashiwa(d, cx, g, s):
    d.ellipse([cx - s * 0.5, g - s * 0.65, cx + s * 0.5, g], fill=WHITE, outline=COCOA, width=5)
    d.chord([cx - s * 0.62, g - s * 0.75, cx + s * 0.62, g + s * 0.1], 200, 340, fill=(90, 140, 70))
    return g - s * 0.3


def _m_yomogi(d, cx, g, s):
    return _m_daifuku(d, cx, g, s, col=(130, 175, 110))


def _m_kagami(d, cx, g, s):
    d.rectangle([cx - s * 0.6, g - s * 0.12, cx + s * 0.6, g + s * 0.02], fill=(230, 210, 160))
    d.ellipse([cx - s * 0.55, g - s * 0.55, cx + s * 0.55, g - s * 0.05], fill=WHITE, outline=COCOA, width=5)
    d.ellipse([cx - s * 0.4, g - s * 0.9, cx + s * 0.4, g - s * 0.45], fill=WHITE, outline=COCOA, width=5)
    d.ellipse([cx - s * 0.16, g - s * 1.15, cx + s * 0.16, g - s * 0.85], fill=ORANGE)
    return g - s * 0.7


def _m_oshiruko(d, cx, g, s):
    d.chord([cx - s * 0.7, g - s * 0.7, cx + s * 0.7, g + s * 0.3], 0, 180, fill=(170, 40, 50))
    d.ellipse([cx - s * 0.7, g - s * 0.32, cx + s * 0.7, g - s * 0.08], fill=(120, 40, 50))
    d.ellipse([cx - s * 0.3, g - s * 0.55, cx + s * 0.3, g - s * 0.15], fill=WHITE, outline=COCOA, width=4)
    return g - s * 0.38


def _m_isobe(d, cx, g, s):
    d.rounded_rectangle([cx - s * 0.5, g - s * 0.7, cx + s * 0.5, g], 30, fill=(240, 220, 180), outline=COCOA, width=5)
    d.rectangle([cx - s * 0.52, g - s * 0.32, cx + s * 0.52, g - s * 0.05], fill=(30, 50, 40))
    return g - s * 0.5


def _m_shiratama(d, cx, g, s):
    for i, (dx, dy) in enumerate([(-0.4, 0), (0, 0), (0.4, 0), (-0.2, -0.32), (0.2, -0.32)]):
        x, y = cx + dx * s, g - s * 0.17 + dy * s
        d.ellipse([x - s * 0.18, y - s * 0.17, x + s * 0.18, y + s * 0.17], fill=WHITE, outline=COCOA, width=3)
    return g - s * 0.5


def _m_warabi(d, cx, g, s):
    d.ellipse([cx - s * 0.5, g - s * 0.65, cx + s * 0.5, g], fill=(230, 225, 200), outline=(190, 170, 120), width=4)
    for i in range(30):
        x, y = cx + ((i * 47) % 90 - 45) * s / 100, g - s * (0.1 + (i * 31 % 55) / 100)
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(214, 170, 90))
    return g - s * 0.35


def _m_ohagi(d, cx, g, s):
    d.ellipse([cx - s * 0.5, g - s * 0.7, cx + s * 0.5, g], fill=(110, 40, 50), outline=(60, 20, 30), width=5)
    for i in range(20):
        x, y = cx + ((i * 41) % 80 - 40) * s / 100, g - s * (0.1 + (i * 29 % 55) / 100)
        d.ellipse([x - 6, y - 4, x + 6, y + 4], fill=(140, 60, 70))
    return g - s * 0.4


def _m_tsukimi(d, cx, g, s):
    for row, n in enumerate((3, 2, 1)):
        for i in range(n):
            x = cx + (i - (n - 1) / 2) * s * 0.36
            y = g - s * 0.18 - row * s * 0.3
            d.ellipse([x - s * 0.18, y - s * 0.17, x + s * 0.18, y + s * 0.17], fill=WHITE, outline=COCOA, width=3)
    d.ellipse([cx + s * 0.5, g - s * 1.6, cx + s * 1.0, g - s * 1.1], fill=YEL)
    return g - s * 0.78


def _m_mitarashi(d, cx, g, s):
    d.line([cx, g + s * 0.1, cx, g - s * 1.5], fill=(200, 170, 120), width=10)
    for i in range(4):
        y = g - s * 0.25 - i * s * 0.32
        d.ellipse([cx - s * 0.2, y - s * 0.17, cx + s * 0.2, y + s * 0.17], fill=(190, 120, 50), outline=(120, 70, 30), width=3)
    return g - s * 0.89


def _m_zouni(d, cx, g, s):
    d.chord([cx - s * 0.7, g - s * 0.7, cx + s * 0.7, g + s * 0.3], 0, 180, fill=(180, 40, 40))
    d.ellipse([cx - s * 0.7, g - s * 0.32, cx + s * 0.7, g - s * 0.08], fill=(240, 220, 170))
    d.rounded_rectangle([cx - s * 0.3, g - s * 0.5, cx + s * 0.3, g - s * 0.15], 18, fill=WHITE, outline=COCOA, width=4)
    d.ellipse([cx + s * 0.35, g - s * 0.3, cx + s * 0.55, g - s * 0.18], fill=(80, 150, 70))
    return g - s * 0.33


def _m_snowball(d, cx, g, s):
    d.ellipse([cx - s * 0.5, g - s * 0.95, cx + s * 0.5, g], fill=(245, 250, 255), outline=(180, 200, 220), width=4)
    return g - s * 0.55


def _m_bowling(d, cx, g, s):
    d.ellipse([cx - s * 0.5, g - s * 0.95, cx + s * 0.5, g], fill=(40, 40, 120))
    for dx, dy in ((-0.1, -0.75), (0.08, -0.78), (0, -0.62)):
        d.ellipse([cx + dx * s - 10, g + dy * s - 10, cx + dx * s + 10, g + dy * s + 10], fill=BLACK)
    return g - s * 0.4


def _m_saturn(d, cx, g, s):
    d.ellipse([cx - s * 0.45, g - s * 0.95, cx + s * 0.45, g - s * 0.05], fill=(240, 200, 130))
    d.ellipse([cx - s * 0.85, g - s * 0.6, cx + s * 0.85, g - s * 0.4], outline=(200, 160, 100), width=14)
    return g - s * 0.55


def _m_bulb(d, cx, g, s):
    for i in range(8):
        a = i * math.pi / 4
        d.line([cx + math.cos(a) * s * 0.6, g - s * 0.75 + math.sin(a) * s * 0.6, cx + math.cos(a) * s * 0.8, g - s * 0.75 + math.sin(a) * s * 0.8], fill=YEL, width=8)
    d.ellipse([cx - s * 0.45, g - s * 1.2, cx + s * 0.45, g - s * 0.3], fill=(255, 245, 170), outline=(200, 180, 80), width=4)
    d.rectangle([cx - s * 0.18, g - s * 0.32, cx + s * 0.18, g], fill=GRAY)
    return g - s * 0.8


def _m_signal(d, cx, g, s):
    d.rounded_rectangle([cx - s * 0.75, g - s * 0.6, cx + s * 0.75, g - s * 0.05], 30, fill=(50, 50, 60))
    for i, col in enumerate([(60, 200, 120), YEL, RED]):
        x = cx + (i - 1) * s * 0.48
        d.ellipse([x - s * 0.2, g - s * 0.53, x + s * 0.2, g - s * 0.12], fill=col)
    return g - s * 0.36


def _m_medamayaki(d, cx, g, s):
    d.ellipse([cx - s * 0.75, g - s * 0.35, cx + s * 0.75, g + s * 0.05], fill=WHITE, outline=(220, 220, 220), width=3)
    d.ellipse([cx - s * 0.3, g - s * 0.45, cx + s * 0.3, g - s * 0.0], fill=(255, 200, 40))
    return g - s * 0.25


def _m_onigiri(d, cx, g, s):
    d.polygon([(cx - s * 0.55, g), (cx + s * 0.55, g), (cx, g - s * 0.95)], fill=WHITE, outline=COCOA)
    d.rectangle([cx - s * 0.3, g - s * 0.3, cx + s * 0.3, g], fill=(30, 50, 40))
    return g - s * 0.5


MOCHI = [
    ("m_sanshoku", "三色団子", _m_sanshoku, "……三色に、なってみた。"),
    ("m_daifuku", "大福", _m_daifuku, "……中身は、あんこだ。"),
    ("m_ichigo", "いちご大福", _m_ichigo, "……甘ずっぱい、だろう？"),
    ("m_sakura", "桜もち", _m_sakura, "……葉っぱごと、食べる派か？"),
    ("m_kashiwa", "柏もち", _m_kashiwa, "……葉っぱは、食べるな。"),
    ("m_yomogi", "よもぎもち", _m_yomogi, "……ちょっと、大人の味だ。"),
    ("m_kagami", "鏡もち", _m_kagami, "……あけまして、正解。"),
    ("m_oshiruko", "おしるこ", _m_oshiruko, "……あったまるだろう？"),
    ("m_isobe", "磯辺焼き", _m_isobe, "……のり、巻いてみた。"),
    ("m_shiratama", "白玉", _m_shiratama, "……分かれてみた。"),
    ("m_warabi", "わらびもち", _m_warabi, "……ぷるぷる、だ。"),
    ("m_ohagi", "おはぎ", _m_ohagi, "……裏返った、だけだ。"),
    ("m_tsukimi", "月見だんご", _m_tsukimi, "……月が、きれいだな。"),
    ("m_mitarashi", "みたらし団子", _m_mitarashi, "……たれ、かけてみた。"),
    ("m_zouni", "お雑煮", _m_zouni, "……出汁が、しみる。"),
    ("m_snowball", "雪玉", _m_snowball, "……冷たい、だろう？"),
    ("m_bowling", "ボウリングの玉", _m_bowling, "……ストライク、狙う。"),
    ("m_saturn", "土星", _m_saturn, "……輪っか、つけてみた。"),
    ("m_bulb", "電球", _m_bulb, "……ひらめいた。"),
    ("m_signal", "信号機", _m_signal, "……今は、青だ。"),
    ("m_medamayaki", "目玉焼き", _m_medamayaki, "……半熟、だ。"),
    ("m_onigiri", "おにぎり", _m_onigiri, "……具は、ひみつだ。"),
]


def make_mochi(name, jp, drawer, line):
    class Mochi:
        def audio(self, info, rng):
            v = voice(info, line, rng.choice(["whisper", "calm"]))
            return mix((0, sfx_whoosh(0.3)), (0.25, sfx_pop() * 2), (0.6, v)), dict(jp=jp)

        def render(self, frame, tl, p, ctx):
            d = ImageDraw.Draw(frame)
            cx, g, s = ctx["cx"], ctx["ground"], int(ctx["size"] * 1.1)
            if tl < 0.3:
                place(frame, char(ctx, ctx["t"], "think", s), cx, g, s)
                poof(d, cx, g - s * 0.4, tl / 0.3)
                return frame
            fy = drawer(d, cx, g, s)
            face(d, cx, fy, s * 0.8, "happy" if int(tl * 2) % 3 else "dot")
            if tl < 0.55:
                poof(d, cx, g - s * 0.4, 1 - (tl - 0.3) / 0.25)
            paste_c(frame, stamp(f"{p['jp']}になった", 96, COCOA, WHITE, angle=-5, max_w=600), *STAMP)
            return frame
    return Mochi()


for name, jp, drawer, line in MOCHI:
    reg(name, "after", f"{jp}に変身", make_mochi(name, jp, drawer, line))


# ============================================================
# 3) drop：何かが降ってくる（14）
# ============================================================
def _o_pot(d, x, y, s):
    d.polygon([(x - s * 0.3, y - s * 0.4), (x + s * 0.3, y - s * 0.4), (x + s * 0.22, y), (x - s * 0.22, y)], fill=(200, 110, 70))
    d.ellipse([x - s * 0.2, y - s * 0.75, x + s * 0.2, y - s * 0.4], fill=GREEN)


def _o_meteor(d, x, y, s):
    d.polygon([(x - s * 0.1, y - s * 0.3), (x + s * 0.6, y - s * 1.2), (x + s * 0.2, y - s * 0.1)], fill=(255, 160, 60))
    d.ellipse([x - s * 0.35, y - s * 0.6, x + s * 0.35, y + s * 0.05], fill=(110, 90, 80))


def _o_tofu(d, x, y, s):
    d.rectangle([x - s * 0.35, y - s * 0.45, x + s * 0.35, y], fill=(252, 250, 240), outline=(210, 210, 200), width=3)


def _o_konnyaku(d, x, y, s):
    d.rectangle([x - s * 0.35, y - s * 0.4, x + s * 0.35, y], fill=(120, 115, 120))
    for i in range(10):
        d.ellipse([x - s * 0.3 + i * 18 % (s * 0.6), y - s * 0.35 + i * 23 % (s * 0.3), x - s * 0.28 + i * 18 % (s * 0.6), y - s * 0.33 + i * 23 % (s * 0.3)], fill=(80, 80, 80))


def _o_harisen(d, x, y, s):
    for i in range(7):
        a = -0.7 + i * 0.23
        d.polygon([(x, y), (x + math.cos(a) * s * 0.9, y - s * 0.5 + math.sin(a) * s * 0.9), (x + math.cos(a + 0.2) * s * 0.9, y - s * 0.5 + math.sin(a + 0.2) * s * 0.9)],
                  fill=(250, 245, 230) if i % 2 else (230, 220, 200), outline=GRAY)


def _o_eraser(d, x, y, s):
    d.rectangle([x - s * 0.55, y - s * 0.4, x + s * 0.55, y], fill=WHITE, outline=GRAY, width=3)
    d.rectangle([x - s * 0.3, y - s * 0.4, x + s * 0.55, y], fill=(80, 130, 220))
    d.text((x - s * 0.15, y - s * 0.3), "MONO?", font=font(int(s * 0.14)), fill=WHITE)


def _o_maneki(d, x, y, s):
    d.ellipse([x - s * 0.35, y - s * 0.6, x + s * 0.35, y], fill=WHITE, outline=COCOA, width=4)
    d.ellipse([x - s * 0.3, y - s * 1.0, x + s * 0.3, y - s * 0.5], fill=WHITE, outline=COCOA, width=4)
    d.ellipse([x + s * 0.2, y - s * 1.2, x + s * 0.42, y - s * 0.95], fill=WHITE, outline=COCOA, width=4)
    d.ellipse([x - s * 0.1, y - s * 0.45, x + s * 0.1, y - s * 0.3], fill=YEL)


def _o_safe(d, x, y, s):
    d.rectangle([x - s * 0.5, y - s * 0.8, x + s * 0.5, y], fill=(70, 70, 80))
    d.ellipse([x - s * 0.15, y - s * 0.55, x + s * 0.15, y - s * 0.25], outline=GRAY, width=8)
    d.text((x - s * 0.3, y - s * 0.78), "100t", font=font(int(s * 0.14)), fill=WHITE)


def _o_piano(d, x, y, s):
    d.rectangle([x - s * 0.7, y - s * 0.7, x + s * 0.7, y - s * 0.2], fill=BLACK)
    for i in range(14):
        d.rectangle([x - s * 0.7 + i * s * 0.1, y - s * 0.2, x - s * 0.62 + i * s * 0.1, y], fill=WHITE, outline=BLACK)


def _o_dumbbell(d, x, y, s):
    d.rectangle([x - s * 0.5, y - s * 0.17, x + s * 0.5, y - s * 0.1], fill=GRAY)
    for sx in (-1, 1):
        d.rectangle([x + sx * s * 0.45 - s * 0.1, y - s * 0.35, x + sx * s * 0.45 + s * 0.1, y + s * 0.08], fill=(60, 60, 70))
    d.text((x - s * 0.12, y - s * 0.55), "50kg", font=font(int(s * 0.14)), fill=COCOA)


def _o_suika(d, x, y, s):
    d.ellipse([x - s * 0.45, y - s * 0.8, x + s * 0.45, y], fill=(60, 160, 70))
    for i in range(5):
        d.arc([x - s * 0.45 + i * s * 0.15, y - s * 0.8, x - s * 0.2 + i * s * 0.15, y], 90, 270, fill=(20, 80, 30), width=6)


def _o_pillow(d, x, y, s):
    d.rounded_rectangle([x - s * 0.55, y - s * 0.35, x + s * 0.55, y], 40, fill=(245, 245, 255), outline=(180, 180, 220), width=4)


def _o_kettle(d, x, y, s):
    d.ellipse([x - s * 0.4, y - s * 0.6, x + s * 0.4, y], fill=(200, 200, 210), outline=GRAY, width=4)
    d.line([x + s * 0.35, y - s * 0.35, x + s * 0.65, y - s * 0.6], fill=(200, 200, 210), width=20)
    d.arc([x - s * 0.3, y - s * 0.95, x + s * 0.3, y - s * 0.4], 180, 360, fill=BLACK, width=8)


def _o_dict(d, x, y, s):
    d.rectangle([x - s * 0.5, y - s * 0.35, x + s * 0.5, y], fill=(150, 40, 50), outline=(90, 20, 30), width=4)
    d.text((x - s * 0.25, y - s * 0.3), "辞書", font=font(int(s * 0.22)), fill=YEL)


DROPS = [
    ("d_pot", "植木鉢", _o_pot, "ゴンッ", "……植木鉢。……どこから。", "thud"),
    ("d_meteor", "隕石", _o_meteor, "ドカーン", "……今日の運勢、最悪だ。", "boom"),
    ("d_tofu", "豆腐", _o_tofu, "ぷにっ", "……豆腐で、よかった。", "soft"),
    ("d_konnyaku", "こんにゃく", _o_konnyaku, "ぷるん", "……ぷるぷる、する。", "soft"),
    ("d_harisen", "ハリセン", _o_harisen, "スパーン！", "……なんでやねん。", "slap"),
    ("d_eraser", "巨大消しゴム", _o_eraser, "ドスン", "……消されるところ、だった。", "thud"),
    ("d_maneki", "招き猫", _o_maneki, "コン", "……福が、来た。", "clang"),
    ("d_safe", "金庫", _o_safe, "ズドーン", "……お金は、入ってない。", "boom"),
    ("d_piano", "ピアノ", _o_piano, "ジャーン", "……いい音、だった。", "piano"),
    ("d_dumbbell", "鉄アレイ", _o_dumbbell, "ガシャーン", "……鍛えておいて、よかった。", "clang"),
    ("d_suika", "スイカ", _o_suika, "ボコッ", "……夏の、味がする。", "thud"),
    ("d_pillow", "枕", _o_pillow, "ぽふっ", "……ちょっと、寝る。", "soft"),
    ("d_kettle", "ヤカン", _o_kettle, "カーン", "……あつくなくて、よかった。", "clang"),
    ("d_dict", "辞書", _o_dict, "ドサッ", "……知識が、入ってきた。", "thud"),
]


def _impact(kind):
    return {"thud": sfx_don(), "boom": sfx_explosion(), "soft": sfx_boing(0.4, 260), "slap": _norm(noise(0.15) * np.exp(-_t(0.15) * 30), 0.9),
            "clang": sfx_tarai(), "piano": _norm(sum(np.sin(2 * np.pi * f * _t(1.5)) * np.exp(-_t(1.5) * 2) for f in (131, 165, 196, 247, 262)), 0.8)}[kind]


def make_drop(name, jp, drawer, word, line, kind):
    class Drop:
        def audio(self, info, rng):
            v = voice(info, line, "whisper")
            return mix((0, sfx_fall(0.5)), (0.5, _impact(kind)), (1.4, v)), dict(word=word)

        def render(self, frame, tl, p, ctx):
            d = ImageDraw.Draw(frame)
            s, cx, g = ctx["size"], ctx["cx"] + 60, ctx["ground"]
            top = g - s * 0.78
            hit = tl >= 0.5
            sp = char(ctx, ctx["t"], "deadpan" if hit else "happy")
            if hit and kind in ("thud", "boom", "clang"):
                sp = sp.resize((int(sp.width * 1.15), int(sp.height * 0.85)))
            place(frame, sp, cx, g, s)
            y = top if hit else -300 + (top + 300) * (tl / 0.5) ** 2
            if name == "d_harisen":
                ang_x = cx - s * 0.9 + (s * 0.6 if hit else s * 0.6 * tl / 0.5)
                drawer(d, ang_x, top + s * 0.3, s)
            else:
                drawer(d, cx, y, s * 0.9)
            if hit:
                for i in range(4):
                    a = tl * 5 + i * 1.57
                    sparkle(d, cx + math.cos(a) * s * 0.6, top - s * 0.1 + math.sin(a) * s * 0.15, 24, YEL)
                paste_c(frame, stamp(p["word"], 120, COCOA, WHITE, angle=8, max_w=600), *STAMP)
                if tl < 0.7:
                    return shake(frame, 22, ctx["rng"])
            return frame
    return Drop()


for spec in DROPS:
    reg(spec[0], "after", f"{spec[1]}が降ってくる", make_drop(*spec))


# ============================================================
# 4) screen：番組・画面パロディ（30）
# ============================================================
def _frame_text(d, xy, text, size, fill, anchor="la"):
    d.text(xy, text, font=font(size), fill=fill, anchor=anchor)


def scr_news(im, d, tl, p, ctx):
    d.rectangle([0, 1300, W, 1520], fill=(200, 20, 30))
    d.rectangle([0, 1300, 260, 1520], fill=WHITE)
    _frame_text(d, (130, 1410), "速報", 80, (200, 20, 30), "mm")
    x = W - (tl * 600) % (W + 900)
    _frame_text(d, (x, 1410), f"ぷよみ、正解を発表「{p['ans']}」　関係者に衝撃", 64, WHITE, "lm")


def scr_rpg(im, d, tl, p, ctx):
    d.rectangle([0, 0, W, H], fill=BLACK)
    sp = char(ctx, ctx["t"], "smug", 380, shadow=False)
    place(im, sp, W / 2, 900, 380)
    d.rectangle([60, 1250, W - 60, 1700], outline=WHITE, width=8)
    msg = ["ぷよみが あらわれた！", f"ぷよみの こうげき！", f"せいかいは「{p['ans']}」！"][min(2, int(tl / 1.0))]
    _frame_text(d, (110, 1320), msg[:int((tl % 1.0) * 30) + 1], 60, WHITE)


def scr_ko(im, d, tl, p, ctx):
    d.rectangle([60, 120, 500, 170], fill=(240, 200, 40))
    d.rectangle([580, 120, 1020, 170], fill=(240, 200, 40) if tl < 0.6 else (80, 80, 80))
    _frame_text(d, (W / 2, 145), "VS", 50, WHITE, "mm")
    if tl > 0.6:
        paste_c(im, stamp("K.O.", 260, RED, WHITE, angle=-8), W / 2, 700, ease_out((tl - 0.6) / 0.2) + 0.05)


def scr_endroll(im, d, tl, p, ctx):
    d.rectangle([0, 0, W, H], fill=BLACK)
    lines = ["主演　ぷよみ", "声　VOICEVOX:青山龍星", "問題　ぷよみ", "撮影　ぷよみ", "ケータリング　おもち", "協力　あなた", "", "THE END"]
    for i, ln in enumerate(lines):
        y = H + 100 + i * 140 - tl * 500
        _frame_text(d, (W / 2, y), ln, 60, WHITE, "mm")


def scr_silent(im, d, tl, p, ctx):
    g = ImageOps.grayscale(im)
    im.paste(Image.merge("RGB", (g, g, g)))
    r = random.Random(int(tl * 12))
    for _ in range(6):
        x = r.uniform(0, W)
        d.line([x, 0, x + r.uniform(-20, 20), H], fill=(220, 220, 220), width=2)
    if int(tl * 1.5) % 2 == 1:
        d.rectangle([0, 0, W, H], fill=BLACK)
        d.rectangle([80, 700, W - 80, 1200], outline=WHITE, width=6)
        _frame_text(d, (W / 2, 950), "ぷよみ「……覚えたか？」", 64, WHITE, "mm")


def scr_cctv(im, d, tl, p, ctx):
    g = ImageOps.grayscale(im)
    im.paste(Image.merge("RGB", (g.point(lambda v: v * 0.7), g, g.point(lambda v: v * 0.7))))
    for y in range(0, H, 8):
        d.line([0, y, W, y], fill=(0, 0, 0), width=2)
    _frame_text(d, (40, 60), "CAM 03", 50, WHITE)
    _frame_text(d, (40, 120), f"2026/11/29 03:{int(tl * 7) % 60:02d}", 44, WHITE)
    if int(tl * 2) % 2 == 0:
        d.ellipse([W - 120, 60, W - 70, 110], fill=RED)


def scr_call(im, d, tl, p, ctx):
    d.rectangle([0, 0, W, H], fill=(30, 40, 60))
    sp = char(ctx, ctx["t"], "smug", 320, shadow=False)
    place(im, sp, W / 2, 800, 320)
    _frame_text(d, (W / 2, 950), "ぷよみ", 90, WHITE, "mm")
    _frame_text(d, (W / 2, 1050), "着信中…", 50, (200, 200, 220), "mm")
    for sx, col in ((-1, RED), (1, (60, 200, 100))):
        r = 90 + 10 * math.sin(tl * 10)
        d.ellipse([W / 2 + sx * 260 - r, 1500 - r, W / 2 + sx * 260 + r, 1500 + r], fill=col)


def scr_map(im, d, tl, p, ctx):
    d.rectangle([0, 0, W, H], fill=(230, 235, 225))
    for i in range(8):
        d.line([0, 200 + i * 220, W, 260 + i * 200], fill=WHITE, width=30)
        d.line([100 + i * 140, 0, 60 + i * 160, H], fill=WHITE, width=24)
    d.ellipse([W / 2 - 200, 800, W / 2 + 200, 1200], fill=(120, 170, 255, 60), outline=BLUE, width=4)
    place(im, char(ctx, ctx["t"], "happy", 160, shadow=False), W / 2, 1000, 160)
    d.rectangle([0, 0, W, 180], fill=WHITE)
    _frame_text(d, (40, 90), "現在地：正解のすぐそば", 56, COCOA, "lm")


def scr_shopping(im, d, tl, p, ctx):
    d.rectangle([0, 1150, W, 1500], fill=(255, 230, 0))
    _frame_text(d, (60, 1190), "本日限り！", 70, RED)
    _frame_text(d, (60, 1300), f"正解「{p['ans']}」", 80, COCOA)
    _frame_text(d, (W - 60, 1420), "今なら 0円", 70, RED, "rm")
    if int(tl * 4) % 2 == 0:
        _frame_text(d, (W - 60, 1190), "★送料無料", 50, COCOA, "ra")


def scr_cooking(im, d, tl, p, ctx):
    d.rectangle([0, 1200, W, H], fill=(240, 220, 190))
    d.rectangle([0, 160, W, 300], fill=(255, 250, 240))
    _frame_text(d, (W / 2, 230), "ぷよみの3分クッキング", 64, (200, 90, 40), "mm")
    _frame_text(d, (80, 1260), f"材料：正解「{p['ans']}」…1つ", 56, COCOA)
    _frame_text(d, (80, 1360), "作り方：覚えるだけ", 56, COCOA)


def scr_idphoto(im, d, tl, p, ctx):
    d.rectangle([0, 0, W, H], fill=(120, 170, 220))
    place(im, char(ctx, 0.0, "deadpan", 520, shadow=False), W / 2, 1300, 520)
    for x in (W / 3, 2 * W / 3):
        d.line([x, 0, x, H], fill=(255, 255, 255), width=2)
    _frame_text(d, (W / 2, 1600), "パシャ", 90, WHITE, "mm") if tl > 1.0 else None
    if 1.0 < tl < 1.1:
        d.rectangle([0, 0, W, H], fill=WHITE)


def scr_purikura(im, d, tl, p, ctx):
    d.rectangle([20, 20, W - 20, H - 20], outline=(255, 120, 180), width=40)
    for i in range(14):
        x, y = (i * 173) % W, (i * 311) % H
        _frame_text(d, (x, y), "♥", 70, (255, 120, 180))
    _frame_text(d, (W / 2, 330), "ずっと ともだち", 80, (255, 90, 160), "mm")
    _frame_text(d, (W / 2, 1180), "2026.11", 50, (255, 90, 160), "mm")


def scr_sns(im, d, tl, p, ctx):
    d.rectangle([60, 900, W - 60, 1240], fill=WHITE, outline=(220, 220, 230), width=4)
    _frame_text(d, (110, 940), "ぷよみ @puyomi", 46, COCOA)
    _frame_text(d, (110, 1020), "正解したら、だれかに話そう", 48, COCOA)
    likes = int(min(99999, (tl ** 3) * 5000))
    _frame_text(d, (110, 1160), f"♥ {likes:,}", 52, RED)


def scr_loading(im, d, tl, p, ctx):
    d.rectangle([0, 0, W, H], fill=(20, 20, 30))
    for i in range(8):
        a = i * math.pi / 4 + tl * 6
        r = 14 if i == int(tl * 8) % 8 else 8
        d.ellipse([W / 2 + math.cos(a) * 80 - r, 900 + math.sin(a) * 80 - r, W / 2 + math.cos(a) * 80 + r, 900 + math.sin(a) * 80 + r], fill=WHITE)
    _frame_text(d, (W / 2, 1100), f"ぷよみを読み込み中… {min(99, int(tl * 40))}%", 50, WHITE, "mm")


def scr_jihou(im, d, tl, p, ctx):
    d.rectangle([0, 0, W, H], fill=(10, 30, 70))
    d.ellipse([W / 2 - 300, 500, W / 2 + 300, 1100], fill=WHITE)
    a = -math.pi / 2 + tl * 2
    d.line([W / 2, 800, W / 2 + math.cos(a) * 250, 800 + math.sin(a) * 250], fill=RED, width=8)
    d.line([W / 2, 800, W / 2, 620], fill=BLACK, width=14)
    _frame_text(d, (W / 2, 1250), f"ただいまの正解は「{p['ans']}」", 64, WHITE, "mm")


def scr_kamishibai(im, d, tl, p, ctx):
    d.rectangle([60, 400, W - 60, 1300], fill=(180, 130, 70))
    d.rectangle([110, 450, W - 110, 1250], fill=(250, 245, 230))
    place(im, char(ctx, ctx["t"], "happy", 300, shadow=False), W / 2, 1100, 300)
    _frame_text(d, (W / 2, 560), "むかしむかし、ぷよみが…", 56, COCOA, "mm")


def scr_shadow(im, d, tl, p, ctx):
    d.rectangle([0, 0, W, H], fill=(250, 220, 150))
    for k in range(3):
        x = W / 2 + math.sin(tl * 2 + k) * 250
        d.ellipse([x - 120, 700 + k * 200, x + 120, 880 + k * 200], fill=BLACK)
    d.polygon([(W / 2 - 60, 600), (W / 2 - 20, 450), (W / 2 + 10, 600)], fill=BLACK)
    d.polygon([(W / 2 + 40, 600), (W / 2 + 80, 450), (W / 2 + 110, 600)], fill=BLACK)
    _frame_text(d, (W / 2, 1500), "影絵：きつね…？", 60, COCOA, "mm")


def scr_diploma(im, d, tl, p, ctx):
    d.rectangle([80, 400, W - 80, 1400], fill=(255, 252, 240), outline=(180, 150, 60), width=14)
    _frame_text(d, (W / 2, 520), "卒業証書", 100, BLACK, "mm")
    _frame_text(d, (W / 2, 750), "あなたは この問題を", 54, BLACK, "mm")
    _frame_text(d, (W / 2, 840), "見事 見届けました", 54, BLACK, "mm")
    _frame_text(d, (W - 160, 1300), "ぷよみ", 54, BLACK, "rm")
    d.ellipse([W - 150, 1250, W - 90, 1310], fill=RED)


def scr_karaoke(im, d, tl, p, ctx):
    d.rectangle([0, 1250, W, 1500], fill=(20, 20, 60))
    line = f"♪ せいかいは「{p['ans']}」〜"
    k = min(1, tl / 2.0)
    f = font(64)
    x0 = 60
    d.text((x0, 1340), line, font=f, fill=WHITE)
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).text((x0, 1340), line, font=f, fill=255)
    cut = Image.new("L", (W, H), 0)
    ImageDraw.Draw(cut).rectangle([0, 0, x0 + d.textlength(line, font=f) * k, H], fill=255)
    im.paste(Image.new("RGB", (W, H), (255, 120, 200)), (0, 0), Image.composite(m, Image.new("L", (W, H), 0), cut))


def scr_replay(im, d, tl, p, ctx):
    d.rectangle([0, 0, W, 140], fill=(0, 0, 0))
    _frame_text(d, (40, 70), "REPLAY", 70, YEL, "lm")
    d.rectangle([40, 1400, W - 40, 1520], fill=(0, 0, 0))
    _frame_text(d, (W / 2, 1460), "もう一度ごらんください", 56, WHITE, "mm")


def scr_trailer(im, d, tl, p, ctx):
    d.rectangle([0, 0, W, H], fill=BLACK)
    texts = ["今年…", "日本中が", f"「{p['ans']}」に涙した", "ぷよみ　近日公開"]
    t = texts[min(3, int(tl / 0.9))]
    _frame_text(d, (W / 2, 950), t, 90 if len(t) < 9 else 66, WHITE, "mm")


def scr_museum(im, d, tl, p, ctx):
    d.rectangle([0, 0, W, H], fill=(70, 50, 40))
    d.rectangle([180, 400, W - 180, 1200], fill=(180, 140, 40))
    d.rectangle([230, 450, W - 230, 1150], fill=(250, 245, 230))
    place(im, char(ctx, 0.2, "smug", 380, shadow=False), W / 2, 1050, 380)
    d.rectangle([W / 2 - 220, 1300, W / 2 + 220, 1420], fill=WHITE)
    _frame_text(d, (W / 2, 1360), "「正解」ぷよみ作", 42, BLACK, "mm")


def scr_resume(im, d, tl, p, ctx):
    d.rectangle([80, 300, W - 80, 1600], fill=WHITE, outline=GRAY, width=4)
    _frame_text(d, (W / 2, 380), "履歴書", 80, BLACK, "mm")
    place(im, char(ctx, 0.0, "deadpan", 180, shadow=False), W - 250, 700, 180)
    for i, ln in enumerate(["氏名：ぷよみ", "特技：正解を言うこと", "趣味：ムキムキ", "志望動機：あなたを笑わせたい"]):
        _frame_text(d, (130, 820 + i * 140), ln, 50, BLACK)


def scr_fortune(im, d, tl, p, ctx):
    d.rectangle([0, 0, W, H], fill=(60, 30, 90))
    for i in range(30):
        sparkle(d, (i * 197) % W, (i * 389) % H, 12 + (i % 3) * 6, YEL)
    _frame_text(d, (W / 2, 600), "今日の運勢", 90, YEL, "mm")
    _frame_text(d, (W / 2, 800), "大吉", 220, WHITE, "mm")
    _frame_text(d, (W / 2, 1050), f"ラッキーワード「{p['ans']}」", 60, YEL, "mm")


def scr_lottery(im, d, tl, p, ctx):
    d.rectangle([60, 600, W - 60, 1200], fill=(255, 250, 220), outline=RED, width=10)
    _frame_text(d, (W / 2, 700), "1等 当選番号", 70, RED, "mm")
    n = "".join(random.Random(int(tl * 20) if tl < 1.5 else 7).choice("0123456789") for _ in range(6))
    _frame_text(d, (W / 2, 880), n, 140, BLACK, "mm")
    if tl > 1.5:
        _frame_text(d, (W / 2, 1080), f"賞品：正解「{p['ans']}」", 60, RED, "mm")


def scr_auction(im, d, tl, p, ctx):
    d.rectangle([0, 1150, W, 1480], fill=(40, 30, 20))
    price = int(min(9999999, (tl ** 2) * 900000))
    _frame_text(d, (W / 2, 1230), f"「{p['ans']}」", 70, YEL, "mm")
    _frame_text(d, (W / 2, 1360), f"現在 {price:,}円", 70, WHITE, "mm")
    if tl > 2.0:
        paste_c(im, stamp("落札！", 160, RED, WHITE, angle=-8), W / 2, 420)


def scr_award(im, d, tl, p, ctx):
    d.rectangle([0, 0, W, H], fill=(20, 20, 40))
    for k in range(2):
        d.polygon([(W / 2 + (k * 2 - 1) * 400, 0), (W / 2 - 200, 1600), (W / 2 + 200, 1600)], fill=(80, 80, 60))
    place(im, char(ctx, ctx["t"], "happy", 300), W / 2, 1500, 300)
    _frame_text(d, (W / 2, 400), "第1回 ぷよみ賞", 80, YEL, "mm")
    _frame_text(d, (W / 2, 560), f"受賞：正解「{p['ans']}」", 64, WHITE, "mm")


def scr_alarm(im, d, tl, p, ctx):
    shake_x = math.sin(tl * 60) * 20
    d.ellipse([W / 2 - 250 + shake_x, 600, W / 2 + 250 + shake_x, 1100], fill=RED)
    d.ellipse([W / 2 - 200 + shake_x, 650, W / 2 + 200 + shake_x, 1050], fill=WHITE)
    for sx in (-1, 1):
        d.ellipse([W / 2 + sx * 230 - 70 + shake_x, 520, W / 2 + sx * 230 + 70 + shake_x, 660], fill=YEL)
    _frame_text(d, (W / 2 + shake_x, 850), "7:30", 120, BLACK, "mm")
    _frame_text(d, (W / 2, 1250), "おきろぉぉ！", 90, RED, "mm")


def scr_lost(im, d, tl, p, ctx):
    d.rectangle([0, 1200, W, 1520], fill=(250, 245, 230))
    _frame_text(d, (60, 1240), "♪ ピンポンパンポーン", 54, COCOA)
    _frame_text(d, (60, 1330), "迷子のお知らせです。", 54, COCOA)
    _frame_text(d, (60, 1420), "白くて丸い ぷよみくんが…", 54, COCOA)


def scr_test(im, d, tl, p, ctx):
    d.rectangle([80, 300, W - 80, 1500], fill=WHITE, outline=GRAY, width=4)
    _frame_text(d, (130, 380), "第1問　答え：", 60, BLACK)
    _frame_text(d, (130, 500), f"「{p['ans']}」", 90, BLACK)
    if tl > 0.8:
        d.ellipse([W - 520, 300, W - 120, 700], outline=RED, width=18)
        _frame_text(d, (W - 320, 500), "100", 150, RED, "mm")


SCREENS = [
    ("s_news", "ニュース速報", "reveal", scr_news, "ここで、ニュース速報です。正解は、{a}。"),
    ("s_rpg", "RPG", "reveal", scr_rpg, "ぷよみが、あらわれた。正解は、{a}。"),
    ("s_ko", "格闘ゲーム", "after", scr_ko, "……ケー、オー。"),
    ("s_endroll", "エンドロール", "after", scr_endroll, "……終わり。……では、ない。"),
    ("s_silent", "サイレント映画", "after", scr_silent, "……。"),
    ("s_cctv", "監視カメラ", "after", scr_cctv, "……見られて、いたか。"),
    ("s_call", "着信", "after", scr_call, "……もしもし。ぷよみだ。"),
    ("s_map", "地図アプリ", "after", scr_map, "……現在地は、正解のすぐそばだ。"),
    ("s_shopping", "通販番組", "reveal", scr_shopping, "今なら、なんと。正解の、{a}が、無料。"),
    ("s_cooking", "料理番組", "reveal", scr_cooking, "材料は、正解の、{a}。ひとつ。"),
    ("s_idphoto", "証明写真", "after", scr_idphoto, "……はい、撮ります。……笑わないで。"),
    ("s_purikura", "プリクラ", "after", scr_purikura, "……ずっと、ともだちだ。"),
    ("s_sns", "SNS", "after", scr_sns, "……いいねが、止まらない。"),
    ("s_loading", "読み込み中", "after", scr_loading, "……読み込み中。……少々、お待ちを。"),
    ("s_jihou", "時報", "reveal", scr_jihou, "ポッ、ポッ、ポーン。ただいまの正解は、{a}。"),
    ("s_kamishibai", "紙芝居", "after", scr_kamishibai, "……むかしむかし、ぷよみがいた。"),
    ("s_shadow", "影絵", "after", scr_shadow, "……きつね、だ。……たぶん。"),
    ("s_diploma", "卒業証書", "after", scr_diploma, "……卒業、おめでとう。"),
    ("s_karaoke", "カラオケ", "reveal", scr_karaoke, "せいかいは、{a}。……ラララ。"),
    ("s_replay", "リプレイ", "after", scr_replay, "……もう一度、ご覧ください。"),
    ("s_trailer", "映画予告", "reveal", scr_trailer, "……今年、日本中が、{a}に、涙した。"),
    ("s_museum", "美術館", "after", scr_museum, "……これは、名作だ。"),
    ("s_resume", "履歴書", "after", scr_resume, "……特技、正解を言うこと。"),
    ("s_fortune", "占い", "reveal", scr_fortune, "今日の運勢、大吉。ラッキーワードは、{a}。"),
    ("s_lottery", "宝くじ", "reveal", scr_lottery, "一等の賞品は、正解の、{a}だ。"),
    ("s_auction", "オークション", "reveal", scr_auction, "正解の、{a}。……落札だ。"),
    ("s_award", "授賞式", "reveal", scr_award, "ぷよみ賞の受賞は。正解の、{a}。"),
    ("s_alarm", "目覚まし", "after", scr_alarm, "……起きろぉぉ！", ),
    ("s_lost", "迷子のお知らせ", "after", scr_lost, "迷子のお知らせです。白くて丸い、ぷよみくん。"),
    ("s_test", "答案100点", "reveal", scr_test, "答えは、{a}。……百点だ。"),
]


def make_screen(name, jp, slot, painter, line):
    class Screen:
        def audio(self, info, rng):
            style = "shout" if "ぉぉ" in line else ("whisper" if line.startswith("……") else "normal")
            v = voice(info, line, style)
            lead = {"s_jihou": mix((0, sfx_ding(880)), (0.5, sfx_ding(880)), (1.0, sfx_ding(1760))),
                    "s_lost": sfx_jingle(), "s_alarm": _norm(np.sign(np.sin(2 * np.pi * 1000 * _t(1.2))) * (np.floor(_t(1.2) * 8) % 2), 0.4)}.get(name, sfx_whoosh(0.4))
            L = len(lead) / SR
            return mix((0, lead), (L * 0.6, v)), dict(ans=info["ans_show"])

        def render(self, frame, tl, p, ctx):
            frame = frame.copy()
            if name in FILTERS:   # 画面全体にフィルターをかけるもの（文字の上には何も置かない）
                place(frame, char(ctx, ctx["t"], "smug"), ctx["cx"], ctx["ground"], ctx["size"])
            else:                 # それ以外は画面ごと切り替える
                frame.paste(Image.new("RGB", (W, H), BACKDROP.get(name, (255, 236, 242))))
                if name in CHAR_AT:
                    x, g, s, mode = CHAR_AT[name]
                    place(frame, char(ctx, ctx["t"], mode, s, mouth=abs(math.sin(tl * 9)) * 0.6), x, g, s)
            painter(frame, ImageDraw.Draw(frame), tl, p, ctx)
            return frame
    return Screen()


FILTERS = {"s_silent", "s_cctv"}
BACKDROP = {"s_news": (40, 70, 140), "s_ko": (60, 30, 80), "s_karaoke": (70, 40, 110), "s_replay": (30, 90, 60),
            "s_auction": (110, 80, 50), "s_lost": (220, 235, 250), "s_alarm": (250, 240, 210)}
CHAR_AT = {   # 画面の文字にかぶらない位置（x, 地面, 大きさ, 表情）
    "s_news": (W / 2, 1180, 380, "talk"), "s_ko": (W / 2, 1650, 420, "angry"), "s_shopping": (W / 2, 1080, 400, "talk"),
    "s_cooking": (W / 2, 1150, 420, "happy"), "s_purikura": (W / 2, 1080, 440, "happy"), "s_sns": (W / 2, 820, 380, "smug"),
    "s_karaoke": (W / 2, 1150, 420, "talk"), "s_replay": (W / 2, 1320, 460, "deadpan"), "s_auction": (W / 2, 1100, 380, "smug"),
    "s_alarm": (W / 2, 1720, 300, "burnt"), "s_lost": (W / 2, 1100, 360, "think")}


for spec in SCREENS:
    reg(spec[0], spec[2], spec[1], make_screen(*spec))


# ============================================================
# 5) motion：動き（18・カウントダウン中の3秒）
# ============================================================
def mo_sidestep(t, ctx):
    return ctx["cx"] + 300 + math.sin(t * 14) * 300, ctx["ground"], 0, "happy", None


def mo_moonwalk(t, ctx):
    return 900 - t * 260, ctx["ground"] - abs(math.sin(t * 8)) * 10, -5, "smug", "ムーンウォーク"


def mo_cartwheel(t, ctx):
    return 150 + t * 260, ctx["ground"] - abs(math.sin(t * math.pi)) * 120, t * 360, "happy", "側転！"


def mo_handstand(t, ctx):
    return W / 2 + math.sin(t * 3) * 40, ctx["ground"] + 90, 180 + math.sin(t * 5) * 8, "angry", "逆立ち"


def mo_crawl(t, ctx):
    return 100 + t * 280, ctx["ground"] + 50, 0, "think", "ほふく前進"


def mo_skip(t, ctx):
    return 150 + t * 260, ctx["ground"] - abs(math.sin(t * 7)) * 160, 0, "happy", "るんるん♪"


def mo_seiza(t, ctx):
    return W / 2 + (math.sin(t * 40) * (8 if t > 1.2 else 0)), ctx["ground"], 0, "deadpan" if t < 1.2 else "angry", "足しびれた…" if t > 1.2 else "正座"


def mo_dogeza(t, ctx):
    return W / 2, ctx["ground"] + 40, 0, "deadpan", "すみませんでした"


def mo_yoga(t, ctx):
    return W / 2, ctx["ground"] - 20, math.sin(t * 2) * 6, "smug", "木のポーズ"


def mo_shadowbox(t, ctx):
    return W / 2 + math.sin(t * 20) * 40, ctx["ground"] - abs(math.sin(t * 10)) * 30, math.sin(t * 20) * 8, "angry", "シュッシュッ"


def mo_spinjump(t, ctx):
    return W / 2, ctx["ground"] - abs(math.sin(t * math.pi)) * 200, t * 1440, "happy", "トリプルアクセル"


def mo_levitate(t, ctx):
    return W / 2, ctx["ground"] - min(1, t) * 150 + math.sin(t * 3) * 15, 0, "smug", "浮いてる…"


def mo_exercise(t, ctx):
    return W / 2 + math.sin(t * 6) * 120, ctx["ground"] - abs(math.sin(t * 6)) * 80, math.sin(t * 6) * 25, "happy", "いち、に！"


def mo_robot(t, ctx):
    step = int(t * 6)
    return W / 2 + (step % 3 - 1) * 100, ctx["ground"], (step % 2) * 15 - 7, "deadpan", "ウィーン ガシャ"


def mo_tightrope(t, ctx):
    return 150 + t * 260, SG - 110, math.sin(t * 6) * 20, "think", "つなわたり"


def mo_skate(t, ctx):
    return W / 2 + math.sin(t * 2.5) * 380, ctx["ground"], math.sin(t * 2.5 + 1.57) * 15, "smug", "スーッ"


def mo_jumprope(t, ctx):
    return W / 2, ctx["ground"] - abs(math.sin(t * 9)) * 120, 0, "happy", "二重とび"


def mo_pendulum(t, ctx):
    a = math.sin(t * 4) * 0.8
    return W / 2 + math.sin(a) * 300, ST[1] + math.cos(a) * 220 + 200, -math.degrees(a), "happy", "ぶらーん"


MOTIONS = [("mv_sidestep", "反復横跳び", mo_sidestep), ("mv_moonwalk", "ムーンウォーク", mo_moonwalk), ("mv_cartwheel", "側転", mo_cartwheel),
           ("mv_handstand", "逆立ち", mo_handstand), ("mv_crawl", "ほふく前進", mo_crawl), ("mv_skip", "スキップ", mo_skip),
           ("mv_seiza", "正座で足しびれ", mo_seiza), ("mv_dogeza", "土下座", mo_dogeza), ("mv_yoga", "ヨガ", mo_yoga),
           ("mv_shadowbox", "シャドーボクシング", mo_shadowbox), ("mv_spinjump", "回転ジャンプ", mo_spinjump), ("mv_levitate", "空中浮遊", mo_levitate),
           ("mv_exercise", "体操", mo_exercise), ("mv_robot", "ロボットダンス", mo_robot), ("mv_tightrope", "つなわたり", mo_tightrope),
           ("mv_skate", "スケート", mo_skate), ("mv_jumprope", "なわとび", mo_jumprope), ("mv_pendulum", "ぶら下がり", mo_pendulum)]


def make_motion(name, jp, fn):
    class Motion:
        def audio(self, info, rng):
            if name in ("mv_skip", "mv_jumprope", "mv_sidestep", "mv_exercise"):
                return mix(*[(x, sfx_boing(0.15, 500)) for x in np.arange(0, 2.9, 0.35)]), {}
            if name == "mv_robot":
                return mix(*[(x, sfx_kon()) for x in np.arange(0, 2.9, 0.166)]), {}
            if name == "mv_moonwalk":
                return sfx_kick_loop(3.0, 118), {}
            return mix((0, sfx_whoosh(1.5)), (1.5, sfx_whoosh(1.4))), {}

        def render(self, frame, tl, p, ctx):
            d = ImageDraw.Draw(frame)
            x, y, rot, mode, word = fn(tl, ctx)
            if name == "mv_tightrope":
                d.line([0, SG - 100, W, SG - 100], fill=BROWN, width=8)
            if name == "mv_pendulum":
                d.line([W / 2, ST[1], x, y - ctx["size"] * 0.75], fill=BROWN, width=8)
            if name == "mv_jumprope":
                a = tl * 9 * 2
                d.arc([x - 230, y - 300 + math.cos(a) * 60, x + 230, y + 40 + math.cos(a) * 20], 0, 180 if math.cos(a) > 0 else 360, fill=RED, width=8)
            if name == "mv_dogeza":
                sp = char(ctx, ctx["t"], mode).resize((int(ctx["size"] * 2.4), int(ctx["size"] * 1.2)))
            elif name == "mv_seiza" or name == "mv_crawl":
                sp = char(ctx, ctx["t"], mode).resize((int(ctx["size"] * 2.2), int(ctx["size"] * 1.6)))
            else:
                sp = char(ctx, ctx["t"], mode, shadow=False)
            if rot:
                sp = sp.rotate(rot, resample=Image.BILINEAR)
            place(frame, sp, x, y, ctx["size"])
            if name == "mv_yoga":
                d.line([x + 30, y + 5, x + 30, y + 120], fill=COCOA, width=8)
            if name == "mv_levitate":
                d.ellipse([x - 200, y + 20, x + 200, y + 80], outline=(200, 180, 255), width=6)
            if word:
                paste_c(frame, stamp(word, 84, COCOA, WHITE, angle=-5, max_w=640), W / 2 - 60, 1245)
            return frame
    return Motion()


for name, jp, fn in MOTIONS:
    reg(name, "countdown", jp, make_motion(name, jp, fn))


# ============================================================
# 6) emotion：感情が爆発（14）
# ============================================================
def em_cry(d, h, t):
    for sx in (-1, 1):
        for i in range(6):
            k = (t * 2 + i / 6) % 1
            x = h["cx"] + sx * (h["s"] * 0.2 + k * 300)
            y = h["eye"] - math.sin(k * math.pi) * 200 + k * 260
            d.ellipse([x - 16, y - 16, x + 16, y + 16], fill=BLUE)


def em_laugh(d, h, t):
    for i, (x, y) in enumerate([(520, 1360), (790, 1420), (560, 1500), (820, 1570)]):
        d.text((x + math.sin(t * 20 + i) * 8, y), "ワハハ", font=font(64), fill=COCOA)


def em_blush(d, h, t):
    for i in range(3):
        y = h["top"] - 60 - ((t * 200 + i * 60) % 180)
        d.arc([h["cx"] - 80 + i * 60, y, h["cx"] - 30 + i * 60, y + 60], 90, 270, fill=WHITE, width=10)


def em_love(d, h, t):
    for i in range(8):
        a = i * math.pi / 4 + t
        x, y = h["cx"] + math.cos(a) * h["s"] * 0.8, h["eye"] + math.sin(a) * h["s"] * 0.6
        d.text((x, y), "♥", font=font(70), fill=RED, anchor="mm")
    for sx in (-1, 1):
        d.text((h["cx"] + sx * h["s"] * 0.17, h["eye"]), "♥", font=font(int(h["s"] * 0.22)), fill=RED, anchor="mm")


def em_sleep(d, h, t):
    for i in range(3):
        k = (t * 0.7 + i / 3) % 1
        d.text((h["cx"] + 140 + k * 200, h["top"] - k * 160), "Z", font=font(int(50 + 60 * k)), fill=BLUE)
    r = 40 + 20 * math.sin(t * 3)
    d.ellipse([h["cx"] + 30, h["mouth"] - 40, h["cx"] + 30 + r, h["mouth"] - 40 + r], fill=(200, 230, 255), outline=BLUE)


def em_sneeze(d, h, t):
    if t > 0.9:
        for i in range(20):
            a = -0.6 + i * 0.06
            r = (t - 0.9) * 2000
            d.line([h["cx"] + 120, h["mouth"], h["cx"] + 120 + math.cos(a) * r, h["mouth"] + math.sin(a) * r], fill=(230, 240, 255), width=10)


def em_hiccup(d, h, t):
    if int(t * 2.5) % 2 == 0:
        d.text((h["cx"] + 150, h["top"] - 50), "ヒック", font=font(80), fill=COCOA)


def em_yawn(d, h, t):
    r = h["s"] * 0.18 * min(1, t)
    d.ellipse([h["cx"] - r, h["mouth"] - r * 0.5, h["cx"] + r, h["mouth"] + r * 1.2], fill=COCOA)


def em_moved(d, h, t):
    for sx in (-1, 1):
        ex = h["cx"] + sx * h["s"] * 0.17
        d.ellipse([ex - 32, h["eye"] - 40, ex + 32, h["eye"] + 40], fill=COCOA)
        d.ellipse([ex - 18, h["eye"] - 30, ex + 2, h["eye"] - 8], fill=WHITE)
        d.ellipse([ex + 6, h["eye"] + 6, ex + 18, h["eye"] + 18], fill=WHITE)
    for i in range(6):
        sparkle(d, h["cx"] + math.cos(i + t * 3) * 300, h["eye"] + math.sin(i + t * 3) * 200, 30, YEL)


def em_scared(d, h, t):
    for i in range(6):
        x = h["cx"] - h["s"] * 0.45 + i * h["s"] * 0.18
        d.line([x, h["top"] + 20, x, h["eye"] - 30], fill=(120, 120, 220), width=6)


def em_shy(d, h, t):
    d.text((h["cx"] + 160, h["top"] - 20), "てれっ", font=font(70), fill=PINK)


def em_despair(d, h, t):
    for i in range(9):
        x = h["cx"] - 450 + i * 110
        d.line([x, 1180, x, 1700], fill=(60, 60, 140), width=6)


def em_bliss(d, h, t):
    for i in range(10):
        a = i * math.pi / 5 + t * 2
        x, y = h["cx"] + math.cos(a) * 250, h["top"] - 30 + math.sin(a) * 90
        for k in range(5):
            b = k * 2 * math.pi / 5
            d.ellipse([x + math.cos(b) * 20 - 16, y + math.sin(b) * 20 - 16, x + math.cos(b) * 20 + 16, y + math.sin(b) * 20 + 16], fill=(255, 170, 200))


def em_jealous(d, h, t):
    for i in range(12):
        x = h["cx"] - 360 + i * 65
        fh = 140 + 80 * math.sin(t * 14 + i)
        d.polygon([(x - 40, h["g"] + 20), (x + 40, h["g"] + 20), (x, h["g"] - fh)], fill=(255, 120 + (i % 3) * 30, 40))


EMOTIONS = [
    ("e_cry", "号泣", em_cry, "deadpan", "うわぁぁん", "……泣いて、ない。"),
    ("e_laugh", "爆笑", em_laugh, "happy", "大爆笑", "……ふっ。……ふはははは。"),
    ("e_blush", "赤面", em_blush, "angry", "ぷしゅー", "……見るな。"),
    ("e_love", "恋", em_love, "happy", "ズキュン", "……恋、したかもしれない。"),
    ("e_sleep", "寝落ち", em_sleep, "burnt", "スヤァ…", "……すぴー。"),
    ("e_sneeze", "くしゃみ", em_sneeze, "angry", "ハックション！", "……は、は、はっくしょん！"),
    ("e_hiccup", "しゃっくり", em_hiccup, "deadpan", "ヒック", "……ひっく。……止まらない。"),
    ("e_yawn", "あくび", em_yawn, "deadpan", "ふわぁ…", "……ふわぁ。"),
    ("e_moved", "感動", em_moved, "deadpan", "感動…", "……感動、した。"),
    ("e_scared", "おびえる", em_scared, "deadpan", "ガタガタ", "……こ、こわくない。"),
    ("e_shy", "照れる", em_shy, "smug", "てれっ", "……ほめても、何も出ないぞ。"),
    ("e_despair", "絶望", em_despair, "deadpan", "ガーン", "……もう、だめだ。"),
    ("e_bliss", "有頂天", em_bliss, "happy", "うっとり", "……しあわせ、だ。"),
    ("e_jealous", "嫉妬", em_jealous, "angry", "メラメラ", "……べつに、うらやましくない。"),
]


def make_emotion(name, jp, fx, mode, word, line):
    class Emotion:
        def audio(self, info, rng):
            style = "shout" if "！" in line else "whisper"
            return mix((0, sfx_whoosh(0.3)), (0.3, voice(info, line, style))), dict(word=word)

        def render(self, frame, tl, p, ctx):
            if name == "e_despair":
                frame = tint(frame, (60, 60, 120), 0.4)
            if name == "e_blush":
                pass
            s = int(ctx["size"] * 1.3)
            cx, g = ctx["cx"], ctx["ground"]
            sp = char(ctx, ctx["t"], mode, s, mouth=abs(math.sin(tl * 8)))
            if name == "e_blush":
                red = Image.new("RGBA", sp.size, (255, 80, 90, 0))
                red.putalpha(sp.split()[3].point(lambda v: int(v * 0.45)))
                sp.alpha_composite(red)
            if name == "e_scared":
                cx += math.sin(tl * 60) * 10
            if name == "e_laugh":
                sp = sp.rotate(math.sin(tl * 10) * 25, resample=Image.BILINEAR)
            place(frame, sp, cx, g, s)
            d = ImageDraw.Draw(frame)
            fx(d, head(ctx, s, cx, g), tl)
            paste_c(frame, stamp(word, 110, COCOA, WHITE, angle=-6, max_w=600), *STAMP)
            if name == "e_sneeze" and 0.9 < tl < 1.2:
                return shake(frame, 25, ctx["rng"])
            return frame
    return Emotion()


for spec in EMOTIONS:
    reg(spec[0], "after", spec[1], make_emotion(*spec))


# ============================================================
# 7) nature：自然・景色（12・カウントダウン中の3秒）
# ============================================================
def na_particles(d, t, seed, n, col, size, vx, vy, shape="circle"):
    r = random.Random(seed)
    sh = ST[3] - ST[1]
    for i in range(n):
        x = (r.uniform(0, W) + t * vx * r.uniform(0.6, 1.4)) % W
        y = ST[1] + (r.uniform(0, sh) + t * vy * r.uniform(0.6, 1.4) * 0.4) % sh
        s = size * r.uniform(0.6, 1.3)
        if shape == "petal":
            d.ellipse([x - s, y - s * 0.6, x + s, y + s * 0.6], fill=col)
        elif shape == "leaf":
            d.polygon([(x, y - s), (x + s * 0.7, y), (x, y + s), (x - s * 0.7, y)], fill=col[i % len(col)])
        elif shape == "line":
            d.line([x, y, x - s * 0.3, y + s * 2], fill=col, width=3)
        else:
            d.ellipse([x - s, y - s, x + s, y + s], fill=col)


def nat_sakura(f, d, t, ctx):
    na_particles(d, t, 1, 50, (255, 190, 210), 14, -60, 220, "petal")


def nat_momiji(f, d, t, ctx):
    na_particles(d, t, 2, 40, [(230, 80, 40), (250, 160, 40), (200, 50, 40)], 18, 40, 200, "leaf")


def nat_shooting(f, d, t, ctx):
    f.paste(tint(f, (10, 10, 40), 0.75))
    d = ImageDraw.Draw(f)
    for i in range(4):
        k = (t * 0.8 + i * 0.27) % 1
        x, y = W - k * 1400 + i * 120, ST[1] + 20 + k * 350 + i * 30
        d.line([x, y, x + 200, y - 100], fill=WHITE, width=5)
    return d


def nat_aurora(f, d, t, ctx):
    f.paste(tint(f, (10, 20, 40), 0.75))
    d = ImageDraw.Draw(f)
    for k in range(5):
        pts = [(x, ST[1] + 80 + k * 40 + math.sin(x / 120 + t * 2 + k) * 40) for x in range(0, W + 40, 40)]
        d.line(pts, fill=[(80, 255, 170), (120, 200, 255), (200, 120, 255)][k % 3], width=40)
    return d


def nat_sunset(f, d, t, ctx):
    f.paste(tint(f, (255, 130, 60), 0.45))
    d = ImageDraw.Draw(f)
    r = 150
    y = 1420 + t * 60
    d.ellipse([W / 2 - r, y - r, W / 2 + r, y + r], fill=(255, 90, 50))
    return d


def nat_fog(f, d, t, ctx):
    f.paste(tint(f, (240, 240, 245), 0.6 + 0.2 * math.sin(t * 2)))
    return ImageDraw.Draw(f)


def nat_gust(f, d, t, ctx):
    for i in range(30):
        y = ST[1] + (i * 71) % (ST[3] - ST[1])
        x = (t * 2500 + i * 157) % (W + 600) - 300
        d.line([x, y, x + 260, y], fill=(230, 230, 240), width=5)


def nat_bubbles(f, d, t, ctx):
    r = random.Random(5)
    for i in range(22):
        x = r.uniform(0, W) + math.sin(t * 2 + i) * 30
        y = ST[1] + (r.uniform(0, 520) - t * 150 * r.uniform(0.5, 1.5)) % 520
        s = r.uniform(20, 60)
        d.ellipse([x - s, y - s, x + s, y + s], outline=(150, 200, 255), width=4)
        d.ellipse([x - s * 0.5, y - s * 0.6, x - s * 0.2, y - s * 0.3], fill=WHITE)


def nat_fireflies(f, d, t, ctx):
    f.paste(tint(f, (10, 25, 20), 0.8))
    d = ImageDraw.Draw(f)
    r = random.Random(6)
    for i in range(40):
        x = r.uniform(0, W) + math.sin(t + i) * 60
        y = r.uniform(ST[1] + 20, ST[3] - 20) + math.cos(t * 1.3 + i) * 30
        if math.sin(t * 4 + i) > 0:
            d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=(220, 255, 120))
    return d


def nat_rainbow(f, d, t, ctx):
    k = min(1, t / 1.2)
    for i, col in enumerate([(255, 80, 80), (255, 160, 60), (255, 230, 80), (100, 210, 110), (90, 170, 255), (130, 110, 230), (190, 110, 220)]):
        r = 470 - i * 34
        d.arc([W / 2 - r, 1700 - r, W / 2 + r, 1700 + r], 180, 180 + 180 * k, fill=col, width=40)


def nat_shower(f, d, t, ctx):
    f.paste(tint(f, (120, 130, 160), 0.4))
    d = ImageDraw.Draw(f)
    na_particles(d, t, 7, 160, (200, 220, 255), 20, -100, 2200, "line")
    return d


def nat_moon(f, d, t, ctx):
    f.paste(tint(f, (20, 20, 60), 0.7))
    d = ImageDraw.Draw(f)
    d.ellipse([W - 400, 1260, W - 180, 1480], fill=(255, 245, 180))
    for x, y, r in ((W - 320, 1320, 25), (W - 240, 1400, 35), (W - 300, 1440, 18)):
        d.ellipse([x - r, y - r, x + r, y + r], fill=(240, 225, 160))
    return d


NATURE = [("n_sakura", "桜吹雪", nat_sakura, "桜ふぶき"), ("n_momiji", "紅葉", nat_momiji, "もみじ狩り"),
          ("n_shooting", "流れ星", nat_shooting, "願いごと3回！"), ("n_aurora", "オーロラ", nat_aurora, "オーロラだ…"),
          ("n_sunset", "夕焼け", nat_sunset, "青春…"), ("n_fog", "霧", nat_fog, "なにも見えない"),
          ("n_gust", "突風", nat_gust, "ビューッ"), ("n_bubbles", "しゃぼん玉", nat_bubbles, "ふわふわ"),
          ("n_fireflies", "ホタル", nat_fireflies, "ホタルだ…"), ("n_rainbow", "虹", nat_rainbow, "虹が出た"),
          ("n_shower", "夕立", nat_shower, "ザーッ"), ("n_moon", "満月", nat_moon, "月がきれい")]


def make_nature(name, jp, painter, word):
    class Nature:
        def audio(self, info, rng):
            if name in ("n_gust", "n_shower", "n_fog"):
                return sfx_wind(3.0), {}
            if name in ("n_shooting", "n_fireflies", "n_aurora", "n_moon"):
                return mix((0, sfx_kiran()), (1.2, sfx_kiran()), (2.2, sfx_kiran())), {}
            return sfx_musicbox(3.0) * 0.7, {}

        def render(self, frame, tl, p, ctx):
            frame = frame.copy()
            d = ImageDraw.Draw(frame)
            d2 = painter(frame, d, tl, ctx)
            if name == "n_gust":
                sp = char(ctx, ctx["t"], "angry").rotate(-20, resample=Image.BILINEAR)
                place(frame, sp, ctx["cx"] + 60 + math.sin(tl * 20) * 20, ctx["ground"], ctx["size"])
            else:
                place(frame, char(ctx, ctx["t"], "smug" if name != "n_fog" else "think"), ctx["cx"], ctx["ground"], ctx["size"])
            paste_c(frame, stamp(word, 84, WHITE, COCOA, angle=-5, max_w=640), W / 2 - 60, 1245)
            return frame
    return Nature()


for spec in NATURE:
    reg(spec[0], "countdown", spec[1], make_nature(*spec))


# ============================================================
# 8) crowd：ぷよみ大集合（10・カウントダウン中の3秒）
# ============================================================
def cr_choir(t, ctx):
    out = []
    for row in range(3):
        for i in range(6):
            out.append((140 + i * 165 + row * 20, 1400 + row * 130, 0, "talk", 110, abs(math.sin(t * 6 + i + row))))
    return out, "ぷよみ合唱団"


def cr_pyramid(t, ctx):
    out = []
    k = min(1, t / 1.5)
    for row, n in enumerate((4, 3, 2, 1)):
        if row / 4 > k:
            break
        for i in range(n):
            out.append((W / 2 + (i - (n - 1) / 2) * 135, SG - row * 112, 0, "angry" if row == 0 else "smug", 120, 0))
    return out, "組体操"


def cr_march(t, ctx):
    return [((t * 400 + i * 230) % (W + 400) - 200, SG - abs(math.sin(t * 8 + i)) * 30, 0, "smug", 170, 0) for i in range(7)], "行進"


def cr_wave(t, ctx):
    out = []
    for row in range(3):
        for i in range(6):
            up = max(0, math.sin(t * 5 - i * 0.8)) * 120
            up *= 0.6
            out.append((110 + i * 175, 1420 + row * 120 - up, 0, "happy" if up > 25 else "smug", 110, 0))
    return out, "ウェーブ"


def cr_linedance(t, ctx):
    return [(140 + i * 200, SG - abs(math.sin(t * 6)) * 110, math.sin(t * 6) * 20, "happy", 170, 0) for i in range(5)], "ラインダンス"


def cr_domino(t, ctx):
    out = []
    for i in range(9):
        fall = min(90, max(0, (t * 4 - i * 0.35) * 90))
        out.append((90 + i * 115, SG, -fall, "deadpan" if fall > 0 else "smug", 140, 0))
    return out, "ドミノ倒し"


def cr_train(t, ctx):
    return [(W + 200 - (t * 500) % (W + 1600) + i * 170, SG - 20 + math.sin(t * 10 + i) * 10, 0, "happy", 150, 0) for i in range(8)], "電車ごっこ"


def cr_circle(t, ctx):
    out = []
    for i in range(8):
        a = t * 1.5 + i * math.pi / 4
        out.append((W / 2 + math.cos(a) * 340, 1530 + math.sin(a) * 110, 0, "happy", 120, 0))
    return out, "かごめかごめ"


def cr_tug(t, ctx):
    shift = math.sin(t * 3) * 80
    out = [(120 + i * 110 + shift, SG, 15, "angry", 140, 0) for i in range(4)]
    out += [(W - 120 - i * 110 + shift, SG, -15, "angry", 140, 0) for i in range(4)]
    return out, "綱引き"


def cr_stack(t, ctx):
    k = int(min(6, 1 + t * 2.5))
    return [(W / 2 + math.sin(t * 3 + i) * (i * 5), SG - i * 72, math.sin(t * 3 + i) * i * 1.2, "smug", 100, 0) for i in range(k)], "積み上げ"


CROWDS = [("c_choir", "合唱団", cr_choir), ("c_pyramid", "組体操", cr_pyramid), ("c_march", "行進", cr_march),
          ("c_wave", "ウェーブ", cr_wave), ("c_linedance", "ラインダンス", cr_linedance), ("c_domino", "ドミノ倒し", cr_domino),
          ("c_train", "電車ごっこ", cr_train), ("c_circle", "かごめかごめ", cr_circle), ("c_tug", "綱引き", cr_tug),
          ("c_stack", "積み上げ", cr_stack)]


def make_crowd(name, jp, fn):
    class Crowd:
        def audio(self, info, rng):
            if name == "c_choir":
                return speed_change(sfx_musicbox(3.0), 0.5) * 1.2, {}
            if name in ("c_march", "c_train", "c_linedance"):
                return sfx_kick_loop(3.0, 120), {}
            if name == "c_domino":
                return mix(*[(0.1 + i * 0.087, sfx_kon() * 0.6) for i in range(9)]), {}
            return mix(*[(x, sfx_pop()) for x in np.arange(0, 2.9, 0.2)]), {}

        def render(self, frame, tl, p, ctx):
            d = ImageDraw.Draw(frame)
            items, word = fn(tl, ctx)
            if name == "c_train":
                d.line([0, SG - 80, W, SG - 80], fill=RED, width=8)
            if name == "c_tug":
                d.line([0, SG - 50, W, SG - 50], fill=BROWN, width=12)
            for (x, y, rot, mode, s, mouth) in items:
                sp = char(ctx, ctx["t"] + x * 0.01, mode, int(s), mouth=mouth, shadow=False)
                if rot:
                    sp = sp.rotate(rot, resample=Image.BILINEAR)
                place(frame, sp, x, y, s)
            paste_c(frame, stamp(word, 84, COCOA, WHITE, angle=-5, max_w=640), W / 2 - 60, 1245)
            return frame
    return Crowd()


for spec in CROWDS:
    reg(spec[0], "countdown", spec[1], make_crowd(*spec))


for _n in list(NAMES):
    if not _n.startswith("s_"):
        GAGS[_n].render = staged(GAGS[_n].render, GAGS[_n].slot)
