"""突発ギャグ 追加の30種類（合計50種類）。gags.py から読み込まれる。"""
import math, random
import numpy as np
from PIL import Image, ImageDraw, ImageOps, ImageFilter

from gags import (gag, mix, stamp, paste_c, char, place, camera, shake, tint, sparkle, ease_out, font,
                  sfx_boing, sfx_don, sfx_rumble, sfx_whoosh, sfx_pop, sfx_scratch, sfx_glass, sfx_party,
                  sfx_musicbox, sfx_chiptune, sfx_wind, sfx_fall, sfx_explosion, noise, _t, _norm, speed_change,
                  W, H, SR, PINK, WHITE, COCOA, speed_lines, _C)

YEL, BLUE, GREEN, RED = (255, 214, 90), (110, 180, 255), (120, 210, 150), (230, 50, 60)


# ---------- 追加の効果音 ----------
def sfx_ding(f=1568):
    t = _t(1.0)
    return _norm(np.sin(2 * np.pi * f * t) * np.exp(-t * 4) + 0.4 * np.sin(2 * np.pi * f * 2.01 * t) * np.exp(-t * 6), 0.5)


def sfx_buzzer_ok():
    a, b = sfx_ding(1047), sfx_ding(1319)
    return mix((0, a), (0.18, b))


def sfx_buzzer_ng():
    t = _t(0.8)
    return _norm(np.sign(np.sin(2 * np.pi * 140 * t)) * 0.3 * (t < 0.35) + np.sign(np.sin(2 * np.pi * 110 * t)) * 0.3 * (t >= 0.42), 0.5)


def sfx_kiran():
    t = _t(0.8)
    return _norm(sum(np.sin(2 * np.pi * f * t) * np.exp(-t * (5 + i * 2)) for i, f in enumerate((2093, 2637, 3136, 4186))), 0.4)


def sfx_kick_loop(sec=3.0, bpm=128):
    out = np.zeros(int(SR * sec), np.float32)
    t = _t(0.25)
    kick = np.sin(2 * np.pi * (50 + 120 * np.exp(-t * 30)) * t) * np.exp(-t * 12)
    hat = noise(0.05) * np.exp(-_t(0.05) * 60) * 0.3
    step = 60 / bpm
    k = 0
    while k * step < sec:
        s = int(SR * k * step)
        out[s:s + len(kick)] += kick[:max(0, len(out) - s)]
        s2 = int(SR * (k + 0.5) * step)
        out[s2:s2 + len(hat)] += hat[:max(0, len(out) - s2)]
        k += 1
    return _norm(out, 0.7)


def sfx_inflate(sec=1.6):
    t = _t(sec)
    return _norm(np.sin(2 * np.pi * np.cumsum(200 + 900 * t / sec) / SR) * 0.3 + noise(sec, 6) * 0.2, 0.4)


def sfx_reel(sec=1.2):
    out = np.zeros(int(SR * sec), np.float32)
    click = noise(0.01) * 0.6
    for k in range(int(sec / 0.04)):
        s = int(SR * k * 0.04)
        out[s:s + len(click)] += click
    return out


def sfx_glitch(sec=1.5):
    t = _t(sec)
    sq = np.sign(np.sin(2 * np.pi * (200 + 800 * (np.floor(t * 20) % 5)) * t)) * 0.25
    return _norm(sq * (np.floor(t * 13) % 2) + noise(sec) * 0.2 * (np.floor(t * 9) % 2), 0.5)


def sfx_pettan():
    t = _t(0.25)
    return _norm(np.sin(2 * np.pi * (90 + 60 * np.exp(-t * 30)) * t) * np.exp(-t * 18) + noise(0.25, 3) * np.exp(-t * 40) * 0.5, 0.8)


def sfx_sizzle(sec=2.5):
    t = _t(sec)
    return _norm(noise(sec) * (0.5 + 0.5 * np.abs(np.sin(2 * np.pi * 13 * t))) * 0.5, 0.35)


def sfx_kon():
    t = _t(0.6)
    return _norm(np.sin(2 * np.pi * 600 * t) * np.exp(-t * 14) + np.sin(2 * np.pi * 1210 * t) * np.exp(-t * 20) * 0.5, 0.7)


def sfx_tarai():
    t = _t(1.4)
    return _norm(sum(np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, d in ((420, 3), (1130, 4), (2240, 6), (3390, 8))), 0.8)


def sfx_jingle(sec=1.4):
    notes = [784, 988, 1175, 1568]
    out = np.zeros(int(SR * sec), np.float32)
    for i, f in enumerate(notes):
        t = _t(0.5)
        n = np.sin(2 * np.pi * f * t) * np.exp(-t * 5) * 0.3
        s = int(SR * i * 0.15)
        out[s:s + len(n)] += n[:max(0, len(out) - s)]
    return out


def ans_line(info, fmt):
    return info["tts"](fmt.format(a=info["ans_say"]), "normal")


def default_char(frame, ctx, mode="happy"):
    place(frame, char(ctx, ctx["t"], mode), ctx["cx"], ctx["ground"], ctx["size"])
    return frame


# ======================= reveal（10種）=======================
@gag("sushi", "reveal")
class Sushi:
    def audio(self, info, rng):
        a = ans_line(info, rng.choice(["へい、お待ち。正解は、{a}。", "へいらっしゃい。本日の正解は、{a}。"]))
        return mix((0, sfx_musicbox(2.0) * 0.5), (0.3, a)), dict(ans=info["ans_show"])

    def render(self, frame, tl, p, ctx):
        d = ImageDraw.Draw(frame)
        y = 1560
        d.rectangle([0, y - 20, W, y + 60], fill=(120, 90, 80))   # レーン
        for k in range(12):
            x = (k * 120 - tl * 300) % (W + 120) - 60
            d.line([x, y - 20, x, y + 60], fill=(90, 65, 60), width=6)
        x = -200 + tl * 420
        d.ellipse([x - 190, y - 70, x + 190, y + 30], fill=(250, 250, 250), outline=(60, 120, 200), width=10)   # 皿
        place(frame, char(ctx, ctx["t"], "happy", int(ctx["size"] * 0.9)), x, y - 40, ctx["size"])
        d.rounded_rectangle([x - 60, y - 280, x + 60, y - 240], 10, fill=(40, 40, 40))   # のり
        if tl > 0.8:
            paste_c(frame, stamp(f"正解「{p['ans']}」", 110, COCOA, WHITE, angle=-4), W / 2, 1140)
        return frame


@gag("newspaper", "reveal")
class Newspaper:
    def audio(self, info, rng):
        a = ans_line(info, "号外です。正解は、{a}。")
        return mix((0, sfx_whoosh(0.9)), (0.9, sfx_don()), (1.1, a)), dict(ans=info["ans_show"], head=rng.choice(["号外", "速報", "大スクープ"]))

    def render(self, frame, tl, p, ctx):
        k = ease_out(tl / 0.9)
        paper = _C.get(("paper", p["ans"], p["head"]))
        if paper is None:
            paper = Image.new("RGBA", (900, 1200), (245, 240, 225, 255))
            d = ImageDraw.Draw(paper)
            d.text((40, 30), "ぷよみ新聞", font=font(70), fill=(30, 30, 30))
            d.line([30, 130, 870, 130], fill=(30, 30, 30), width=6)
            d.rectangle([40, 160, 300, 420], fill=RED)
            d.text((70, 200), p["head"], font=font(min(110, int(220 / max(2, len(p['head']))))), fill=WHITE)
            d.text((330, 170), "正解は", font=font(90), fill=(30, 30, 30))
            f = font(200 if len(p["ans"]) <= 3 else max(60, int(560 / len(p["ans"]))))
            d.text((330, 280), p["ans"], font=f, fill=(30, 30, 30))
            for r in range(16):
                d.line([40, 640 + r * 32, 860, 640 + r * 32], fill=(150, 150, 140), width=8)
            sp = char(ctx, 0.3, "smug", 220, shadow=False)
            paper.paste(sp, (560, 700), sp)
            _C[("paper", p["ans"], p["head"])] = paper
        im = paper.rotate((1 - k) * 720, expand=True, resample=Image.BILINEAR)
        paste_c(frame, im, W / 2, H / 2, max(0.05, k * 1.0))
        return frame


@gag("space", "reveal")
class Space:
    def audio(self, info, rng):
        a = info["tts"](f"……宇宙規模で言うと。正解は、{info['ans_say']}。", "whisper")
        return mix((0, sfx_rumble(3.0) * 0.4), (0.4, a)), {}

    def render(self, frame, tl, p, ctx):
        im = Image.new("RGB", (W, H), (8, 6, 30))
        d = ImageDraw.Draw(im)
        r = random.Random(1)
        for _ in range(200):
            x, y = r.uniform(0, W), r.uniform(0, H)
            s = r.choice([2, 2, 3, 5])
            d.ellipse([x, y, x + s, y + s], fill=(255, 255, 255))
        d.ellipse([-300, 1400, 700, 2400], fill=(60, 120, 220))
        d.ellipse([-100, 1550, 300, 1800], fill=(90, 190, 120))
        sp = char(ctx, tl * 0.4, "smug", int(ctx["size"] * 1.4), shadow=False).rotate(tl * 30, resample=Image.BILINEAR)
        place(im, sp, W / 2 + math.sin(tl) * 80, 1000 + math.cos(tl * 0.8) * 60, ctx["size"])
        d.ellipse([W / 2 - 230, 600, W / 2 + 230, 1060], outline=(200, 230, 255), width=10)   # ヘルメット
        return im


@gag("sunglasses", "reveal")
class Sunglasses:
    def audio(self, info, rng):
        a = info["tts"](f"……フッ。正解は、{info['ans_say']}、だ。", "whisper")
        return mix((0, sfx_fall(0.6)), (0.6, sfx_don() * 0.6), (0.9, a)), {}

    def render(self, frame, tl, p, ctx):
        frame = default_char(frame, ctx, "smug")
        d = ImageDraw.Draw(frame)
        ey = ctx["ground"] - ctx["size"] * 0.5
        y = min(ey, -100 + tl * 2400)
        cx, s = ctx["cx"], ctx["size"]
        for sx in (-1, 1):
            d.rounded_rectangle([cx + sx * s * 0.16 - s * 0.14, y - s * 0.07, cx + sx * s * 0.16 + s * 0.14, y + s * 0.08], 18, fill=(15, 15, 20))
        d.line([cx - s * 0.03, y, cx + s * 0.03, y], fill=(15, 15, 20), width=10)
        if y >= ey:
            sparkle(d, cx + s * 0.28, ey - s * 0.05, 30, WHITE)
            paste_c(frame, stamp("キマった…", 110, WHITE, (20, 20, 20), angle=-6), W / 2 + 120, 1150)
        return frame


@gag("buzzer", "reveal")
class Buzzer:
    def audio(self, info, rng):
        a = ans_line(info, "ピンポーン。正解は、{a}。")
        return mix((0, sfx_buzzer_ok()), (0.6, a)), dict(ans=info["ans_show"])

    def render(self, frame, tl, p, ctx):
        d = ImageDraw.Draw(frame)
        k = ease_out(tl / 0.25)
        r = 380 * k
        d.ellipse([W / 2 - r, 900 - r, W / 2 + r, 900 + r], outline=RED, width=int(70 * k) + 1)   # 大きな○
        d.ellipse([ctx["cx"] - 120, ctx["ground"] - 40, ctx["cx"] + 120, ctx["ground"] + 40], fill=(200, 30, 40))   # 早押しボタン
        press = 30 if tl < 0.2 else 0
        place(frame, char(ctx, ctx["t"], "happy"), ctx["cx"], ctx["ground"] - 60 + press, ctx["size"])
        if tl > 0.6:
            paste_c(frame, stamp(p["ans"], 160, RED, WHITE), W / 2, 900)
        return frame


@gag("fakeout", "reveal")
class Fakeout:
    def audio(self, info, rng):
        a = info["tts"]("……残念。", "whisper")
        b = ans_line(info, "……と、思わせて。正解は、{a}。")
        return mix((0, sfx_buzzer_ng()), (0.7, a), (1.8, sfx_scratch()), (2.3, sfx_buzzer_ok()), (2.8, b)), dict(ans=info["ans_show"])

    def render(self, frame, tl, p, ctx):
        d = ImageDraw.Draw(frame)
        if tl < 1.8:
            frame = tint(frame, (40, 40, 80), 0.35)
            d = ImageDraw.Draw(frame)
            s = 360
            d.line([W / 2 - s, 900 - s, W / 2 + s, 900 + s], fill=(60, 90, 220), width=70)
            d.line([W / 2 + s, 900 - s, W / 2 - s, 900 + s], fill=(60, 90, 220), width=70)
            return default_char(frame, ctx, "deadpan")
        d.ellipse([W / 2 - 380, 520, W / 2 + 380, 1280], outline=RED, width=70)
        paste_c(frame, stamp("…と思わせて正解！", 90, RED, WHITE, angle=-5), W / 2, 1400)
        return default_char(frame, ctx, "happy")


@gag("calligraphy", "reveal")
class Calligraphy:
    def audio(self, info, rng):
        a = info["tts"](f"……いざ。正解は、{info['ans_say']}。", "whisper")
        return mix((0, sfx_whoosh(0.7)), (0.8, sfx_whoosh(0.7)), (1.5, sfx_don() * 0.5), (0.5, a)), dict(ans=info["ans_show"])

    def render(self, frame, tl, p, ctx):
        im = Image.new("RGB", (W, H), (246, 240, 226))
        d = ImageDraw.Draw(im)
        txt = p["ans"]
        f = font(min(420, int(900 / max(1, len(txt)))), ctx["serif"])
        layer = Image.new("L", (W, H), 0)
        ImageDraw.Draw(layer).text((W / 2, 820), txt, font=f, fill=255, anchor="mm")
        k = min(1, tl / 1.4)   # 筆で書いていく（左から現れる）
        m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m).rectangle([0, 0, int(W * k), H], fill=255)
        ink = Image.new("RGB", (W, H), (20, 20, 20))
        im.paste(ink, (0, 0), Image.composite(layer, Image.new("L", (W, H), 0), m))
        d.rectangle([W - 200, 1150, W - 120, 1230], fill=RED)   # 落款
        d.text((W - 190, 1158), "ぷ", font=font(56), fill=WHITE)
        # 筆を持つぷよみ
        place(im, char(ctx, ctx["t"], "smug"), ctx["cx"], ctx["ground"], ctx["size"])
        bx = 100 + W * 0.85 * k
        d.line([bx, 600, bx + 60, 760], fill=(120, 80, 40), width=24)
        d.ellipse([bx + 40, 740, bx + 90, 800], fill=(20, 20, 20))
        return im


@gag("weather", "reveal")
class Weather:
    def audio(self, info, rng):
        a = ans_line(info, "お天気です。あしたの正解は、{a}、でしょう。")
        return mix((0, sfx_jingle()), (1.2, a)), dict(ans=info["ans_show"])

    def render(self, frame, tl, p, ctx):
        im = Image.new("RGB", (W, H), (120, 190, 240))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, W, 200], fill=(40, 80, 160))
        d.text((50, 60), "ぷよみ天気予報", font=font(70), fill=WHITE)
        # 日本列島っぽい形
        for x, y, r in [(700, 700, 90), (640, 820, 110), (580, 960, 120), (520, 1080, 90), (450, 1160, 70), (800, 560, 70)]:
            d.ellipse([x - r, y - r * 0.8, x + r, y + r * 0.8], fill=(110, 200, 120))
        for x, y in [(700, 640), (560, 960)]:   # 晴れマーク
            d.ellipse([x - 50, y - 50, x + 50, y + 50], fill=YEL)
        d.rounded_rectangle([90, 1240, W - 90, 1400], 30, fill=WHITE)
        d.text((W / 2, 1320), f"あしたの正解：{p['ans']}", font=font(64), fill=COCOA, anchor="mm")
        place(im, char(ctx, ctx["t"], "talk", mouth=abs(math.sin(tl * 9))), ctx["cx"], ctx["ground"], ctx["size"])
        d.line([ctx["cx"] + 100, ctx["ground"] - 200, 620, 900], fill=(80, 60, 50), width=8)   # 指し棒
        return im


@gag("grill", "reveal")
class Grill:
    def audio(self, info, rng):
        a = ans_line(info, "あつい。正解は、{a}。……ぷくー。")
        return mix((0, sfx_sizzle(3.2)), (0.3, a), (2.2, sfx_inflate(0.8))), dict(ans=info["ans_show"])

    def render(self, frame, tl, p, ctx):
        d = ImageDraw.Draw(frame)
        gx, gy = ctx["cx"] + 120, ctx["ground"] + 10
        d.rectangle([gx - 280, gy - 10, gx + 280, gy + 160], fill=(60, 50, 50))   # 七輪
        for k in range(7):
            d.line([gx - 260, gy + k * 6 - 20, gx + 260, gy + k * 6 - 20], fill=(150, 150, 150), width=3)
        for k in range(6):   # 炎
            fx = gx - 200 + k * 80
            fh = 40 + 20 * math.sin(tl * 15 + k)
            d.polygon([(fx - 25, gy + 20), (fx + 25, gy + 20), (fx, gy + 20 - fh)], fill=(255, 140, 40))
        puff = ease_out((tl - 2.0) / 0.6) if tl > 2.0 else 0
        sp = char(ctx, ctx["t"], "angry" if tl < 2.0 else "happy", shadow=False)
        sp = sp.resize((sp.width, int(sp.height * (1 + 0.6 * puff))))
        frame.paste(sp, (int(gx - sp.width / 2), int(gy - 20 - sp.height + ctx["size"] * 0.25)), sp)
        for i in range(4):   # 湯気
            yy = gy - 300 - ((tl * 150 + i * 70) % 260)
            d.arc([gx - 100 + i * 60, yy, gx - 60 + i * 60, yy + 60], 90, 270, fill=WHITE, width=6)
        if tl > 2.2:
            paste_c(frame, stamp("ぷく〜っ", 120, PINK, WHITE, angle=-6), W / 2, 1150)
        paste_c(frame, stamp(f"正解：{p['ans']}", 80, COCOA, WHITE), W / 2, 1290)
        return frame


@gag("crown", "reveal")
class Crown:
    def audio(self, info, rng):
        a = ans_line(info, "正解は、{a}。……王の、正解だ。")
        return mix((0, sfx_jingle()), (0.4, a), (0.1, sfx_kiran())), dict(ans=info["ans_show"])

    def render(self, frame, tl, p, ctx):
        d = ImageDraw.Draw(frame)
        for k in range(16):   # 赤じゅうたんと光
            a = k * math.pi / 8 + tl
            d.polygon([(ctx["cx"], ctx["ground"] - 200), (ctx["cx"] + math.cos(a) * 1400, ctx["ground"] - 200 + math.sin(a) * 1400),
                       (ctx["cx"] + math.cos(a + 0.1) * 1400, ctx["ground"] - 200 + math.sin(a + 0.1) * 1400)], fill=(255, 230, 140))
        d.rectangle([0, ctx["ground"] - 20, W, H], fill=(190, 30, 50))
        place(frame, char(ctx, ctx["t"], "smug", int(ctx["size"] * 1.2)), ctx["cx"] + 60, ctx["ground"], ctx["size"])
        cx, top = ctx["cx"] + 60, ctx["ground"] - ctx["size"] * 1.15 - max(0, 300 - tl * 900)
        d.polygon([(cx - 110, top + 90), (cx - 110, top), (cx - 55, top + 50), (cx, top - 20), (cx + 55, top + 50),
                   (cx + 110, top), (cx + 110, top + 90)], fill=YEL, outline=(180, 130, 20))
        paste_c(frame, stamp(f"正解：{p['ans']}", 110, (200, 140, 20), WHITE, angle=-4), W / 2, 1120)
        return frame


# ======================= countdown（10種・3秒）=======================
@gag("star", "countdown")
class Star:
    def audio(self, info, rng):
        return mix((0, sfx_don() * 0.6), (0.1, sfx_whoosh(1.0)), (1.2, sfx_kiran()), (2.5, sfx_fall(0.5))), {}

    def render(self, frame, tl, p, ctx):
        d = ImageDraw.Draw(frame)
        if tl < 1.2:   # 遠くへ飛んでいく
            k = tl / 1.2
            s = int(ctx["size"] * (1 - 0.9 * k))
            x = ctx["cx"] + (W - 200 - ctx["cx"]) * k
            y = ctx["ground"] - 1300 * math.sin(k * math.pi / 2)
            place(frame, char(ctx, ctx["t"], "angry", max(20, s), shadow=False).rotate(tl * 900, resample=Image.BILINEAR), x, y, ctx["size"])
        elif tl < 2.5:   # 星になる
            sparkle(d, W - 200, 330, 40 + 20 * math.sin(tl * 20), YEL)
            paste_c(frame, stamp("キラーン☆", 110, YEL, COCOA, angle=-8), W / 2, 330)
        else:   # 落ちて戻る
            y = min(ctx["ground"], -200 + (tl - 2.5) * 5000)
            place(frame, char(ctx, ctx["t"], "deadpan"), ctx["cx"], y, ctx["size"])
        return frame


@gag("banana", "countdown")
class Banana:
    def audio(self, info, rng):
        return mix((0.6, sfx_whoosh(0.4)), (1.0, sfx_don()), (2.4, sfx_boing())), {}

    def render(self, frame, tl, p, ctx):
        d = ImageDraw.Draw(frame)
        bx, by = ctx["cx"] + 260, ctx["ground"] + 10
        d.polygon([(bx - 70, by), (bx - 20, by - 40), (bx, by - 10), (bx + 30, by - 45), (bx + 70, by)], fill=YEL, outline=(140, 110, 20))
        if tl < 0.7:
            x = ctx["cx"] + 260 * (tl / 0.7)
            place(frame, char(ctx, ctx["t"], "happy"), x, ctx["ground"], ctx["size"])
        elif tl < 2.4:
            k = min(1, (tl - 0.7) / 0.3)
            sp = char(ctx, ctx["t"], "deadpan" if tl > 1.0 else "angry").rotate(180 * k, resample=Image.BILINEAR)
            y = ctx["ground"] - 250 * math.sin(k * math.pi)
            place(frame, sp, bx, y + (ctx["size"] * 0.5 if k >= 1 else 0), ctx["size"])
            if tl > 1.0:
                paste_c(frame, stamp("ツルッ！", 120, COCOA, WHITE, angle=10), W / 2, 1150)
                for i in range(3):
                    sparkle(d, bx - 80 + i * 80, ctx["ground"] - 180 - math.sin(tl * 8 + i) * 20, 26, YEL)
        else:
            place(frame, char(ctx, ctx["t"], "happy"), bx, ctx["ground"], ctx["size"])
        return frame


@gag("fishing", "countdown")
class Fishing:
    def audio(self, info, rng):
        return mix((0, sfx_reel(1.0)), (1.0, sfx_whoosh(0.5)), (1.6, sfx_reel(0.8)), (2.5, sfx_don() * 0.6)), {}

    def render(self, frame, tl, p, ctx):
        d = ImageDraw.Draw(frame)
        cx = ctx["cx"]
        if tl < 1.0:
            hy = -50 + (ctx["ground"] - ctx["size"] * 0.8) * (tl / 1.0)
            y = ctx["ground"]
        elif tl < 2.5:
            hy = ctx["ground"] - ctx["size"] * 0.8 - (tl - 1.0) * 1600
            y = hy + ctx["size"] * 0.8
        else:
            hy, y = -100, min(ctx["ground"], -300 + (tl - 2.5) * 5000)
        d.line([cx, 0, cx, hy], fill=(60, 60, 60), width=4)
        d.arc([cx - 30, hy - 10, cx + 30, hy + 50], 0, 200, fill=(120, 120, 130), width=8)
        place(frame, char(ctx, ctx["t"], "angry" if 1.0 < tl < 2.5 else "think"), cx, y, ctx["size"])
        if 1.0 < tl < 2.5:
            paste_c(frame, stamp("釣られた！？", 110, COCOA, WHITE, angle=-6), W / 2, 330)
        return frame


@gag("warp", "countdown")
class Warp:
    def audio(self, info, rng):
        z = mix(*[(x, speed_change(sfx_whoosh(0.3), 0.6)) for x in (0.0, 0.7, 1.4, 2.1)])
        return mix((0, z), (0, sfx_glitch(3.0) * 0.4)), dict(seed=rng.randint(0, 999))

    def render(self, frame, tl, p, ctx):
        r = random.Random(p["seed"] + int(tl / 0.7))
        x, y = r.uniform(180, W - 180), r.uniform(500, 1700)
        ph = (tl % 0.7) / 0.7
        sp = char(ctx, ctx["t"], "smug", shadow=False)
        if ph < 0.25 or ph > 0.85:   # 消える・現れるときはノイズ状
            rr, g, b, a = sp.split()
            sp = Image.merge("RGBA", (rr, g.transform(g.size, Image.AFFINE, (1, 0, -20, 0, 1, 0)), b, a))
            for k in range(0, sp.height, 12):
                band = sp.crop((0, k, sp.width, k + 6))
                sp.paste(band, (int(r.uniform(-60, 60)), k))
        place(frame, sp, x, y, ctx["size"])
        return frame


@gag("kaleido", "countdown")
class Kaleido:
    def audio(self, info, rng):
        return sfx_musicbox(3.0) * 0.6, {}

    def render(self, frame, tl, p, ctx):
        frame = default_char(frame, ctx, "happy")
        half = frame.crop((0, 0, W // 2, H // 2)).resize((W // 2, H // 2))
        out = Image.new("RGB", (W, H))
        out.paste(half, (0, 0))
        out.paste(ImageOps.mirror(half), (W // 2, 0))
        out.paste(ImageOps.flip(half), (0, H // 2))
        out.paste(ImageOps.flip(ImageOps.mirror(half)), (W // 2, H // 2))
        out = out.rotate(tl * 40, resample=Image.BILINEAR, fillcolor=(255, 214, 226))
        place(out, char(ctx, ctx["t"], "happy", int(ctx["size"] * 1.3), shadow=False), W / 2, H / 2 + 300, ctx["size"])
        return out


@gag("balloon", "countdown")
class Balloon:
    def audio(self, info, rng):
        return mix((0, sfx_inflate(1.6)), (2.0, sfx_explosion() * 0.6), (2.5, sfx_fall(0.4))), {}

    def render(self, frame, tl, p, ctx):
        d = ImageDraw.Draw(frame)
        if tl < 2.0:
            k = ease_out(tl / 1.4)
            s = int(ctx["size"] * (1 + 1.8 * k))
            y = ctx["ground"] - 700 * max(0, (tl - 1.2) / 0.8)
            place(frame, char(ctx, ctx["t"], "deadpan", s, shadow=False), ctx["cx"] + 200 * k, y, s)
            d.line([ctx["cx"] + 200 * k, y + s * 0.2, ctx["cx"] + 200 * k + 30, y + 400], fill=(120, 120, 120), width=4)
        elif tl < 2.5:
            for i in range(14):
                a = i * math.pi / 7
                rr = 300 * ((tl - 2.0) / 0.5)
                d.line([W / 2 + 120 + math.cos(a) * rr * 0.5, 800 + math.sin(a) * rr * 0.5,
                        W / 2 + 120 + math.cos(a) * rr, 800 + math.sin(a) * rr], fill=COCOA, width=10)
            paste_c(frame, stamp("パーン！", 140, RED, WHITE), W / 2, 800)
        else:
            y = min(ctx["ground"], -200 + (tl - 2.5) * 5000)
            place(frame, char(ctx, ctx["t"], "deadpan"), ctx["cx"], y, ctx["size"])
        return frame


@gag("disco", "countdown")
class Disco:
    def audio(self, info, rng):
        return sfx_kick_loop(3.0), {}

    def render(self, frame, tl, p, ctx):
        frame = tint(frame, (20, 0, 40), 0.75)
        d = ImageDraw.Draw(frame)
        for k in range(10):   # ミラーボールの光
            a = k * 0.63 + tl * 2
            col = [(255, 80, 160), (80, 200, 255), (255, 230, 80), (140, 255, 140)][k % 4]
            d.polygon([(W / 2, 200), (W / 2 + math.cos(a) * 1500, 200 + abs(math.sin(a)) * 1800),
                       (W / 2 + math.cos(a + 0.06) * 1500, 200 + abs(math.sin(a + 0.06)) * 1800)], fill=col)
        d.ellipse([W / 2 - 80, 120, W / 2 + 80, 280], fill=(200, 200, 220))
        beat = abs(math.sin(tl * math.pi * 128 / 60))
        sp = char(ctx, ctx["t"], "smug", int(ctx["size"] * (1 + 0.1 * beat))).rotate(math.sin(tl * 7) * 18, resample=Image.BILINEAR)
        place(frame, sp, W / 2 + math.sin(tl * 4) * 150, ctx["ground"] - beat * 60, ctx["size"])
        paste_c(frame, stamp("フィーバー！", 100, (255, 90, 170), WHITE, angle=-6), W / 2, 420)
        return frame


@gag("rain", "countdown")
class Rain:
    def audio(self, info, rng):
        return mix(*[(x, sfx_pop()) for x in np.arange(0.1, 2.9, 0.09)]), dict(seed=rng.randint(0, 99))

    def render(self, frame, tl, p, ctx):
        r = random.Random(p["seed"])
        for i in range(60):
            x = r.uniform(40, W - 40)
            st = r.uniform(0, 2.4)
            y = (tl - st) * 1800 - 100
            if -100 < y < H + 200:
                s = int(r.uniform(70, 150))
                sp = char(ctx, ctx["t"] + i, ["happy", "deadpan", "smug", "angry"][i % 4], s, shadow=False)
                place(frame, sp, x, min(y, 1880), s)
        paste_c(frame, stamp("ぷよみ、ときどき、ぷよみ", 70, BLUE, WHITE), W / 2, 330)
        return frame


@gag("mochitsuki", "countdown")
class Mochitsuki:
    def audio(self, info, rng):
        hits = [(x, sfx_pettan()) for x in np.arange(0.2, 2.8, 0.42)]
        calls = [(x + 0.2, info["tts"]("はいっ", "normal") * 0.6) for x in np.arange(0.2, 2.8, 0.84)]
        return mix(*hits, *calls), {}

    def render(self, frame, tl, p, ctx):
        d = ImageDraw.Draw(frame)
        ux, uy = ctx["cx"] + 140, ctx["ground"] + 20
        d.rectangle([ux - 200, uy - 30, ux + 200, uy + 180], fill=(150, 100, 60), outline=(90, 60, 30), width=8)   # 臼
        ph = ((tl - 0.2) % 0.42) / 0.42
        squash = 0.55 if ph < 0.15 else 1.0
        sp = char(ctx, ctx["t"], "deadpan" if squash < 1 else "happy", shadow=False)
        sp = sp.resize((int(sp.width * (1.5 - 0.5 * squash)), int(sp.height * squash)))
        frame.paste(sp, (int(ux - sp.width / 2), int(uy - sp.height + ctx["size"] * 0.25 * squash)), sp)
        ang = -60 + 70 * (1 - min(1, ph / 0.15)) if ph < 0.15 else -60 * min(1, (ph - 0.15) / 0.5)   # 杵
        a = math.radians(ang - 30)
        hx, hy = ux + 260, uy - 520
        ex, ey = hx + math.cos(a) * -340, hy - math.sin(a) * -340
        d.line([hx, hy, ex, ey], fill=(170, 120, 70), width=26)
        d.rounded_rectangle([ex - 90, ey - 50, ex + 90, ey + 50], 30, fill=(170, 120, 70))
        if ph < 0.2:
            paste_c(frame, stamp("ぺったん！", 110, COCOA, WHITE, angle=-6), W / 2, 330)
        return frame


@gag("snowman", "countdown")
class Snowman:
    def audio(self, info, rng):
        return mix((0, sfx_wind(3.0) * 0.6), (1.4, info["tts"]("……さむい。", "whisper"))), dict(seed=rng.randint(0, 99))

    def render(self, frame, tl, p, ctx):
        frame = tint(frame, (210, 230, 255), 0.45)
        d = ImageDraw.Draw(frame)
        r = random.Random(p["seed"])
        for _ in range(140):
            x0, sp = r.uniform(0, W), r.uniform(100, 300)
            y = (r.uniform(0, H) + tl * sp) % H
            x = x0 + math.sin(tl * 2 + x0) * 20
            d.ellipse([x, y, x + 10, y + 10], fill=WHITE)
        k = ease_out(tl / 1.0)
        s = ctx["size"]
        base = char(ctx, ctx["t"], "deadpan", int(s * 1.2), shadow=False)
        place(frame, base, ctx["cx"], ctx["ground"], s)
        top = char(ctx, ctx["t"], "think", int(s * 0.8), shadow=False)
        place(frame, top, ctx["cx"] + math.sin(tl * 30) * 6, ctx["ground"] - s * 0.75 * k, s * 0.8)
        d.rectangle([ctx["cx"] - 70, ctx["ground"] - s * 0.75 * k - s * 0.8, ctx["cx"] + 70, ctx["ground"] - s * 0.75 * k - s * 0.7], fill=(200, 40, 50))
        paste_c(frame, stamp("ゆきだるま化", 100, BLUE, WHITE, angle=-5), W / 2, 330)
        return frame


# ======================= after（10種）=======================
@gag("catears", "after")
class Catears:
    def audio(self, info, rng):
        a = info["tts"](rng.choice(["……にゃ。", "……にゃーん。", "……今のは、忘れるにゃ。"]), "whisper")
        return mix((0, sfx_pop()), (0.4, a)), {}

    def render(self, frame, tl, p, ctx):
        frame = default_char(frame, ctx, "smug")
        d = ImageDraw.Draw(frame)
        cx, top, s = ctx["cx"], ctx["ground"] - ctx["size"] * 0.85, ctx["size"]
        pop = ease_out(tl / 0.2)
        for sx in (-1, 1):
            x = cx + sx * s * 0.28
            d.polygon([(x - s * 0.13, top + 20), (x + sx * s * 0.05, top - s * 0.3 * pop), (x + s * 0.13, top + 20)], fill=WHITE, outline=COCOA)
            d.polygon([(x - s * 0.07, top + 15), (x + sx * s * 0.03, top - s * 0.18 * pop), (x + s * 0.07, top + 15)], fill=(255, 180, 200))
        for sx in (-1, 1):   # ひげ
            for k in (-1, 0, 1):
                d.line([cx + sx * s * 0.25, top + s * 0.55 + k * 12, cx + sx * s * 0.5, top + s * 0.5 + k * 22], fill=COCOA, width=3)
        if tl > 0.4:
            paste_c(frame, stamp("にゃ。", 130, PINK, WHITE, angle=-6), W / 2 + 100, 1150)
        return frame


@gag("tarai", "after")
class Tarai:
    def audio(self, info, rng):
        return mix((0, sfx_fall(0.6)), (0.6, sfx_tarai()), (1.5, info["tts"]("……いたい。", "whisper"))), {}

    def render(self, frame, tl, p, ctx):
        frame = default_char(frame, ctx, "deadpan" if tl > 0.6 else "happy")
        d = ImageDraw.Draw(frame)
        top = ctx["ground"] - ctx["size"] * 0.8
        y = min(top - 40, -200 + tl * 2600) if tl < 0.9 else top - 40 + (tl - 0.9) * 1500
        x = ctx["cx"] + (0 if tl < 0.6 else (tl - 0.6) * 300)
        d.polygon([(x - 170, y), (x + 170, y), (x + 120, y + 80), (x - 120, y + 80)], fill=(220, 200, 120), outline=(150, 120, 50))
        if 0.6 < tl:
            paste_c(frame, stamp("ガーン", 140, (180, 150, 40), WHITE, angle=8), W / 2 + 120, 1150)
            for i in range(3):
                a = tl * 6 + i * 2.1
                sparkle(d, ctx["cx"] + math.cos(a) * 140, top - 60 + math.sin(a) * 40, 26, YEL)
            return shake(frame, 16 if tl < 0.9 else 0, ctx["rng"])
        return frame


@gag("glitch", "after")
class Glitch:
    def audio(self, info, rng):
        return mix((0, sfx_glitch(1.8)), (1.9, info["tts"]("……失礼。", "whisper"))), dict(seed=rng.randint(0, 999))

    def render(self, frame, tl, p, ctx):
        frame = default_char(frame, ctx, "deadpan")
        if tl > 1.8:
            return frame
        r = random.Random(p["seed"] + int(tl * 12))
        rr, g, b = frame.split()
        frame = Image.merge("RGB", (rr.transform(rr.size, Image.AFFINE, (1, 0, r.uniform(-30, 30), 0, 1, 0)), g,
                                    b.transform(b.size, Image.AFFINE, (1, 0, r.uniform(-30, 30), 0, 1, 0))))
        for _ in range(8):
            y, h = int(r.uniform(0, H)), int(r.uniform(10, 90))
            band = frame.crop((0, y, W, y + h))
            frame.paste(band, (int(r.uniform(-150, 150)), y))
        if int(tl * 8) % 2 == 0:
            paste_c(frame, stamp("ERROR: PUYOMI.EXE", 70, (0, 255, 120), (0, 0, 0)), W / 2, 700)
        return frame


@gag("squash", "after")
class Squash:
    def audio(self, info, rng):
        return mix((0, sfx_fall(0.4)), (0.4, sfx_don()), (1.6, sfx_boing(0.5, 300))), {}

    def render(self, frame, tl, p, ctx):
        d = ImageDraw.Draw(frame)
        top = ctx["ground"] - ctx["size"] * 0.9
        if tl < 0.4:
            py = -300 + (top + 300) * (tl / 0.4)
            sq = 1.0
        elif tl < 1.6:
            py, sq = ctx["ground"] - 40, 0.12
        else:
            py, sq = -300, min(1.0, 0.12 + (tl - 1.6) * 3)
        sp = char(ctx, ctx["t"], "deadpan", shadow=False)
        sp = sp.resize((int(sp.width * (2 - sq)), max(4, int(sp.height * sq))))
        frame.paste(sp, (int(ctx["cx"] - sp.width / 2), int(ctx["ground"] - sp.height + ctx["size"] * 0.25 * sq)), sp)
        d.rectangle([ctx["cx"] - 260, py - 200, ctx["cx"] + 260, py], fill=(110, 110, 120))   # プレス
        d.text((ctx["cx"], py - 100), "100t", font=font(90), fill=WHITE, anchor="mm")
        if 0.4 < tl < 1.6:
            paste_c(frame, stamp("ペチャンコ", 120, COCOA, WHITE, angle=-6), W / 2 + 120, 1150)
            return shake(frame, 20 if tl < 0.6 else 0, ctx["rng"])
        return frame


@gag("wanted", "after")
class Wanted:
    def audio(self, info, rng):
        return mix((0, sfx_don()), (0.5, info["tts"]("……指名手配。罪状、かわいすぎ。", "whisper"))), dict(
            price=rng.choice(["∞円", "100億円", "おもち1年分"]))

    def render(self, frame, tl, p, ctx):
        k = ease_out(tl / 0.3)
        poster = Image.new("RGBA", (760, 1000), (230, 205, 160, 255))
        d = ImageDraw.Draw(poster)
        d.rectangle([20, 20, 740, 980], outline=(90, 60, 30), width=10)
        d.text((380, 110), "WANTED", font=font(130), fill=(90, 50, 20), anchor="mm")
        sp = char(ctx, 0.2, "smug", 330, shadow=False)
        poster.paste(sp, (380 - sp.width // 2, 200), sp)
        d.text((380, 790), "ぷよみ", font=font(90), fill=(90, 50, 20), anchor="mm")
        d.text((380, 900), f"懸賞金 {p['price']}", font=font(64), fill=(160, 40, 30), anchor="mm")
        paste_c(frame, poster.rotate(-4, expand=True, resample=Image.BICUBIC), W / 2, 950, max(0.05, k))
        return frame


@gag("manga", "after")
class Manga:
    def audio(self, info, rng):
        return mix((0, sfx_whoosh(0.4)), (0.6, sfx_whoosh(0.4)), (1.2, sfx_don() * 0.6), (1.4, info["tts"]("……つづく。", "whisper"))), {}

    def render(self, frame, tl, p, ctx):
        im = Image.new("RGB", (W, H), WHITE)
        d = ImageDraw.Draw(im)
        panels = [(40, 260, 520, 900, "happy", "え？"), (560, 260, 1040, 900, "think", "…"), (40, 940, 1040, 1700, "gekiga", "ハッ！")]
        for i, (x0, y0, x1, y1, mode, word) in enumerate(panels):
            if tl < i * 0.6:
                break
            d.rectangle([x0, y0, x1, y1], outline=(0, 0, 0), width=8)
            s = int((x1 - x0) * 0.42)
            sp = char(ctx, ctx["t"], mode, s, shadow=False)
            im.paste(sp, (int((x0 + x1) / 2 - sp.width / 2), int(y1 - sp.height + s * 0.1)), sp)
            d.text((x0 + 40, y0 + 30), word, font=font(80), fill=(0, 0, 0))
        if tl > 1.4:
            d.text((W - 60, 1800), "つづく", font=font(70), fill=(0, 0, 0), anchor="rm")
        return im


@gag("zoomout", "after")
class Zoomout:
    def audio(self, info, rng):
        return mix((0, sfx_whoosh(1.6, False)), (1.6, info["tts"]("……ちっぽけな、悩みだったな。", "whisper"))), {}

    def render(self, frame, tl, p, ctx):
        frame = default_char(frame, ctx, "smug")
        k = min(1, tl / 1.6)
        sc = 1 - 0.93 * ease_out(k)
        im = Image.new("RGB", (W, H), (8, 6, 30))
        d = ImageDraw.Draw(im)
        r = random.Random(2)
        for _ in range(180):
            x, y = r.uniform(0, W), r.uniform(0, H)
            d.ellipse([x, y, x + 3, y + 3], fill=WHITE)
        er = 380 * ease_out(k)
        d.ellipse([W / 2 - er, H / 2 - er, W / 2 + er, H / 2 + er], fill=(60, 120, 220))
        small = frame.resize((max(2, int(W * sc)), max(2, int(H * sc))))
        im.paste(small, (int(W / 2 - small.width / 2), int(H / 2 - small.height / 2)))
        return im


@gag("kinako", "after")
class Kinako:
    def audio(self, info, rng):
        return mix((0, sfx_whoosh(1.2)), (1.3, info["tts"]("……きなこもち、に、なった。", "whisper"))), dict(seed=rng.randint(0, 99))

    def render(self, frame, tl, p, ctx):
        d = ImageDraw.Draw(frame)
        r = random.Random(p["seed"])
        for _ in range(220):
            x = r.uniform(ctx["cx"] - 300, ctx["cx"] + 300)
            y = (r.uniform(-H, 0) + tl * r.uniform(900, 1600))
            if 0 < y < ctx["ground"]:
                d.ellipse([x, y, x + 8, y + 8], fill=(214, 170, 90))
        sp = char(ctx, ctx["t"], "deadpan" if tl > 1.0 else "think")
        k = min(1, tl / 1.2)
        cover = Image.new("RGBA", sp.size, (214, 170, 90, 0))
        cover.putalpha(sp.split()[3].point(lambda v: int(v * 0.75 * k)))
        sp.alpha_composite(cover)
        place(frame, sp, ctx["cx"], ctx["ground"], ctx["size"])
        if tl > 1.2:
            paste_c(frame, stamp("きなこもち", 120, (170, 120, 50), WHITE, angle=-5), W / 2 + 120, 1150)
        return frame


@gag("doubletake", "after")
class Doubletake:
    def audio(self, info, rng):
        return mix((0, sfx_whoosh(0.3)), (0.9, sfx_whoosh(0.2)), (1.0, sfx_don() * 0.5), (1.2, info["tts"]("……え？", "normal"))), {}

    def render(self, frame, tl, p, ctx):
        if tl < 0.8:
            sp = char(ctx, ctx["t"], "talk", mouth=0.3)
            sp = ImageOps.mirror(sp) if tl > 0.3 else sp
            place(frame, sp, ctx["cx"] - (60 if tl > 0.3 else 0), ctx["ground"], ctx["size"])
            return frame
        z = 1 + 1.2 * ease_out((tl - 0.9) / 0.15) if tl > 0.9 else 1
        place(frame, char(ctx, ctx["t"], "angry" if tl < 1.1 else "deadpan", int(ctx["size"] * 1.1)), ctx["cx"] + 40, ctx["ground"], ctx["size"])
        frame = camera(frame, z, ctx["cx"] + 40, ctx["ground"] - ctx["size"] * 0.45)
        if tl > 1.0:
            paste_c(frame, stamp("二度見！", 130, RED, WHITE, angle=-8), W / 2, 500)
        return frame


@gag("eye", "after")
class Eye:
    def audio(self, info, rng):
        return mix((0, sfx_rumble(2.4) * 0.5), (1.4, info["tts"]("……見てるぞ。", "whisper"))), {}

    def render(self, frame, tl, p, ctx):
        im = Image.new("RGB", (W, H), WHITE)
        d = ImageDraw.Draw(im)
        blink = 0.95 < (tl % 1.6) / 1.6
        cx, cy = W / 2 + math.sin(tl * 2) * 40, H / 2
        if blink:
            d.line([cx - 380, cy, cx + 380, cy], fill=COCOA, width=40)
        else:
            d.ellipse([cx - 360, cy - 460, cx + 360, cy + 460], fill=COCOA)
            d.ellipse([cx - 160 + 40, cy - 330, cx + 60, cy - 130], fill=WHITE)
            d.ellipse([cx + 90, cy + 80, cx + 160, cy + 150], fill=WHITE)
        d.ellipse([cx - 560, cy + 420, cx - 240, cy + 600], fill=(255, 160, 185))   # ほっぺ
        return im
