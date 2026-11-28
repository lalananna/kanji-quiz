"""突発ギャグ集（20種類）。
各ギャグは「音（セリフ・効果音）」と「1フレームごとの見た目」を持つ。
slot: reveal（正解の発表）/ countdown（カウントダウン中）/ after（解説のあとに割り込み）
同じクイズからは毎回同じ結果になるように、乱数はクイズIDと問題番号から作る。
"""
import math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

import puyomi

W, H, SR = 1080, 1920, 48000
ROOT = os.path.dirname(os.path.abspath(__file__))
MARU_K = os.path.join(ROOT, "fonts", "ZenMaruGothic-Black.ttf")
PINK, WHITE, COCOA = (240, 110, 150), (255, 255, 255), (92, 64, 78)

# ================= 効果音 =================
_rng = np.random.default_rng(11)


def _t(sec):
    return np.arange(int(SR * sec)) / SR


def _norm(y, v=0.8):
    return (y / (np.max(np.abs(y)) or 1) * v).astype(np.float32)


def noise(sec, smooth=1):
    n = _rng.normal(0, 1, int(SR * sec))
    if smooth > 1:
        n = np.convolve(n, np.ones(smooth) / smooth, mode="same")
    return n


def sfx_boing(dur=0.32, f0=420):
    t = _t(dur)
    f = f0 * np.exp(-t * 5) + 110
    return _norm(np.sin(2 * np.pi * np.cumsum(f) / SR + 3 * np.sin(2 * np.pi * 28 * t)) * np.exp(-t * 7), 0.45)


def sfx_don():
    t = _t(1.1)
    y = np.sin(2 * np.pi * (55 + 40 * np.exp(-t * 20)) * t) * np.exp(-t * 3.5) + noise(1.1) * np.exp(-t * 25) * 0.4
    return _norm(y, 0.85)


def sfx_rumble(sec=1.6):
    t = _t(sec)
    return _norm(noise(sec, 200) * (0.6 + 0.4 * np.sin(2 * np.pi * 7 * t)) * np.minimum(1, t * 4), 0.5)


def sfx_flex():
    t = _t(0.5)
    sweep = np.sin(2 * np.pi * np.cumsum(200 + 1600 * t) / SR) * np.exp(-t * 4) * 0.3
    ding = np.sin(2 * np.pi * 1760 * t) * np.exp(-t * 6) * 0.35
    return (sweep + np.roll(ding, int(SR * 0.18))).astype(np.float32)


def sfx_explosion():
    t = _t(1.6)
    return _norm(noise(1.6, 30) * np.exp(-t * 2.5) + np.sin(2 * np.pi * 45 * t) * np.exp(-t * 3), 0.95)


def sfx_thunder():
    t = _t(1.8)
    crack = noise(1.8) * np.exp(-t * 18)
    roll = noise(1.8, 400) * np.exp(-t * 1.5) * (1 + 0.5 * np.sin(2 * np.pi * 3 * t))
    return _norm(crack * 0.7 + roll * 3, 0.95)


def sfx_whoosh(sec=0.6, up=True):
    t = _t(sec)
    env = np.sin(np.pi * t / sec)
    n = noise(sec, 8)
    return _norm(n * env * (t / sec if up else 1 - t / sec + 0.2), 0.5)


def sfx_rocket(sec=1.4):
    t = _t(sec)
    return _norm(noise(sec, 20) * np.minimum(1, t * 3) + np.sin(2 * np.pi * (80 + 200 * t) * t) * 0.3, 0.8)


def sfx_fall(sec=0.9):
    t = _t(sec)
    f = 1800 - 1400 * t / sec
    return _norm(np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.6, 0.4)


def sfx_pop():
    t = _t(0.09)
    return _norm(np.sin(2 * np.pi * (900 - 5000 * t) * t) * np.exp(-t * 40), 0.4)


def sfx_scratch():
    t = _t(0.5)
    f = 300 + 900 * np.abs(np.sin(2 * np.pi * 3 * t))
    return _norm(np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.3 + noise(0.5, 4) * 0.4, 0.5)


def sfx_glass():
    t = _t(0.8)
    y = noise(0.8) * np.exp(-t * 9) + sum(np.sin(2 * np.pi * f * t) * np.exp(-t * (6 + i)) for i, f in enumerate((2100, 3300, 4700, 5900))) * 0.4
    return _norm(y, 0.8)


def sfx_party():
    t = _t(1.4)
    horn = np.sign(np.sin(2 * np.pi * (520 + 40 * np.sin(2 * np.pi * 6 * t)) * t)) * np.exp(-t * 1.2) * 0.25
    cheer = noise(1.4, 60) * np.minimum(1, t * 3) * 1.2
    pops = sum(np.roll(np.pad(sfx_pop(), (0, len(t) - len(sfx_pop()))), int(SR * x)) for x in (0.1, 0.25, 0.4, 0.62, 0.8))
    return _norm(horn + cheer + pops, 0.8)


def sfx_musicbox(sec=2.6):
    notes = [784, 659, 698, 587, 659, 523, 587, 494, 523, 659]
    out = np.zeros(int(SR * sec), np.float32)
    step = sec / len(notes)
    for i, f in enumerate(notes):
        t = _t(1.0)
        n = np.sin(2 * np.pi * f * t) * np.exp(-t * 4) * 0.25 + np.sin(2 * np.pi * f * 2 * t) * np.exp(-t * 6) * 0.08
        s = int(SR * i * step)
        out[s:s + len(n)] += n[:max(0, len(out) - s)]
    return out


def sfx_chiptune(sec=1.6):
    seq = [523, 659, 784, 1047, 784, 1047, 1319, 1568]
    out = np.zeros(int(SR * sec), np.float32)
    step = sec / len(seq)
    for i, f in enumerate(seq):
        t = _t(step * 0.9)
        n = np.sign(np.sin(2 * np.pi * f * t)) * 0.18
        s = int(SR * i * step)
        out[s:s + len(n)] += n[:max(0, len(out) - s)]
    return out


def sfx_wind(sec=3.0):
    t = _t(sec)
    return _norm(noise(sec, 30) * (0.6 + 0.4 * np.sin(2 * np.pi * 2.5 * t)), 0.5)


def sfx_drip():
    t = _t(0.25)
    return _norm(np.sin(2 * np.pi * (300 + 1500 * t) * t) * np.exp(-t * 20), 0.4)


def mix(*parts_at):
    end = max(int(st * SR) + len(a) for st, a in parts_at)
    out = np.zeros(end, np.float32)
    for st, a in parts_at:
        i = int(st * SR)
        out[i:i + len(a)] += a
    return out


def speed_change(x, factor):
    """再生速度を変える（高い声・低い声）"""
    idx = np.arange(0, len(x) - 1, factor)
    return np.interp(idx, np.arange(len(x)), x).astype(np.float32)


# ================= 見た目の道具 =================
_C = {}


def font(size, path=MARU_K):
    key = ("f", path, size)
    if key not in _C:
        _C[key] = ImageFont.truetype(path, size, index=0) if path.endswith(".ttc") else ImageFont.truetype(path, size)
    return _C[key]


def stamp(text, size, fill, stroke, angle=0, path=MARU_K, max_w=W - 60):
    key = ("s", text, size, fill, stroke, angle, path, max_w)
    if key not in _C:
        while True:
            f = font(size, path)
            bb = ImageDraw.Draw(Image.new("RGBA", (4, 4))).textbbox((0, 0), text, font=f, stroke_width=max(2, size // 9))
            if bb[2] - bb[0] + 40 <= max_w or size <= 40:
                break
            size -= 8
        im = Image.new("RGBA", (bb[2] - bb[0] + 40, bb[3] - bb[1] + 40), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((20 - bb[0], 20 - bb[1]), text, font=f, fill=fill, stroke_width=max(2, size // 9), stroke_fill=stroke)
        _C[key] = im.rotate(angle, expand=True, resample=Image.BICUBIC)
    return _C[key]


def paste_c(frame, im, cx, cy, scale=1.0):
    if scale != 1.0:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))))
    frame.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), im)


def char(ctx, t, mode="happy", size=None, mouth=0.0, shadow=True):
    return puyomi.draw(t, mode, mouth, size or ctx["size"], qfont=ctx["qfont"], shadow=shadow)


def place(frame, sp, cx, ground, size):
    frame.paste(sp, (int(cx - sp.width / 2), int(ground - sp.height + size * 0.25)), sp)


def camera(frame, zoom, cx, cy):
    """カメラを寄せる（zoom>1 で拡大）"""
    if zoom <= 1.001:
        return frame
    w, h = W / zoom, H / zoom
    x0 = min(max(0, cx - w / 2), W - w)
    y0 = min(max(0, cy - h / 2), H - h)
    return frame.crop((int(x0), int(y0), int(x0 + w), int(y0 + h))).resize((W, H), Image.BILINEAR)


def shake(frame, amp, rng):
    if amp < 1:
        return frame
    dx, dy = int(rng.uniform(-amp, amp)), int(rng.uniform(-amp, amp))
    out = Image.new("RGB", (W, H), (0, 0, 0))
    out.paste(frame, (dx, dy))
    return out


def tint(frame, color, alpha):
    return Image.blend(frame, Image.new("RGB", (W, H), color), max(0, min(1, alpha)))


def speed_lines(color=(0, 0, 0), cy=820, seed=5):
    key = ("speed", color, cy, seed)
    if key not in _C:
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        r = random.Random(seed)
        cx = W / 2
        for _ in range(170):
            a = r.uniform(0, 2 * math.pi)
            r0 = r.uniform(420, 560)
            w = r.uniform(0.004, 0.016)
            d.polygon([(cx + math.cos(a - w) * 2200, cy + math.sin(a - w) * 2200),
                       (cx + math.cos(a) * r0, cy + math.sin(a) * r0),
                       (cx + math.cos(a + w) * 2200, cy + math.sin(a + w) * 2200)], fill=color + (255,))
        _C[key] = im
    return _C[key]


def sparkle(d, cx, cy, r, fill):
    pts = []
    for i in range(8):
        a = math.pi / 4 * i - math.pi / 2
        rr = r if i % 2 == 0 else r * 0.3
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=fill)


def ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


# ================= ギャグ =================
# 各ギャグ： audio(info, rng) -> (音, パラメータdict)   render(frame, tl, p, ctx) -> frame
# info: ans_say（読み上げ用の答え）, ans_show（表示用の答え）, tts(text, style)
# ctx : size, ground, cx（ぷよみの位置）, qfont, t（全体の時刻）, rng, bg（その場面の背景）
GAGS = {}


def gag(name, slot):
    def deco(cls):
        cls.name, cls.slot = name, slot
        GAGS[name] = cls()
        return cls
    return deco


# ---------- reveal：正解の発表 ----------
@gag("gekiga", "reveal")
class Gekiga:
    def audio(self, info, rng):
        line = rng.choice(["……正解は。{a}、だ。", "……答えは、{a}。……覚えておけ。", "……{a}。それが、真実だ。"]).format(a=info["ans_say"])
        a = mix((0, sfx_don()), (0.2, sfx_rumble(2.4)), (0.5, info["tts"](line, "whisper")), )
        a = mix((0, a), (len(a) / SR - 0.1, sfx_don() * 0.7))
        return a, dict(fx=rng.choice(["ゴゴゴゴ…", "ドドドド…", "ズズズズ…"]), ans=f"正解は「{info['ans_show']}」")

    def render(self, frame, tl, p, ctx):
        frame = Image.new("RGB", (W, H), WHITE)
        frame.paste(speed_lines(), (0, 0), speed_lines())
        big = 500 + int(90 * ease_out(tl / 0.3))
        sp = char(ctx, ctx["t"], "gekiga", big, shadow=False)
        frame.paste(sp, (int(W / 2 - sp.width / 2), int(1080 - sp.height * 0.75)), sp)
        d = ImageDraw.Draw(frame)
        r = random.Random(int(tl * 3))
        for _ in range(7):   # 墨しぶき
            x, y, rr = r.uniform(60, W - 60), r.uniform(300, 1700), r.uniform(10, 46)
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(0, 0, 0))
        fx = stamp(p["fx"], 130, (0, 0, 0), WHITE, angle=8, path=ctx["serif"])
        frame.paste(fx, (30 + int(math.sin(tl * 45) * 8), 280), fx)
        if tl > 0.8:
            paste_c(frame, stamp(p["ans"], 150, (0, 0, 0), WHITE, angle=-4, path=ctx["serif"]), W / 2, 1480)
        if tl < 0.08:
            frame = tint(frame, WHITE, 0.8)
        return camera(frame, 1 + 0.08 * math.sin(tl * 2), W / 2, 900)


@gag("muscle", "reveal")
class Muscle:
    def audio(self, info, rng):
        cheer = rng.choice(["ふんっ！", "ぬぅんっ！", "はぁっ！"])
        a = mix((0, info["tts"](f"正解は、{info['ans_say']}。", "normal")))
        b = mix((0, sfx_flex()), (0.2, info["tts"](cheer, "shout")), (1.2, sfx_flex()), (1.9, sfx_flex()))
        return np.concatenate([a, np.zeros(int(SR * 0.1), np.float32), b]), dict(
            start_flex=len(a) / SR + 0.1, pose=rng.randrange(1000),
            word=rng.choice(["ムキッ！", "バルクッ！", "キレてる！", "仕上がってる！", "肩メロン！", "冷蔵庫か！"]))

    def render(self, frame, tl, p, ctx):
        if tl < p["start_flex"]:
            sp = char(ctx, ctx["t"], "happy")
            place(frame, sp, ctx["cx"], ctx["ground"], ctx["size"])
            return frame
        tm = tl - p["start_flex"]
        bodies = ctx.get("bodies")
        if bodies:
            frame = _photo_muscle(frame, tm, ctx, bodies[p["pose"] % len(bodies)])
        else:
            mu = puyomi.muscle(tm, 270, qfont=ctx["qfont"])
            frame.paste(mu, (int(W / 2 - mu.width / 2), int(1800 - mu.height)), mu)
        if tm > 0.45:
            pop = ease_out((tm - 0.45) / 0.15)
            paste_c(frame, stamp(p["word"], 150, PINK, WHITE, angle=10, max_w=W - 120), W / 2, 420, max(0.05, pop))
        return shake(frame, 10 if tm < 0.5 else 3, ctx["rng"])


def _photo_muscle(frame, tm, ctx, body):
    """写真のボディ（背景を切り抜き、元の頭は消したもの）＋ぷよみの顔。地面からせり上がる"""
    rise = ease_out(tm / 0.45)
    b = body["img"]
    target_h = 1500
    scale = min(target_h / b.height, (W * 1.15) / b.width)
    key = ("body", body["name"], round(scale, 3))
    if key not in _C:
        _C[key] = b.resize((int(b.width * scale), int(b.height * scale)), Image.LANCZOS)
    bi = _C[key]
    flex = 1 + 0.018 * math.sin(max(0, tm - 0.45) * 13)   # ピクピク
    bi2 = bi.resize((int(bi.width * flex), int(bi.height * flex))) if abs(flex - 1) > 0.002 else bi
    final_top = H - bi2.height - 20 + int(bi2.height * 0.12)
    top = int(H + (final_top - H) * rise)
    x = int(W / 2 - bi2.width / 2)
    # キラキラ後光
    d = ImageDraw.Draw(frame)
    if tm > 0.4:
        for k in range(14):
            a = k * math.pi / 7 + tm * 0.8
            d.polygon([(W / 2, top + 300), (W / 2 + math.cos(a) * 1600, top + 300 + math.sin(a) * 1600),
                       (W / 2 + math.cos(a + 0.12) * 1600, top + 300 + math.sin(a + 0.12) * 1600)], fill=(255, 236, 160))
    frame.paste(bi2, (x, top), bi2)
    hx = x + body["head"][0] * scale * flex
    hy = top + body["head"][1] * scale * flex
    hs = int(body["head_w"] * scale * 1.9)
    head = puyomi.draw(ctx["t"], "smug", 0, hs, qfont=ctx["qfont"], shadow=False)
    frame.paste(head, (int(hx - head.width / 2), int(hy - head.height * 0.62)), head)
    return frame


@gag("explosion", "reveal")
class Explosion:
    def audio(self, info, rng):
        a = info["tts"](f"正解は、{info['ans_say']}……", "normal")
        cough = info["tts"](rng.choice(["……けほっ。", "……ごほっ。……正解だ。", "……ふぅ。"]), "whisper")
        out = mix((0, a), (len(a) / SR, sfx_explosion()), (len(a) / SR + 1.3, cough))
        return out, dict(boom=len(a) / SR, ans=f"正解：{info['ans_show']}")

    def render(self, frame, tl, p, ctx):
        if tl < p["boom"]:
            sp = char(ctx, ctx["t"], "talk", mouth=0.5)
            place(frame, sp, ctx["cx"], ctx["ground"], ctx["size"])
            return frame
        tb = tl - p["boom"]
        d = ImageDraw.Draw(frame)
        if tb < 0.12:
            return Image.new("RGB", (W, H), WHITE)
        if tb < 0.9:   # 爆発の雲
            r = random.Random(3)
            for i in range(26):
                a = r.uniform(0, 2 * math.pi)
                dist = r.uniform(0, 1) * 520 * ease_out(tb / 0.5)
                x, y = ctx["cx"] + 200 + math.cos(a) * dist, 1300 + math.sin(a) * dist * 0.7
                rr = r.uniform(90, 200) * (1 - tb / 1.2)
                col = (255, int(140 + 100 * r.random()), 40) if tb < 0.4 else (120, 110, 110)
                d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=col)
            frame = shake(frame, 30, ctx["rng"])
        sp = char(ctx, ctx["t"], "burnt", int(ctx["size"] * 1.2))
        place(frame, sp, ctx["cx"] + 30, ctx["ground"], ctx["size"])
        d = ImageDraw.Draw(frame)
        for i in range(3):   # 煙
            yy = 1250 - ((tb * 120 + i * 60) % 200)
            d.ellipse([ctx["cx"] + 60 + i * 20, yy, ctx["cx"] + 110 + i * 20, yy + 50], fill=(170, 165, 165))
        if tb > 0.6:
            paste_c(frame, stamp(p["ans"], 120, (40, 40, 40), WHITE, angle=-3), W / 2 + 120, 1100)
        return frame


@gag("xray", "reveal")
class Xray:
    def audio(self, info, rng):
        a = info["tts"](f"正解は、{info['ans_say']}。", "normal")
        return mix((0, sfx_thunder()), (1.6, a)), dict(word=rng.choice(["ほねなし！？", "中身もぷよみ！？", "骨ゼロ！？"]))

    def render(self, frame, tl, p, ctx):
        flash = tl < 1.5 and int(tl * 14) % 2 == 0
        if tl < 1.5:
            base = Image.new("RGB", (W, H), (10, 20, 60) if flash else (230, 240, 255))
            d = ImageDraw.Draw(base)
            # 稲妻
            x, y = W / 2 + 120, 0
            pts = [(x, y)]
            r = random.Random(int(tl * 7))
            while y < 1300:
                x += r.uniform(-90, 90); y += r.uniform(80, 150); pts.append((x, y))
            d.line(pts, fill=(255, 255, 120), width=22)
            d.line(pts, fill=WHITE, width=8)
            # レントゲン：外側の輪郭と、中に小さいぷよみ
            big = int(ctx["size"] * 2.6)
            sp = char(ctx, ctx["t"], "happy", big, shadow=False)
            neg = ImageOps.invert(sp.convert("RGB"))
            neg.putalpha(sp.split()[3])
            place(base, neg, W / 2, 1500, big)
            tiny = char(ctx, ctx["t"], "happy", int(ctx["size"] * 0.55), shadow=False)
            place(base, tiny, W / 2, 1330, ctx["size"] * 0.55)
            if tl > 0.5:
                paste_c(base, stamp(p["word"], 140, (60, 220, 255), (0, 0, 40), angle=-5), W / 2, 500)
            return shake(base, 14, ctx["rng"])
        sp = char(ctx, ctx["t"], "happy")
        place(frame, sp, ctx["cx"], ctx["ground"], ctx["size"])
        return frame


@gag("rocket", "reveal")
class Rocket:
    def audio(self, info, rng):
        a = info["tts"](f"正解は、{info['ans_say']}！", "normal")
        L = len(a) / SR
        out = mix((0, a), (L, sfx_rocket(1.4)), (L + 1.5, sfx_fall(0.9)), (L + 2.4, sfx_don()))
        return out, dict(launch=L, word=rng.choice(["ドスン！", "ズシーン！", "おかえり！"]))

    def render(self, frame, tl, p, ctx):
        tr = tl - p["launch"]
        sp = char(ctx, ctx["t"], "happy")
        if tr < 0:
            place(frame, sp, ctx["cx"], ctx["ground"], ctx["size"])
            return frame
        d = ImageDraw.Draw(frame)
        if tr < 1.5:
            y = ctx["ground"] - (tr ** 2) * 2600
            for i in range(10):   # 炎と煙
                fy = y + 20 + i * 45
                rr = 60 - i * 3
                d.ellipse([ctx["cx"] - rr, fy - rr, ctx["cx"] + rr, fy + rr], fill=(255, 140 + i * 10, 40) if i < 4 else (220, 215, 215))
            place(frame, sp, ctx["cx"], y, ctx["size"])
            return shake(frame, 16, ctx["rng"])
        tf = tr - 1.5
        y = min(ctx["ground"], -200 + tf * 2400)
        place(frame, char(ctx, ctx["t"], "angry" if tf < 0.9 else "deadpan"), ctx["cx"] + 120, y, ctx["size"])
        if tf > 0.9:
            paste_c(frame, stamp(p["word"], 140, COCOA, WHITE, angle=-6), W / 2 + 80, 1150)
            return shake(frame, 22 if tf < 1.2 else 0, ctx["rng"])
        return frame


@gag("chipmunk", "reveal")
class Chipmunk:
    def audio(self, info, rng):
        a = info["tts"](f"正解は、{info['ans_say']}！やったね！", "normal")
        return speed_change(a, 1.9), dict(note=rng.choice(["※声が高くなっております", "※ヘリウムを吸いました", "※早送り中"]))

    def render(self, frame, tl, p, ctx):
        s = int(ctx["size"] * 0.45)
        sp = char(ctx, ctx["t"] * 3, "talk", s, mouth=abs(math.sin(tl * 30)))
        place(frame, sp, ctx["cx"] + math.sin(tl * 25) * 20, ctx["ground"], s)
        paste_c(frame, stamp(p["note"], 54, COCOA, WHITE), W / 2, 1150)
        return frame


@gag("slowmo", "reveal")
class Slowmo:
    def audio(self, info, rng):
        a = info["tts"](f"正解は、{info['ans_say']}。", "normal")
        return mix((0, speed_change(a, 0.55)), (0, sfx_rumble(len(a) / SR / 0.55) * 0.3)), {}

    def render(self, frame, tl, p, ctx):
        sp = char(ctx, tl * 0.25, "happy", int(ctx["size"] * 1.2))
        place(frame, sp, ctx["cx"] + 40, ctx["ground"], ctx["size"])
        g = ImageOps.grayscale(frame)
        frame = Image.merge("RGB", (g.point(lambda v: min(255, int(v * 1.08))), g, g.point(lambda v: int(v * 0.82))))
        d = ImageDraw.Draw(frame)
        d.rectangle([0, 0, W, 150], fill=(0, 0, 0))
        d.rectangle([0, H - 150, W, H], fill=(0, 0, 0))
        d.text((60, 175), "▶ SLOW MOTION ×0.25", font=font(44), fill=(255, 230, 120))
        return frame


@gag("party", "reveal")
class Party:
    def audio(self, info, rng):
        a = info["tts"](f"正解は、{info['ans_say']}！", "normal")
        return mix((0, a), (0.2, sfx_party()), (1.2, sfx_party())), dict(word=rng.choice(["大正解！！！", "天才！！！", "優勝！！！"]))

    def render(self, frame, tl, p, ctx):
        d = ImageDraw.Draw(frame)
        r = random.Random(9)
        for i in range(160):   # 紙吹雪
            x = (r.uniform(0, W) + math.sin(tl * 3 + i) * 40) % W
            y = (r.uniform(-H, 0) + tl * r.uniform(700, 1400)) % H
            col = [(255, 120, 160), (255, 210, 90), (120, 200, 255), (170, 140, 245), (120, 220, 170)][i % 5]
            d.rectangle([x, y, x + 18, y + 10], fill=col)
        for k in range(3):   # 花火
            cx, cy = 200 + k * 340, 420 + (k % 2) * 160
            rr = 60 + ((tl * 400 + k * 90) % 260)
            for j in range(16):
                a = j * math.pi / 8
                d.line([cx + math.cos(a) * rr * 0.6, cy + math.sin(a) * rr * 0.6, cx + math.cos(a) * rr, cy + math.sin(a) * rr],
                       fill=[(255, 120, 160), (255, 210, 90), (120, 200, 255)][k], width=6)
        for j in range(9):   # ちびぷよみ軍団
            s = 90
            sp = char(ctx, ctx["t"] + j * 0.37, "happy", s, shadow=False)
            place(frame, sp, 90 + j * 110, 1830 - abs(math.sin(tl * 8 + j)) * 80, s)
        place(frame, char(ctx, ctx["t"], "happy"), ctx["cx"], ctx["ground"], ctx["size"])
        sc = 1 + 0.08 * math.sin(tl * 14)
        hue = [(255, 80, 130), (255, 170, 40), (80, 170, 255), (150, 100, 240)][int(tl * 8) % 4]
        paste_c(frame, stamp(p["word"], 170, hue, WHITE, angle=-5), W / 2, 1120, sc)
        return frame


# ---------- countdown：カウントダウン中（3秒） ----------
@gag("zoom", "countdown")
class Zoom:
    def audio(self, info, rng):
        return mix(*[(x, sfx_boing(0.18, 600)) for x in np.arange(0, 2.9, 0.11)]), dict(ph=(rng.uniform(0, 5), rng.uniform(0, 5)))

    def render(self, frame, tl, p, ctx):
        def pos(t):
            return _tri(p["ph"][0] * 300 + 6200 * t, 150, 930), _tri(p["ph"][1] * 300 + 8300 * t, 380, 1700)
        for k in range(8, -1, -1):   # 残像
            tt = max(0, tl - k * 0.012)
            x, y = pos(tt)
            sp = char(ctx, ctx["t"], "happy", shadow=False)
            sp = sp.rotate((tt * 2400) % 360, resample=Image.BILINEAR)
            if k:
                sp.putalpha(sp.split()[3].point(lambda v, a=int(200 * (1 - k / 9)): v * a // 255))
            place(frame, sp, x, y, ctx["size"])
        frame = frame.filter(ImageFilter.BoxBlur(1))
        return shake(frame, 12, ctx["rng"])


def _tri(x, lo, hi):
    span = hi - lo
    m = x % (2 * span)
    return lo + (m if m < span else 2 * span - m)


@gag("clones", "countdown")
class Clones:
    def audio(self, info, rng):
        return mix(*[(i * 0.33, sfx_pop()) for i in range(8)], (2.8, sfx_pop() * 2)), dict(seed=rng.randint(0, 999))

    def render(self, frame, tl, p, ctx):
        n = min(128, 2 ** int(tl / 0.33))
        if tl > 2.8:
            n = 1
        r = random.Random(p["seed"])
        size = max(70, int(ctx["size"] * (1.0 if n == 1 else 1.6 / math.sqrt(n) * 1.6)))
        for i in range(n):
            x = r.uniform(80, W - 80) if n > 1 else ctx["cx"]
            y = r.uniform(420, 1800) if n > 1 else ctx["ground"]
            sp = char(ctx, ctx["t"] + i * 0.13, ["happy", "talk", "angry", "deadpan", "smug"][i % 5], size, mouth=0.6, shadow=False)
            place(frame, sp, x + math.sin(tl * 20 + i) * 6, y, size)
        if 0.3 < tl < 2.8:
            paste_c(frame, stamp(f"ぷよみ×{n}", 110, PINK, WHITE, angle=-4), W / 2, 330)
        return frame


@gag("giant", "countdown")
class Giant:
    def audio(self, info, rng):
        return mix((0, sfx_rumble(3.0)), (0, sfx_don()), (2.6, sfx_whoosh(0.4, False))), {}

    def render(self, frame, tl, p, ctx):
        grow = ease_out(tl / 0.6) if tl < 2.6 else max(0, 1 - (tl - 2.6) / 0.3)
        s = int(ctx["size"] * (1 + 4.2 * grow))
        sp = char(ctx, ctx["t"], "deadpan" if tl < 2.6 else "happy", s, shadow=False)
        place(frame, sp, ctx["cx"] + (W / 2 - ctx["cx"]) * grow, ctx["ground"] + 250 * grow, s)
        if 0.6 < tl < 2.6:
            paste_c(frame, stamp("ズゴゴゴ…", 120, COCOA, WHITE, angle=6), W / 2, 330)
        return shake(frame, 14 * grow, ctx["rng"])


@gag("melt", "countdown")
class Melt:
    def audio(self, info, rng):
        return mix(*[(x, sfx_drip()) for x in (0.4, 0.9, 1.3, 1.6)], (2.5, sfx_boing(0.4, 300))), {}

    def render(self, frame, tl, p, ctx):
        m = ease_out(tl / 2.0) if tl < 2.4 else max(0, 1 - (tl - 2.4) / 0.3)
        sp = char(ctx, ctx["t"], "deadpan" if m > 0.3 else "think", shadow=False)
        w = int(sp.width * (1 + 1.4 * m))
        h = max(10, int(sp.height * (1 - 0.72 * m)))
        sp2 = sp.resize((w, h))
        frame.paste(sp2, (int(ctx["cx"] - w / 2 + 120 * m), int(ctx["ground"] - h + ctx["size"] * 0.25)), sp2)
        d = ImageDraw.Draw(frame)
        for i in range(5):   # しずく
            x = ctx["cx"] - w / 3 + i * w / 6 + 120 * m
            yy = ctx["ground"] + ((tl * 300 + i * 70) % 160) * m
            d.ellipse([x - 14, yy - 20, x + 14, yy + 14], fill=WHITE, outline=COCOA, width=3)
        if 0.6 < tl < 2.4:
            paste_c(frame, stamp("とけた…", 110, COCOA, WHITE, angle=-5), W / 2 + 150, 1180)
        return frame


@gag("stretch", "countdown")
class Stretch:
    def audio(self, info, rng):
        return mix((0, sfx_whoosh(1.2, True)), (1.3, sfx_boing(0.6, 200)), (2.5, sfx_boing(0.4, 500))), {}

    def render(self, frame, tl, p, ctx):
        k = ease_out(tl / 1.2) if tl < 2.5 else max(0, 1 - (tl - 2.5) / 0.3)
        wob = 1 + 0.08 * math.sin(tl * 18) * k
        sp = char(ctx, ctx["t"], "smug", shadow=False)
        h = int(sp.height * (1 + 6 * k))
        w = int(sp.width * (1 - 0.35 * k) * wob)
        sp2 = sp.resize((max(10, w), h))
        frame.paste(sp2, (int(ctx["cx"] - w / 2 + 80 * k), int(ctx["ground"] - h + ctx["size"] * 0.25)), sp2)
        if 0.5 < tl < 2.5:
            paste_c(frame, stamp("の〜〜び〜〜る", 110, PINK, WHITE, angle=-90), W - 150, 1000)
        return frame


@gag("tornado", "countdown")
class Tornado:
    def audio(self, info, rng):
        return sfx_wind(3.0), dict(dirn=rng.choice([-1, 1]))

    def render(self, frame, tl, p, ctx):
        spin = min(1, tl / 0.8) if tl < 2.6 else max(0, 1 - (tl - 2.6) / 0.3)
        frame = frame.rotate(p["dirn"] * 8 * math.sin(tl * 6) * spin, resample=Image.BILINEAR, fillcolor=(255, 214, 226))
        d = ImageDraw.Draw(frame)
        cx, cy = ctx["cx"] + 200 * spin, ctx["ground"] - 250
        for i in range(10):   # 竜巻の線
            yy = cy - 400 + i * 80
            ww = 80 + i * 30
            ph = tl * 30 * p["dirn"] + i
            d.arc([cx - ww, yy - 20, cx + ww, yy + 20], math.degrees(ph) % 360, (math.degrees(ph) + 220) % 360,
                  fill=(160, 150, 170), width=8)
        sp = char(ctx, ctx["t"], "happy", shadow=False).rotate((tl * 3000 * p["dirn"] * spin) % 360, resample=Image.BILINEAR)
        place(frame, sp, cx, cy + 250 - 120 * spin, ctx["size"])
        return frame


# ---------- after：解説のあとに割り込み ----------
SHOUTS = ["メモしとけぇぇぇ！！", "テストに出るぞぉぉぉ！！", "明日だれかに話せぇぇ！！", "ここ大事だぞぉぉぉ！！",
          "覚えて帰れぇぇぇ！！", "忘れたら許さんぞぉぉ！！", "スクショしとけぇぇ！！", "家族に自慢しろぉぉ！！"]


@gag("shout", "after")
class Shout:
    def audio(self, info, rng):
        line = rng.choice(SHOUTS)
        a = info["tts"](line, "shout")
        return mix((0, sfx_glass()), (0.05, a), (0, sfx_don() * 0.6)), dict(text=line, seed=rng.randint(0, 99))

    def render(self, frame, tl, p, ctx):
        z = 1 + 1.3 * ease_out(tl / 0.25)
        sp = char(ctx, ctx["t"], "angry", int(ctx["size"] * 1.3))
        frame = tint(frame, (255, 40, 50), 0.35 + 0.15 * math.sin(tl * 40))
        place(frame, sp, ctx["cx"] + 20, ctx["ground"], ctx["size"])
        frame = camera(frame, z, ctx["cx"] + 60, ctx["ground"] - 200)
        d = ImageDraw.Draw(frame)
        r = random.Random(p["seed"])
        cx, cy = r.uniform(300, 800), r.uniform(600, 1100)
        for _ in range(12):   # 画面のヒビ
            a = r.uniform(0, 2 * math.pi)
            pts = [(cx, cy)]
            x, y = cx, cy
            for _ in range(5):
                a += r.uniform(-0.5, 0.5)
                x += math.cos(a) * r.uniform(60, 160); y += math.sin(a) * r.uniform(60, 160)
                pts.append((x, y))
            d.line(pts, fill=WHITE, width=5)
        paste_c(frame, stamp(p["text"], 140, (230, 30, 50), WHITE, angle=-6), W / 2, 1150)
        return shake(frame, 34 * max(0.3, 1 - tl), ctx["rng"])


@gag("upside", "after")
class Upside:
    def audio(self, info, rng):
        a = info["tts"](rng.choice(["……あれ？", "……ん？", "……なんか、変じゃない？"]), "normal")
        return mix((0, sfx_scratch()), (0.5, a), (2.0, sfx_whoosh(0.4))), {}

    def render(self, frame, tl, p, ctx):
        place(frame, char(ctx, ctx["t"], "think" if tl < 2.0 else "happy"), ctx["cx"], ctx["ground"], ctx["size"])
        ang = 180 * ease_out(tl / 0.3) if tl < 2.0 else 180 * (1 - ease_out((tl - 2.0) / 0.3))
        return frame.rotate(ang, resample=Image.BILINEAR, fillcolor=(255, 214, 226))


@gag("housou", "after")
class Housou:
    def audio(self, info, rng):
        return sfx_musicbox(2.6), dict(msg=rng.choice(["しばらくお待ちください", "ただいま ぷよみが 取り乱しております", "映像が乱れております"]))

    def render(self, frame, tl, p, ctx):
        im = _C.get(("housou", p["msg"]))
        if im is None:
            im = Image.new("RGB", (W, H), (190, 225, 250))
            d = ImageDraw.Draw(im)
            r = random.Random(4)
            for _ in range(22):   # お花畑
                x, y = r.uniform(0, W), r.uniform(1100, 1900)
                for k in range(5):
                    a = k * 2 * math.pi / 5
                    d.ellipse([x + math.cos(a) * 30 - 24, y + math.sin(a) * 30 - 24, x + math.cos(a) * 30 + 24, y + math.sin(a) * 30 + 24],
                              fill=[(255, 180, 200), (255, 230, 120), (200, 170, 250)][r.randint(0, 2)])
                d.ellipse([x - 18, y - 18, x + 18, y + 18], fill=(255, 210, 80))
            d.rounded_rectangle([90, 700, W - 90, 980], 40, fill=WHITE)
            f = font(64)
            for i, ln in enumerate([p["msg"][j:j + 12] for j in range(0, len(p["msg"]), 12)]):
                d.text(((W - d.textlength(ln, font=f)) / 2, 760 + i * 90), ln, font=f, fill=COCOA)
            _C[("housou", p["msg"])] = im
        return im.copy()


@gag("retro", "after")
class Retro:
    def audio(self, info, rng):
        return mix((0, sfx_chiptune(1.6)), (1.6, sfx_chiptune(0.8))), dict(word=rng.choice(["LEVEL UP!", "ちしき +1", "NEW RECORD!"]))

    def render(self, frame, tl, p, ctx):
        place(frame, char(ctx, ctx["t"], "happy"), ctx["cx"] + math.sin(tl * 12) * 30, ctx["ground"] - abs(math.sin(tl * 10)) * 90, ctx["size"])
        small = frame.resize((W // 16, H // 16), Image.NEAREST).quantize(colors=12).convert("RGB")
        frame = small.resize((W, H), Image.NEAREST)
        txt = stamp(p["word"], 26, (255, 240, 80), (40, 20, 60))
        txt = txt.resize((txt.width * 5, txt.height * 5), Image.NEAREST)
        if int(tl * 6) % 2 == 0:
            paste_c(frame, txt, W / 2, 700)
        return frame


@gag("deadpan", "after")
class Deadpan:
    def audio(self, info, rng):
        a = info["tts"](rng.choice(["……なんでもない。", "……いま、見てた？", "……忘れて。"]), "whisper")
        return mix((0, np.zeros(int(SR * 2.0), np.float32)), (2.0, a)), {}

    def render(self, frame, tl, p, ctx):
        sp = char(ctx, 0.0, "deadpan", shadow=True)
        place(frame, sp, ctx["cx"], ctx["ground"], ctx["size"])
        z = 1 + 1.6 * min(1, tl / 2.0)
        frame = camera(frame, z, ctx["cx"], ctx["ground"] - ctx["size"] * 0.45)
        g = ImageOps.grayscale(frame)
        return Image.merge("RGB", (g, g, g)) if tl < 2.0 else frame


@gag("lights", "after")
class Lights:
    def audio(self, info, rng):
        a = info["tts"](rng.choice(["……覚えたか？", "……見ているぞ。", "……次も、来いよ。"]), "whisper")
        click = _norm(noise(0.05) * np.exp(-_t(0.05) * 80), 0.7)
        return mix((0, click), (0.6, a), (2.4, click)), {}

    def render(self, frame, tl, p, ctx):
        if tl > 2.4 and int(tl * 20) % 2 == 0:
            return frame
        if tl > 2.6:
            place(frame, char(ctx, ctx["t"], "happy"), ctx["cx"], ctx["ground"], ctx["size"])
            return frame
        dark = Image.new("RGB", (W, H), (6, 4, 10))
        d = ImageDraw.Draw(dark)
        ey = ctx["ground"] - ctx["size"] * 0.42
        for sx in (-1, 1):
            ex = ctx["cx"] + sx * ctx["size"] * 0.16
            for rr, col in ((34, (90, 0, 10)), (20, (220, 20, 40)), (9, (255, 200, 200))):
                d.ellipse([ex - rr, ey - rr * 1.2, ex + rr, ey + rr * 1.2], fill=col)
        return dark


import gags2  # noqa: E402  追加の30種類
import gags3  # noqa: E402  追加の150種類

SLOTS = {s: [n for n, g in GAGS.items() if g.slot == s] for s in ("reveal", "countdown", "after")}


def _cycle(c):
    """c 周目のギャグの並び（周ごとにシャッフル。前の周の終わりと続けて同じにならないように）"""
    if ("cycle", c) in _C:
        return _C[("cycle", c)]
    names = sorted(GAGS)
    order = names[:]
    random.Random(f"cycle-{c}").shuffle(order)
    if c > 0:
        prev = _cycle(c - 1)[-8:]
        head = [g for g in order if g not in prev]
        order = head + [g for g in order if g in prev]
    _C[("cycle", c)] = order
    return order


def plan(quiz_id, n_questions):
    """どの問題でどのギャグを出すか（1本に2つ、2問目と3問目）。
    20種類を1列に並べて、毎日の4本（漢字2本・雑学2本）に順番に2つずつ配るので、
    同じ日に同じギャグは出ない。20種類を配り終えたら並びを入れ替えて次の周へ。"""
    rng = random.Random(quiz_id)
    force = os.environ.get("FORCE_GAGS", "")
    for item in force.split(";"):
        if item.startswith(quiz_id + ":"):
            names = [g for g in item.split(":", 1)[1].split(",") if g]
            return {i: g for i, g in enumerate(names)}, rng
    n = int("".join(ch for ch in quiz_id if ch.isdigit()) or 1)
    is_z = not quiz_id[0].isdigit()
    v = 4 * ((n - 1) // 2) + (n - 1) % 2 + (2 if is_z else 0)   # 通しの動画番号（1日4本）
    picks = []
    for pos in (2 * v, 2 * v + 1):
        picks.append(_cycle(pos // len(GAGS))[pos % len(GAGS)])
    where = [i for i in (1, 2) if i < n_questions]
    return {w: g for w, g in zip(where, picks)}, rng
