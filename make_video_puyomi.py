"""ぷよみが動いてしゃべる クイズ動画（漢字・雑学 共通）。
API は make_video.py と同じ：build(q) -> scenes, encode(scenes, out)
声：環境変数 VOICEVOX_URL があれば VOICEVOX（話者 VOICEVOX_SPEAKER）、なければ Open JTalk（確認用）
"""
import glob, io, math, os, subprocess, tempfile, urllib.parse, urllib.request, json, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import puyomi
from make_video import wrap, balanced_wrap, tone, chime, LETTERS

W, H, FPS, SR = 1080, 1920, 30, 48000
ROOT = os.path.dirname(os.path.abspath(__file__))
MARU_K = os.path.join(ROOT, "fonts", "ZenMaruGothic-Black.ttf")
MARU_B = os.path.join(ROOT, "fonts", "ZenMaruGothic-Bold.ttf")


def _find(name):
    hits = glob.glob(f"/usr/share/fonts/**/{name}", recursive=True)
    return hits[0] if hits else None


SERIF = _find("NotoSerifCJK-Bold.ttc")

PINK_BG = (255, 214, 226)
DOT = (255, 232, 239)
COCOA = (92, 64, 78)
PINK = (240, 110, 150)
LAV = (190, 160, 245)
LAV_L = (232, 222, 255)
PINK_L = (255, 228, 236)
WHITE = (255, 255, 255)
MUTED = (236, 226, 232)

CHAR_SIZE = 255                 # ぷよみの横幅
CHAR_X, CHAR_GROUND = 200, 1615  # ぷよみの位置（体の中心x・足元y）
BUBBLE = (365, 1290, 955, 1610)  # 吹き出しの範囲（ショートのボタンにかからない）


def F(path, size):
    return ImageFont.truetype(path, size, index=0) if path.endswith(".ttc") else ImageFont.truetype(path, size)


def _voice_cfg():
    try:
        return json.load(open(os.path.join(ROOT, "config.json"), encoding="utf-8")).get("voice") or {}
    except FileNotFoundError:
        return {}


def credit():
    name = os.environ.get("VOICEVOX_NAME") or (_voice_cfg().get("name") if os.environ.get("VOICEVOX_URL") else None)
    return f"VOICEVOX:{name}" if name else "音声：Open JTalk"


# ---------------- 声 ----------------
def _resample(x, sr):
    if sr == SR:
        return x
    idx = np.linspace(0, len(x) - 1, int(len(x) * SR / sr))
    return np.interp(idx, np.arange(len(x)), x).astype(np.float32)


DEFAULT_STYLES = {"normal": [13, -0.08], "calm": [84, -0.08], "whisper": [86, -0.08], "shout": [81, -0.03]}


def tts(text, style="normal"):
    """style: normal（ふつう）/ calm（しっとり）/ whisper（ささやき）/ shout（叫ぶ）"""
    url = os.environ.get("VOICEVOX_URL")
    cfg = _voice_cfg()
    if url:
        spk, pitch = (cfg.get("styles") or DEFAULT_STYLES).get(style, DEFAULT_STYLES["normal"])
        q = json.load(urllib.request.urlopen(urllib.request.Request(
            f"{url}/audio_query?text={urllib.parse.quote(text)}&speaker={spk}", method="POST"), timeout=120))
        q["speedScale"] = float(cfg.get("speed", 1.05)) * (1.12 if style == "shout" else 1.0)
        q["pitchScale"] = pitch
        q["intonationScale"] = 1.5 if style == "shout" else 1.15
        q["volumeScale"] = 1.0
        q["prePhonemeLength"] = 0.05
        q["postPhonemeLength"] = 0.08
        wav = urllib.request.urlopen(urllib.request.Request(
            f"{url}/synthesis?speaker={spk}", data=json.dumps(q).encode(),
            headers={"Content-Type": "application/json"}, method="POST"), timeout=300).read()
        with wave.open(io.BytesIO(wav)) as w:
            sr = w.getframerate()
            x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768
            if w.getnchannels() == 2:
                x = x.reshape(-1, 2).mean(axis=1)
    else:  # 確認用（低い声に寄せる）
        import pyopenjtalk
        ht = {"normal": -3, "calm": -4, "whisper": -5, "shout": -1}.get(style, -3)
        x, sr = pyopenjtalk.tts(text, speed=1.0 if style != "shout" else 1.15, half_tone=ht)
        x = x.astype(np.float32) / 32768
    x = _resample(x, sr)
    x = x / (np.max(np.abs(x)) or 1) * 0.9
    if style == "shout":   # 叫びは少し歪ませて迫力を出す
        x = np.tanh(x * 2.2) * 0.95
    return x


def silence(sec):
    return np.zeros(int(SR * sec), np.float32)


def sfx_boing():
    t = np.arange(int(SR * 0.32)) / SR
    f = 420 * np.exp(-t * 5) + 110
    y = np.sin(2 * np.pi * np.cumsum(f) / SR + 3 * np.sin(2 * np.pi * 28 * t))
    return (y * np.exp(-t * 7) * 0.45).astype(np.float32)


def sfx_don():
    t = np.arange(int(SR * 1.1)) / SR
    y = np.sin(2 * np.pi * (55 + 40 * np.exp(-t * 20)) * t) * np.exp(-t * 3.5)
    y += np.random.default_rng(1).normal(0, 1, len(t)) * np.exp(-t * 25) * 0.4
    return (y / np.max(np.abs(y)) * 0.85).astype(np.float32)


def sfx_rumble(sec=1.6):
    t = np.arange(int(SR * sec)) / SR
    n = np.random.default_rng(2).normal(0, 1, len(t))
    n = np.convolve(n, np.ones(200) / 200, mode="same")
    y = n * (0.6 + 0.4 * np.sin(2 * np.pi * 7 * t)) * np.minimum(1, t * 4)
    return (y / (np.max(np.abs(y)) or 1) * 0.5).astype(np.float32)


def sfx_flex():
    t = np.arange(int(SR * 0.5)) / SR
    sweep = np.sin(2 * np.pi * np.cumsum(200 + 1600 * t) / SR) * np.exp(-t * 4) * 0.3
    ding = np.sin(2 * np.pi * 1760 * t) * np.exp(-t * 6) * 0.35
    return (sweep + np.roll(ding, int(SR * 0.18))).astype(np.float32)


def mix(*parts_at):
    """mix((開始秒, 音), ...) で重ねる"""
    end = max(int(st * SR) + len(a) for st, a in parts_at)
    out = np.zeros(end, np.float32)
    for st, a in parts_at:
        i = int(st * SR)
        out[i:i + len(a)] += a
    return out


# ---------------- 背景・部品 ----------------
_BG = None


def background():
    global _BG
    if _BG is None:
        im = Image.new("RGB", (W, H), PINK_BG)
        d = ImageDraw.Draw(im)
        step, r = 120, 12
        for row, y in enumerate(range(0, H + step, step)):
            for x in range(-step + (row % 2) * step // 2, W + step, step):
                d.ellipse([x - r, y - r, x + r, y + r], fill=DOT)
        _BG = im
    return _BG.copy()


def centered(d, y, text, f, fill):
    d.text(((W - d.textlength(text, font=f)) / 2, y), text, font=f, fill=fill)


def fit_font(d, text, path, size, maxw, step=4):
    f = F(path, size)
    while d.textlength(text, font=f) > maxw and size > 20:
        size -= step
        f = F(path, size)
    return f


def header(d, series, label=None):
    # ロゴ
    f = F(MARU_K, 56)
    w1, w2 = d.textlength("ぷよみ", font=f), d.textlength("ざつがく", font=f)
    x = (W - (w1 + w2)) / 2
    d.rounded_rectangle([x - 40, 50, x + w1 + w2 + 40, 140], 45, fill=WHITE, outline=COCOA, width=4)
    d.text((x, 58), "ぷよみ", font=f, fill=COCOA)
    d.text((x + w1, 58), "ざつがく", font=f, fill=PINK)
    # シリーズ名・何問目
    chips = [series] + ([label] if label else [])
    fc = F(MARU_B, 38)
    widths = [d.textlength(c, font=fc) + 50 for c in chips]
    x = (W - (sum(widths) + 16 * (len(chips) - 1))) / 2
    for c, w in zip(chips, widths):
        fill = LAV_L if c == chips[0] else PINK_L
        d.rounded_rectangle([x, 162, x + w, 220], 29, fill=fill)
        d.text((x + 25, 167), c, font=fc, fill=COCOA)
        x += w + 16
    # 声のクレジット
    fcr = F(MARU_B, 26)
    t = credit()
    d.text((W - 40 - d.textlength(t, font=fcr), 236), t, font=fcr, fill=(160, 120, 140))


def two_tone(d, y, parts, size, maxw=W - 100):
    f = F(MARU_K, size)
    total = sum(d.textlength(t, font=f) for t, _ in parts)
    while total > maxw:
        size -= 4
        f = F(MARU_K, size)
        total = sum(d.textlength(t, font=f) for t, _ in parts)
    x = (W - total) / 2
    for t, c in parts:
        d.text((x, y), t, font=f, fill=c)
        x += d.textlength(t, font=f)


def pill(d, y, text, size, fill, color):
    f = fit_font(d, text, MARU_K, size, W - 260)
    tw = d.textlength(text, font=f)
    h = f.size + 40
    d.rounded_rectangle([(W - tw) / 2 - 44, y, (W + tw) / 2 + 44, y + h], h // 2, fill=fill)
    centered(d, y + 14, text, f, color)


def card(d, box, outline=COCOA):
    d.rounded_rectangle(box, 56, fill=WHITE, outline=outline, width=6)


def kanji_in(d, box, kanji, size):
    x0, y0, x1, y1 = box
    f = F(SERIF, size)
    while d.textlength(kanji, font=f) > (x1 - x0) - 140:
        size -= 16
        f = F(SERIF, size)
    bb = d.textbbox((0, 0), kanji, font=f)
    d.text(((x0 + x1 - (bb[0] + bb[2])) / 2, (y0 + y1) / 2 - (bb[1] + bb[3]) / 2), kanji, font=f, fill=COCOA)


def bubble(d, text=None, big=None):
    """ぷよみの吹き出し。text=字幕 / big=大きな数字（カウントダウン）"""
    x0, y0, x1, y1 = BUBBLE
    if text:
        size = 44
        while True:
            f = F(MARU_B, size)
            lines = balanced_wrap(d, text, f, x1 - x0 - 70, max_lines=5)
            if len(lines) <= 5 or size <= 32:
                break
            size -= 2
        lh = int(size * 1.36)
        h = lh * len(lines) + 56
        y0 = y1 - h if h < (y1 - y0) else y0
    d.rounded_rectangle([x0, y0, x1, y1], 44, fill=WHITE, outline=COCOA, width=5)
    # しっぽ（ぷよみの方へ）
    ty = y1 - 70
    d.polygon([(x0 + 3, ty - 26), (x0 - 40, ty + 14), (x0 + 3, ty + 26)], fill=WHITE)
    d.line([(x0, ty - 26), (x0 - 40, ty + 14), (x0, ty + 26)], fill=COCOA, width=5, joint="curve")
    if text:
        for i, ln in enumerate(lines):
            d.text((x0 + 36, y0 + 28 + lh * i), ln, font=f, fill=COCOA)
    if big:
        f = F(MARU_K, 190)
        bb = d.textbbox((0, 0), big, font=f)
        d.text(((x0 + x1 - (bb[0] + bb[2])) / 2, (y0 + y1) / 2 - (bb[1] + bb[3]) / 2), big, font=f, fill=PINK)


# ---------------- 漢字クイズの画面 ----------------
def k_intro(q):
    im = background(); d = ImageDraw.Draw(im)
    header(d, "漢字クイズ")
    two_tone(d, 300, [("この漢字、", COCOA), ("読める？", PINK)], 96)
    box = (80, 440, W - 80, 1000)
    card(d, box)
    kanji_in(d, box, q["questions"][0]["kanji"], 380)
    pill(d, 1050, q["title"], 54, COCOA, WHITE)
    centered(d, 1170, f"全{len(q['questions'])}問・答えは動画で", F(MARU_K, 50), PINK)
    return im


def k_ask(qq, n, total):
    im = background(); d = ImageDraw.Draw(im)
    header(d, "漢字クイズ", f"第{n}問 / {total}")
    box = (80, 300, W - 80, 900)
    card(d, box)
    kanji_in(d, box, qq["kanji"], 340)
    f = fit_font(d, "ヒント：" + qq["hint"], MARU_B, 52, W - 140)
    centered(d, 950, "ヒント：" + qq["hint"], f, COCOA)
    centered(d, 1050, "なんて読むかな？", F(MARU_K, 60), PINK)
    return im


def k_answer(qq, n, total):
    im = background(); d = ImageDraw.Draw(im)
    header(d, "漢字クイズ", f"第{n}問 / {total}")
    box = (160, 300, W - 160, 680)
    card(d, box)
    kanji_in(d, box, qq["kanji"], 230)
    centered(d, 720, "せいかいは…", F(MARU_B, 54), COCOA)
    f = fit_font(d, qq["answer"], MARU_K, 170, W - 160, step=8)
    tw = d.textlength(qq["answer"], font=f)
    d.rounded_rectangle([(W - tw) / 2 - 50, 810, (W + tw) / 2 + 50, 810 + f.size + 70], 50, fill=PINK)
    centered(d, 835, qq["answer"], f, WHITE)
    return im


def k_outro(q):
    im = background(); d = ImageDraw.Draw(im)
    header(d, "漢字クイズ")
    centered(d, 330, "何問わかった？", F(MARU_K, 110), COCOA)
    y = 520
    for i, qq in enumerate(q["questions"], 1):
        t = f"{qq['kanji']} ＝ {qq['answer']}"
        d.rounded_rectangle([140, y, W - 140, y + 120], 60, fill=WHITE)
        centered(d, y + 22, t, fit_font(d, t, MARU_K, 64, W - 340), COCOA)
        y += 150
    return im


# ---------------- 雑学クイズの画面 ----------------
def q_card(d, text, top, bottom, max_size=84):
    card(d, (80, top, W - 80, bottom), outline=LAV)
    size = max_size
    while True:
        f = F(MARU_K, size)
        lines = balanced_wrap(d, text, f, W - 260)
        if len(lines) <= 3 or size <= 44:
            break
        size -= 4
    lh = int(size * 1.35)
    y = (top + bottom) / 2 - lh * len(lines) / 2
    for i, ln in enumerate(lines):
        centered(d, y + lh * i, ln, f, COCOA)


def choices(d, qq, top, reveal=False, row=104, gap=20):
    for i, c in enumerate(qq["choices"]):
        y = top + i * (row + gap)
        ok = reveal and i == qq["answer"]
        faded = reveal and not ok
        d.rounded_rectangle([90, y, W - 90, y + row], row // 2,
                            fill=PINK if ok else (MUTED if faded else WHITE),
                            outline=None if (ok or faded) else LAV, width=5)
        cx, cy, r = 160, y + row // 2, 36
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=WHITE if ok else ((205, 190, 200) if faded else LAV))
        fl = F(MARU_K, 44)
        bb = d.textbbox((0, 0), LETTERS[i], font=fl)
        d.text((cx - (bb[0] + bb[2]) / 2, cy - (bb[1] + bb[3]) / 2), LETTERS[i], font=fl, fill=PINK if ok else WHITE)
        fc = fit_font(d, c, MARU_K, 52, W - 90 - 240)
        bb = d.textbbox((0, 0), c, font=fc)
        d.text((222, cy - (bb[1] + bb[3]) / 2), c, font=fc, fill=WHITE if ok else ((165, 140, 155) if faded else COCOA))
    return top + 3 * row + 2 * gap


def z_intro(q):
    im = background(); d = ImageDraw.Draw(im)
    header(d, "雑学クイズ")
    two_tone(d, 300, [("知ってたら", COCOA), ("話のネタ！", PINK)], 92)
    q_card(d, q["questions"][0]["q"], 440, 1000, max_size=90)
    for i, L in enumerate(LETTERS):
        cx, cy, r = W / 2 + (i - 1) * 140, 920, 44
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=LAV)
        fl = F(MARU_K, 50); bb = d.textbbox((0, 0), L, font=fl)
        d.text((cx - (bb[0] + bb[2]) / 2, cy - (bb[1] + bb[3]) / 2), L, font=fl, fill=WHITE)
    pill(d, 1050, q["title"], 54, COCOA, WHITE)
    centered(d, 1170, f"3択クイズ 全{len(q['questions'])}問", F(MARU_K, 50), PINK)
    return im


def z_ask(qq, n, total):
    im = background(); d = ImageDraw.Draw(im)
    header(d, "雑学クイズ", f"第{n}問 / {total}")
    q_card(d, qq["q"], 290, 760, max_size=74)
    choices(d, qq, 800)
    return im


def z_answer(qq, n, total):
    im = background(); d = ImageDraw.Draw(im)
    header(d, "雑学クイズ", f"第{n}問 / {total}")
    q_card(d, qq["q"], 290, 760, max_size=74)
    choices(d, qq, 800, reveal=True)
    return im


def z_outro(q):
    im = background(); d = ImageDraw.Draw(im)
    header(d, "雑学クイズ")
    centered(d, 330, "何問わかった？", F(MARU_K, 110), COCOA)
    y = 520
    for i, qq in enumerate(q["questions"], 1):
        t = f"第{i}問の答え：{LETTERS[qq['answer']]}"
        d.rounded_rectangle([140, y, W - 140, y + 120], 60, fill=WHITE)
        centered(d, y + 22, t, F(MARU_K, 64), COCOA)
        y += 150
    return im


# ---------------- 組み立て ----------------
import random

SHOUTS = ["メモしとけぇぇぇ！！", "テストに出るぞぉぉぉ！！", "明日だれかに話せぇぇ！！",
          "ここ大事だぞぉぉぉ！！", "覚えて帰れぇぇぇ！！", "忘れたら許さんぞぉぉ！！"]
GAGS = ["gekiga", "muscle", "zoom", "shout"]


def with_bubble(im, text=None, big=None):
    im = im.copy()
    bubble(ImageDraw.Draw(im), text, big)
    return im


class Seq:
    """音をつなげながら、ぷよみのモードとギャグの時間を記録する"""
    def __init__(self):
        self.parts, self.t, self.modes, self.fx = [], 0.0, [], []

    def add(self, audio, mode=None, fx=None, **fxargs):
        start = self.t
        if mode:
            self.modes.append((start, mode))
        self.parts.append(audio)
        self.t += len(audio) / SR
        if fx:
            self.fx.append(dict(kind=fx, start=start, end=self.t, **fxargs))
        return start

    def audio(self):
        return np.concatenate(self.parts) if self.parts else silence(0.1)


def scene(im, seq_or_audio, modes=None, pad=0.4, dur=None, fx=None):
    if isinstance(seq_or_audio, Seq):
        audio, modes, fx = seq_or_audio.audio(), seq_or_audio.modes or [(0, "talk")], seq_or_audio.fx
    else:
        audio = seq_or_audio
    d = dur if dur is not None else len(audio) / SR + pad
    return {"bg": im, "dur": d, "audio": audio, "modes": modes or [(0, "talk")], "fx": fx or []}


def plan_gags(q):
    """クイズごとに、どの問題でどのギャグを出すかをランダムに決める（同じクイズなら毎回同じ）"""
    rng = random.Random(q["id"])
    total = len(q["questions"])
    force = os.environ.get("FORCE_GAGS", "")   # 例 "z001:gekiga,zoom,shout;001:muscle,zoom,shout"
    for item in force.split(";"):
        if item.startswith(q["id"] + ":"):
            return {i: g for i, g in enumerate(item.split(":", 1)[1].split(",")) if g}, rng
    gags = GAGS[:]
    rng.shuffle(gags)
    k = min(total, rng.choice([2, 3, 3]))
    where = rng.sample(range(total), k)
    return {w: g for w, g in zip(where, gags)}, rng


def zoom_offsets(rng):
    return rng.uniform(0, 2), rng.uniform(0, 2)


def build(q):
    total = len(q["questions"])
    is_z = q.get("type") == "zatsugaku"
    plan, rng = plan_gags(q)
    S = []
    if is_z:
        S.append(scene(with_bubble(z_intro(q), f"ぷよみだよ。「{q['title']}」{total}問いくよ〜！"),
                       tts(f"ぷよみだよ。知ってたら話のネタになる、{q['title']}。{total}問、いくよ。")))
    else:
        S.append(scene(with_bubble(k_intro(q), f"ぷよみだよ。「{q['title']}」{total}問、読めるかな？"),
                       tts(f"ぷよみだよ。きょうの漢字クイズは、{q['title']}。{total}問、読めるかな。")))

    for i, qq in enumerate(q["questions"], 1):
        gag = plan.get(i - 1)
        # ---- 問題 ----
        if is_z:
            cv = qq.get("choices_voice", qq["choices"])
            parts = [tts(f"第{i}問。{qq.get('q_voice', qq['q'])}")]
            for L, c in zip(["エー", "ビー", "シー"], cv):
                parts += [silence(0.12), tts(f"{L}、{c}。")]
            ask_bg = z_ask(qq, i, total)
            S.append(scene(with_bubble(ask_bg, "A・B・C、どれだと思う？"), np.concatenate(parts)))
            ans_word = ["エー", "ビー", "シー"][qq["answer"]]
            ans_say = f"{ans_word}、{cv[qq['answer']]}"
            ans_show = ["A", "B", "C"][qq["answer"]]
            explain, explain_voice = qq["explain"], qq.get("explain_voice", qq["explain"])
            ans_bg = z_answer(qq, i, total)
        else:
            ask_bg = k_ask(qq, i, total)
            S.append(scene(with_bubble(ask_bg, f"ヒントは「{qq['hint']}」だよ。"),
                           tts(f"第{i}問。この漢字、なんて読むかな。ヒントは、{qq['hint']}。")))
            ans_say = ans_show = qq["answer"]
            explain, explain_voice = qq["trivia"], qq.get("trivia_voice", qq["trivia"])
            ans_bg = k_answer(qq, i, total)

        # ---- カウントダウン（ギャグ：高速ではね回る）----
        for k, c in enumerate((3, 2, 1)):
            if gag == "zoom":
                boings = mix(*[(x, sfx_boing()) for x in (0.0, 0.33, 0.66)])
                S.append(scene(with_bubble(ask_bg, big=str(c)), mix((0, tone([660], 0.15)), (0, boings)),
                               [(0, "happy")], dur=1.0, fx=[dict(kind="zoom", start=0, end=1.0, offset=k)]))
            else:
                S.append(scene(with_bubble(ask_bg, big=str(c)), tone([660], 0.15), [(0, "think")], dur=1.0))

        # ---- 正解 ----
        seq = Seq()
        if gag == "gekiga":
            seq.add(mix((0, sfx_don()), (0.2, sfx_rumble(2.0)), (0.5, tts(f"……正解は。{ans_say}、だ。", "whisper"))),
                    mode="talk", fx="gekiga", text=f"正解は「{ans_show}」")
            seq.add(chime(), mode="happy")
        else:
            seq.add(chime(), mode="happy")
            seq.add(tts(f"正解は、{ans_say}。", rng.choice(["normal", "normal", "whisper"])), mode="happy")
        if gag == "muscle":
            seq.add(mix((0, sfx_flex()), (0.25, tts("ふんっ！", "shout")), (1.3, sfx_flex())), mode="happy", fx="muscle")
            seq.add(silence(0.4))
        seq.add(silence(0.25), mode="talk")
        seq.add(tts(explain_voice, "calm"), mode="talk")
        if gag == "shout":
            line = rng.choice(SHOUTS)
            seq.add(silence(0.2))
            seq.add(mix((0, tts(line, "shout")), (0, sfx_don() * 0.5)), mode="angry", fx="shout", text=line)
        S.append(scene(with_bubble(ans_bg, explain), seq, pad=0.6))

    out_bg = z_outro(q) if is_z else k_outro(q)
    seq = Seq()
    seq.add(tts("何問わかったか、コメントで教えてね。", "normal"), mode="talk")
    seq.add(silence(0.3))
    seq.add(tts("フォローも、してくれたら……うれしいな。", "whisper"), mode="talk")
    seq.add(silence(0.6), mode="happy")
    S.append(scene(with_bubble(out_bg, "何問わかったか、コメントで教えてね！フォローもしてくれたらうれしいな♪"), seq, pad=0.8))
    return S


# ---------------- ギャグの見た目 ----------------
_CACHE = {}


def speed_lines():
    if "speed" not in _CACHE:
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        rng = random.Random(5)
        cx, cy = W / 2, 820
        for _ in range(160):
            a = rng.uniform(0, 2 * math.pi)
            r0 = rng.uniform(430, 560)
            w = rng.uniform(0.004, 0.016)
            pts = [(cx + math.cos(a - w) * 2000, cy + math.sin(a - w) * 2000),
                   (cx + math.cos(a) * r0, cy + math.sin(a) * r0),
                   (cx + math.cos(a + w) * 2000, cy + math.sin(a + w) * 2000)]
            d.polygon(pts, fill=(0, 0, 0, 255))
        _CACHE["speed"] = im
    return _CACHE["speed"]


def stamp_text(text, size, fill, stroke, angle=0, path=None):
    key = ("stamp", text, size, fill, angle)
    if key not in _CACHE:
        f = F(path or MARU_K, size)
        tmp = Image.new("RGBA", (10, 10))
        bb = ImageDraw.Draw(tmp).textbbox((0, 0), text, font=f, stroke_width=size // 9)
        im = Image.new("RGBA", (bb[2] - bb[0] + 40, bb[3] - bb[1] + 40), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((20 - bb[0], 20 - bb[1]), text, font=f, fill=fill, stroke_width=size // 9, stroke_fill=stroke)
        _CACHE[key] = im.rotate(angle, expand=True, resample=Image.BICUBIC)
    return _CACHE[key]


def fit_stamp(text, max_w, size, fill, stroke, angle=0, path=None):
    while True:
        im = stamp_text(text, size, fill, stroke, angle, path)
        if im.width <= max_w or size <= 40:
            return im
        size -= 8


def _tri(x, lo, hi):
    """lo〜hi を往復する三角波"""
    span = hi - lo
    m = x % (2 * span)
    return lo + (m if m < span else 2 * span - m)


def zoom_pos(tz):
    return _tri(250 + 1700 * tz, 160, 920), _tri(1500 + 2300 * tz, 420, 1660)


def place(frame, sprite, cx, ground):
    frame.paste(sprite, (int(cx - sprite.width / 2), int(ground - sprite.height + CHAR_SIZE * 0.25)), sprite)


def encode(scenes, out):
    qfont = ImageFont.truetype(MARU_K, 2 * 70)
    tmp = tempfile.mkdtemp()
    wav_path = os.path.join(tmp, "a.wav")
    out_tmp = out[:-4] + ".tmp.mp4"
    audio_all = []
    for s in scenes:
        n = max(1, round(s["dur"] * FPS))
        a = np.zeros(n * SR // FPS, np.float32)
        a[:min(len(s["audio"]), len(a))] += s["audio"][:len(a)]
        audio_all.append(a)
    pcm = (np.clip(np.concatenate(audio_all), -1, 1) * 32767).astype("<i2")
    with wave.open(wav_path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())

    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-i", wav_path, "-map", "0:v", "-map", "1:a",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out_tmp],
                         stdin=subprocess.PIPE)
    rng = np.random.default_rng(7)
    t_global = 0.0
    for s, a in zip(scenes, audio_all):
        n = max(1, round(s["dur"] * FPS))
        env = _envelope(a, n)
        bg = s["bg"].convert("RGB")
        for f in range(n):
            ts = f / FPS
            mode = [m for st, m in s["modes"] if ts >= st][-1]
            fx = next((x for x in s["fx"] if x["start"] <= ts < x["end"]), None)
            kind = fx["kind"] if fx else None
            mouth = float(env[f]) if mode in ("talk",) else 0.0
            frame = bg.copy()

            if kind == "zoom":
                tz = fx.get("offset", 0) + ts - fx["start"]
                for lag, alpha in ((0.09, 70), (0.045, 130), (0, 255)):
                    x, y = zoom_pos(max(0, tz - lag))
                    sp = puyomi.draw(t_global, "happy", 0, CHAR_SIZE, qfont=qfont, shadow=False)
                    sp = sp.rotate((tz - lag) * 720 % 360, resample=Image.BICUBIC)
                    if alpha < 255:
                        sp.putalpha(sp.split()[3].point(lambda v, a=alpha: v * a // 255))
                    place(frame, sp, x, y)

            elif kind == "gekiga":
                tg = ts - fx["start"]
                big = 470 + int(60 * min(1, tg / 0.25))
                sp = puyomi.draw(t_global, "gekiga", 0, big, shadow=False)
                frame = Image.new("RGB", (W, H), (255, 255, 255))
                frame.paste(speed_lines(), (0, 0), speed_lines())
                frame.paste(sp, (int(W / 2 - sp.width / 2), int(1080 - sp.height * 0.75)), sp)
                gogo = stamp_text("ゴゴゴゴ…", 120, (0, 0, 0), (255, 255, 255), angle=8, path=SERIF)
                frame.paste(gogo, (40 + int(math.sin(tg * 40) * 6), 300), gogo)
                if tg > 0.6:
                    ans = fit_stamp(fx.get("text", ""), W - 80, 150, (0, 0, 0), (255, 255, 255), angle=-4, path=SERIF) if fx.get("text") else None
                    if ans:
                        frame.paste(ans, (int(W / 2 - ans.width / 2), 1380), ans)

            elif kind == "muscle":
                tm = ts - fx["start"]
                mu = puyomi.muscle(tm, 250, qfont=qfont)
                frame.paste(mu, (int(W / 2 - mu.width / 2), int(1780 - mu.height)), mu)
                if tm > 0.45:
                    pop = min(1.0, (tm - 0.45) / 0.15)
                    st = stamp_text("ムキッ！", 150, PINK, WHITE, angle=10)
                    st2 = st.resize((max(1, int(st.width * pop)), max(1, int(st.height * pop))))
                    frame.paste(st2, (int(760 - st2.width / 2), int(380 - st2.height / 2)), st2)

            elif kind == "shout":
                tsh = ts - fx["start"]
                amp = 26 * max(0.3, 1 - tsh / (fx["end"] - fx["start"]))
                dx, dy = rng.integers(-1, 2) * amp, rng.integers(-1, 2) * amp
                shaken = Image.new("RGB", (W, H), (255, 60, 80))
                shaken.paste(frame, (int(dx), int(dy)))
                frame = Image.blend(shaken, Image.new("RGB", (W, H), (255, 40, 60)), 0.18 + 0.1 * math.sin(tsh * 30))
                sp = puyomi.draw(t_global, "angry", 0, int(CHAR_SIZE * 1.25), qfont=qfont)
                place(frame, sp, CHAR_X + 20, CHAR_GROUND)
                banner = fit_stamp(fx.get("text", ""), W - 60, 130, (230, 30, 50), WHITE, angle=-6)
                frame.paste(banner, (int(W / 2 - banner.width / 2 + dx), int(1100 + dy)), banner)

            if kind not in ("zoom", "gekiga", "muscle", "shout"):
                sp = puyomi.draw(t_global, mode, mouth, CHAR_SIZE, qfont=qfont)
                place(frame, sp, CHAR_X, CHAR_GROUND)

            p.stdin.write(frame.tobytes())
            t_global += 1 / FPS
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    os.rename(out_tmp, out)


def _envelope(audio, frames):
    hop = SR // FPS
    env = np.zeros(frames, np.float32)
    for f in range(frames):
        seg = audio[f * hop:(f + 1) * hop]
        if len(seg):
            env[f] = float(np.sqrt(np.mean(seg ** 2)))
    peak = np.percentile(env[env > 0], 95) if np.any(env > 0) else 1
    env = np.clip(env / (peak or 1), 0, 1)
    sm = np.convolve(env, [0.25, 0.5, 0.25], mode="same")
    return np.where(sm > 0.12, sm, 0)
