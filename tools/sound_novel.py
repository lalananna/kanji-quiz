#!/usr/bin/env python3
"""サウンドノベルの動画を作る（2027-01-02 試作・投稿しない）
  python3 tools/sound_novel.py novel/n001.json 写真フォルダ 出力フォルダ
  ・薄暗い実写の写真（Pixabay）に、小説の地の文とセリフを1字ずつ出す
  ・声は AivisSpeech（ACML 1.0 のモデル）。登場人物ごとに声を分ける
  ・雨風・持続音・効果音は、すべてこの場で合成する（外部の音源は使わない）"""
import io, json, math, os, subprocess, sys, urllib.error, urllib.parse, urllib.request, wave
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ep = json.load(open(sys.argv[1], encoding="utf-8"))
IMG, OUT = sys.argv[2], sys.argv[3]
os.makedirs(os.path.join(OUT, "parts"), exist_ok=True)
W, H, FPS, SR = 1920, 1080, 24, 48000
AIVIS = "http://127.0.0.1:10101"
FONT = lambda w, s: ImageFont.truetype(os.path.join(ROOT, "fonts", f"ShipporiMincho-{w}.ttf"), s)
rng = np.random.default_rng(7)


# ───────── 声 ─────────
def _req(path, data=None, method="GET"):
    r = urllib.request.Request(AIVIS + path, data=data, method=method, headers={"Content-Type": "application/json"} if data else {})
    return urllib.request.urlopen(r, timeout=900).read()


SPK = json.loads(_req("/speakers"))
for w, p_, acc in ep.get("dict", []):       # 読み間違いはユーザー辞書で直す
    try:
        _req("/user_dict_word?" + urllib.parse.urlencode({"surface": w, "pronunciation": p_, "accent_type": acc, "word_type": "COMMON_NOUN", "priority": 8}), data=b"", method="POST")
    except Exception as e:
        print("辞書に入らない", w, e)


def sid(model, style):
    for s in SPK:
        if s["name"] == model:
            for x in s["styles"]:
                if x["name"] == style:
                    return x["id"]
            return s["styles"][0]["id"]
    raise SystemExit("声のモデルがない: " + model)


def ff(x, af, sr_in=SR):
    p = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(sr_in), "-ac", "1", "-i", "-", "-af", af,
                        "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"], input=x.astype(np.float32).tobytes(), capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).copy()


def _synth(q, c):
    w = _req(f"/synthesis?speaker={sid(c['model'], c['style'])}", data=json.dumps(q).encode(), method="POST")
    with wave.open(io.BytesIO(w)) as wf:
        sr = wf.getframerate()
        x = np.frombuffer(wf.readframes(wf.getnframes()), "<i2").astype(np.float32) / 32768
        if wf.getnchannels() == 2:
            x = x.reshape(-1, 2).mean(1)
    fx = c.get("fx")
    CLEAN = "afftdn=nr=18:nf=-50:tn=1,lowpass=f=7500,highpass=f=70,deesser=i=0.6,"   # 声の後ろの「ザー」を消す
    chain = CLEAN + "acompressor=threshold=-20dB:ratio=2.5:attack=8:release=150:makeup=2"
    if fx == "phone":
        chain = CLEAN + "highpass=f=450,lowpass=f=3000,acompressor=threshold=-24dB:ratio=4:makeup=4"
    elif fx == "whisper":
        chain = CLEAN + "lowpass=f=5000,highpass=f=200,aecho=0.8:0.7:60|140:0.35|0.2,volume=0.7"
    x = ff(x, chain, sr)
    nz = np.where(np.abs(x) > 0.01)[0]
    if len(nz):
        x = x[max(0, nz[0] - 1200): nz[-1] + 6000]
    return x / (np.abs(x).max() or 1) * 0.8


def _query(text, c, speed):
    q = json.loads(_req(f"/audio_query?text={urllib.parse.quote(text)}&speaker={sid(c['model'], c['style'])}", data=b"", method="POST"))
    q.update(speedScale=speed, intonationScale=c.get("inton", 1.0), prePhonemeLength=0.05, postPhonemeLength=0.08, outputSamplingRate=44100)
    return q


def _safe_accent(q, kana, c):
    """2027-01-02：区切り方は読み上げの仕組みのまま。同じ拍の区切りがあるときだけ「音が下がる位置」を直す"""
    fixed = json.loads(_req(f"/accent_phrases?text={urllib.parse.quote(kana)}&speaker={sid(c['model'], c['style'])}&is_kana=true", data=b"", method="POST"))
    pool = [("".join(m["text"] for m in f["moras"]), f["accent"]) for f in fixed]
    n = 0
    for ap in q["accent_phrases"]:
        key = "".join(m["text"] for m in ap["moras"])
        for k, (pk, acc) in enumerate(pool):
            if pk == key:
                if ap["accent"] != acc:
                    ap["accent"] = acc; n += 1
                pool.pop(k); break
    return q, n


# ───────── 聞き起こし（声は人に見せる前に必ず確かめる） ─────────
from faster_whisper import WhisperModel
import fugashi, re, difflib
WM = WhisperModel(os.environ.get("NOVEL_WHISPER", "medium"), device="cpu", compute_type="int8")
TG = fugashi.Tagger()
KAN = "〇一二三四五六七八九"


def _num(m):
    n = int(m.group()); s = ""
    if n >= 100: s += (KAN[n // 100] if n // 100 > 1 else "") + "百"; n %= 100
    if n >= 10: s += (KAN[n // 10] if n // 10 > 1 else "") + "十"; n %= 10
    if n: s += KAN[n]
    return s or "〇"


def yomi(t):
    t = re.sub(r"[0-9]+", _num, t)
    t = re.sub(r"[\s、。「」『』？！!?,.・…　]", "", t)
    out = ""
    for w in TG(t):
        k = getattr(w.feature, "kana", None) or getattr(w.feature, "pron", None) or w.surface
        out += k if k and k != "*" else w.surface
    return out.replace("ー", "")


def hear(x):
    a16 = np.interp(np.linspace(0, len(x) - 1, int(len(x) * 16000 / SR)), np.arange(len(x)), x).astype(np.float32)
    a16 = np.concatenate([np.zeros(9600, np.float32), a16, np.zeros(9600, np.float32)])
    segs, _ = WM.transcribe(a16, language="ja", beam_size=5, vad_filter=False, condition_on_previous_text=False)
    return "".join(s.text for s in segs)


def score(text, heard):
    return difflib.SequenceMatcher(None, yomi(text), yomi(heard), autojunk=False).ratio()


REPORT = []


def tts(text, c, kana=None):
    """候補を順に作って聞き起こし、台本どおりに聞こえる版だけを使う"""
    text = re.sub(r"^…+", "", text)          # 2027-01-02：頭の「……」は読ませない（「あ」「え」という余計な声が入る）。間は時間で取る
    sp = c.get("speed", 0.92)
    cands = []
    if kana:
        q, n = _safe_accent(_query(text, c, sp), kana, c)
        if n: cands.append(("アクセント直し", q))
    cands += [("元の読み", _query(text, c, sp)), ("少しゆっくり", _query(text, c, sp * 0.93)), ("少し速く", _query(text, c, sp * 1.06))]
    if kana:
        q, n = _safe_accent(_query(text, c, sp * 0.93), kana, c)
        if n: cands.append(("アクセント直し・ゆっくり", q))
    best = None
    cands = cands + cands                     # 同じ読み方でも作るたびに少し違うので、もう一巡試す
    for name, q in cands:
        x = _synth(q, c)
        hd = hear(x if c.get("fx") != "phone" else x)
        sc = score(text, hd)
        if best is None or sc > best[0]:
            best = (sc, name, hd, x)
        if sc >= 0.97:
            break
    REPORT.append({"text": text, "used": best[1], "heard": best[2], "match": round(best[0], 3)})
    print(f"　聞き起こし {best[0]:.0%}（{best[1]}）「{best[2]}」", flush=True)
    return best[3]


# ───────── 音（合成） ─────────
def noise(n, color="white"):
    x = rng.standard_normal(n).astype(np.float32)
    if color == "brown":
        x = np.cumsum(x); x -= np.convolve(x, np.ones(4801) / 4801, "same"); x /= (np.abs(x).max() or 1)
    return x


def env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-3)) * np.exp(-t / d)


def se(kind):
    if kind in ("storm", "hit_thunder"):
        n = int(SR * 4); x = ff(noise(n, "brown"), "lowpass=f=180") * env(n, 0.05, 1.2) * 1.2
        return x
    if kind == "knock":
        out = np.zeros(int(SR * 1.2), np.float32)
        for k in range(3):
            n = int(SR * 0.12); t = np.arange(n) / SR
            b = (np.sin(2 * np.pi * 95 * t) + 0.5 * noise(n) * 0.3) * np.exp(-t / 0.03)
            s = int(SR * (0.05 + 0.33 * k)); out[s:s + n] += b * 0.9
        return ff(out, "lowpass=f=900")
    if kind in ("creak", "creak2"):
        n = int(SR * 0.9); t = np.arange(n) / SR
        f = 330 + 90 * np.sin(2 * np.pi * 1.3 * t) + 30 * rng.standard_normal(n).cumsum() / 400
        ph = 2 * np.pi * np.cumsum(f) / SR
        x = np.sign(np.sin(ph)) * (0.6 + 0.4 * (rng.random(n) > 0.6))
        x = ff(x.astype(np.float32), "bandpass=f=900:w=600,highpass=f=250") * np.hanning(n) * (0.35 if kind == "creak" else 0.22)
        if kind == "creak2":
            x = np.concatenate([np.zeros(int(SR * 0.45), np.float32), x, np.zeros(int(SR * 0.3), np.float32), x * 0.9])
        return x
    if kind == "blackout":
        n = int(SR * 1.5); t = np.arange(n) / SR
        buzz = (np.sign(np.sin(2 * np.pi * 100 * t)) * 0.15 * (t < 0.35)).astype(np.float32)
        thump = np.sin(2 * np.pi * 50 * t) * np.exp(-t / 0.25) * (t >= 0.35)
        return ff(buzz, "lowpass=f=2500") + thump.astype(np.float32) * 0.8
    if kind == "hit":
        n = int(SR * 3); t = np.arange(n) / SR
        boom = np.sin(2 * np.pi * 42 * t) * np.exp(-t / 0.8)
        cl = sum(np.sin(2 * np.pi * f * t) for f in (1760, 1864, 2217)) / 3 * np.exp(-t / 1.4) * 0.35
        return ff((boom + cl).astype(np.float32), "aecho=0.8:0.6:120|260:0.3|0.2")
    if kind in ("ring", "ring2"):
        out = []
        for k in range(2 if kind == "ring" else 3):
            n = int(SR * 1.1); t = np.arange(n) / SR
            ham = (np.sin(2 * np.pi * 18 * t) > 0).astype(np.float32)          # 小槌が二つの鐘を交互に打つ
            bell = (np.sin(2 * np.pi * 1020 * t) + 0.7 * np.sin(2 * np.pi * 1290 * t) + 0.35 * np.sin(2 * np.pi * 2540 * t)) * ham
            bell += (np.sin(2 * np.pi * 1020 * t) * 0.5) * (1 - ham)
            out += [(bell / 2.2).astype(np.float32), np.zeros(int(SR * 0.9), np.float32)]
        return ff(np.concatenate(out), "highpass=f=500,aecho=0.6:0.4:35:0.25") * 1.6
    if kind == "pickup":
        n = int(SR * 0.25); t = np.arange(n) / SR
        return (noise(n) * np.exp(-t / 0.02) * 0.5).astype(np.float32)
    if kind == "hangup":
        out = [se("pickup")]
        for k in range(3):
            n = int(SR * 0.45); t = np.arange(n) / SR
            out += [(np.sin(2 * np.pi * 400 * t) * 0.18).astype(np.float32), np.zeros(int(SR * 0.45), np.float32)]
        return np.concatenate(out)
    if kind == "rain":
        return np.zeros(1, np.float32)          # 雨は下の「環境音」で入れる
    return np.zeros(1, np.float32)


def ambience(n, storm):
    """雨風（場面で強弱）と、低い持続音"""
    t = np.arange(n) / SR
    wind = ff(noise(n, "brown"), "lowpass=f=600,highpass=f=40") * (0.35 + 0.25 * np.sin(2 * np.pi * 0.07 * t) + 0.15 * np.sin(2 * np.pi * 0.19 * t))
    rain = ff(noise(n), "highpass=f=1500,lowpass=f=6000") * 0.025
    drone = (np.sin(2 * np.pi * 55 * t) * 0.6 + np.sin(2 * np.pi * 82.6 * t) * 0.35 + np.sin(2 * np.pi * 110.7 * t) * 0.15)
    drone *= 0.5 + 0.5 * np.sin(2 * np.pi * 0.05 * t) ** 2
    return (wind * 0.22 + rain) * storm + drone.astype(np.float32) * 0.05


# ───────── 絵 ─────────
def grade(path):
    im = Image.open(path).convert("RGB")
    sc = max(W * 1.12 / im.width, H * 1.12 / im.height)
    im = im.resize((int(im.width * sc), int(im.height * sc)), Image.LANCZOS)
    im = ImageEnhance.Color(im).enhance(0.35)
    im = ImageEnhance.Brightness(im).enhance(0.5)
    im = ImageEnhance.Contrast(im).enhance(1.3)
    a = np.asarray(im).astype(np.float32)
    a[..., 0] *= 0.85; a[..., 2] *= 1.12                         # 青黒く
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    r = np.sqrt(((xx - a.shape[1] / 2) / (a.shape[1] / 2)) ** 2 + ((yy - a.shape[0] / 2) / (a.shape[0] / 2)) ** 2)
    a *= np.clip(1.15 - 0.75 * r ** 1.6, 0.15, 1)[..., None]      # 周りを暗く
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


GRAIN = [Image.fromarray(np.clip(128 + rng.normal(0, 22, (H // 2, W // 2)), 0, 255).astype(np.uint8)).resize((W, H)) for _ in range(6)]


def frame(bg, k, zoom, text, shown, who, shake=0):
    if bg is None:
        base = Image.new("RGB", (W, H), (0, 0, 0))
    else:
        w, h = int(W * zoom), int(H * zoom)
        cx, cy = bg.width / 2 + rng.uniform(-shake, shake), bg.height / 2 + rng.uniform(-shake, shake)
        base = bg.crop((int(cx - w / 2), int(cy - h / 2), int(cx + w / 2), int(cy + h / 2))).resize((W, H), Image.BILINEAR)
        base = Image.blend(base, Image.merge("RGB", [GRAIN[k % 6]] * 3), 0.07)
    if text:
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        d.rectangle((0, H - 360, W, H), fill=(0, 0, 0, 150))
        f = FONT("Medium", 46)
        y = H - 320
        if who not in ("語り",):
            name = "僕" if who == "囁き" else ("？？？" if who == "電話の声" else who)
            d.text((150, y), f"【{name}】", font=FONT("SemiBold", 38), fill=(214, 196, 150, 255)); y += 58
        s = text[:shown]
        rows, row = [], ""
        for ch in s:
            if d.textlength(row + ch, font=f) > W - 300:
                rows.append(row); row = ch
            else:
                row += ch
        rows.append(row)
        for r_ in rows[:4]:
            d.text((150, y), r_, font=f, fill=(235, 235, 240, 255)); y += 66
        base = Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")
    return base


def card(lines_, n_frames, path):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for k in range(n_frames):
        a = min(1, k / (FPS * 1.2), (n_frames - k) / (FPS * 1.0))
        im = Image.new("RGB", (W, H), (0, 0, 0)); d = ImageDraw.Draw(im)
        for (txt, size, y, col) in lines_:
            f = FONT("SemiBold", size); tw = d.textlength(txt, font=f)
            d.text(((W - tw) / 2, y), txt, font=f, fill=tuple(int(c * a) for c in col))
        p.stdin.write(im.tobytes())
    p.stdin.close(); p.wait()


# ───────── 組み立て ─────────
cast, pick = ep["cast"], ep["pick"]
import glob
bgs = {sc: grade(sorted(glob.glob(os.path.join(IMG, f"*_{pid}.jpg")))[0]) for sc, pid in pick.items()}   # 候補は別の場面の一覧にあってもよい
voice_track, segs, t = [], [], 4.5                              # 最初の4.5秒は題名
for ln in ep["lines"]:
    c = dict(cast[ln["who"]], **({"style": ln["style"]} if ln.get("style") else {}))
    a = tts(ln["text"], c, ln.get("kana"))
    st = t + (1.9 if ln.get("se") == "ring" else (0.8 if ln["text"].startswith("……") else 0.35))
    dur = len(a) / SR
    segs.append({**ln, "t0": t, "v0": st, "v1": st + dur, "t1": st + dur + 0.55 + ln.get("pause", 0)})
    voice_track.append((st, a))
    t = segs[-1]["t1"]
    print(f"{ln['who']}：{ln['text'][:20]}  {dur:.1f}秒", flush=True)
END = 5.0
total = t + END
N = int(total * SR)
mix = np.zeros(N, np.float32)
for st, a in voice_track:
    i = int(st * SR); mix[i:i + len(a)] += a[:N - i]
# 環境音：嵐は外の場面で強く、停電の後は弱く
storm = np.full(N, 0.6, np.float32)
for s in segs:
    lvl = {"sea": 1.2, "inn": 1.0, "window": 1.1, "black": 0.0, "candle": 0.45, "phone": 0.4, "stairs": 0.35, "door": 0.3}.get(s["scene"], 0.6)
    storm[int(s["t0"] * SR):int(s["t1"] * SR)] = lvl
storm = np.convolve(storm, np.ones(SR // 2) / (SR // 2), "same").astype(np.float32)
bed = ambience(N, storm)
LOUD = []
for s in segs:
    if s.get("se"):
        x = se(s["se"]); i = int((s["t0"] + (0.0 if s["se"] in ("blackout", "hit", "ring", "pickup") else 0.2)) * SR)
        if s["se"] == "hit":
            i = int(s["v1"] * SR)
        if s["se"] == "hangup":
            i = int(s["v1"] * SR)
        bed[i:i + len(x)] += x[:N - i] * (0.0 if s["se"] in ("ring", "ring2", "hit", "blackout") else 0.9)
        if s["se"] in ("ring", "ring2", "hit", "blackout"):
            LOUD.append((i, x))
# 声が入っている間は環境音を下げる（声の後ろに雑音が残らないように）
venv = np.zeros(N, np.float32)
for st, a in voice_track:
    i = int(st * SR); venv[i:i + len(a)] = 1
venv = np.convolve(venv, np.ones(SR // 5) / (SR // 5), "same")
se_track = np.zeros(N, np.float32)
mix += bed * (1 - 0.65 * venv)
for i, x in LOUD:
    mix[i:i + len(x)] += x[:N - i] * 1.1
mix = ff(mix, "loudnorm=I=-16:TP=-1.5:LRA=11")[:N]
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-c:a", "aac", "-b:a", "192k",
                os.path.join(OUT, "audio.m4a")], input=mix.tobytes(), check=True)

parts = []
card([(ep["title"], 120, 400, (230, 230, 238)), (ep["subtitle"], 48, 580, (170, 180, 200))], int(4.5 * FPS), os.path.join(OUT, "parts", "p000.mp4"))
parts.append("p000.mp4")
JOLTS = [(s["t0"], 28) for s in segs if s.get("se") in ("ring",)] + [(s["v1"], 22) for s in segs if s.get("se") == "hit"]
# 場面ごとに1本ずつ書き出す
blocks = []
for s in segs:
    if blocks and blocks[-1]["scene"] == s["scene"]:
        blocks[-1]["segs"].append(s)
    else:
        blocks.append({"scene": s["scene"], "segs": [s]})
for bi, b in enumerate(blocks):
    t0, t1 = b["segs"][0]["t0"], b["segs"][-1]["t1"]
    nf = int(round(t1 * FPS)) - int(round(t0 * FPS))
    path = os.path.join(OUT, "parts", f"p{bi + 1:03d}.mp4")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    bg = bgs.get(b["scene"])
    for k in range(nf):
        tt = t0 + k / FPS
        zoom = 1 / 1.12 * (1.0 - 0.06 * (tt - t0) / max(t1 - t0, 1))      # ゆっくり寄る
        cur = next((s for s in b["segs"] if s["t0"] <= tt < s["t1"]), b["segs"][-1])
        frac = (tt - cur["v0"]) / max((cur["v1"] - cur["v0"]) * 0.85, 0.1)
        shown = int(len(cur["text"]) * min(1, max(0, frac)))
        txt = cur["text"] if cur["who"] == "語り" else f"「{cur['text']}」"
        shown = shown if cur["who"] == "語り" else (shown + 1 if shown else 0)
        if cur.get("flash") or (b["scene"] == "black"):
            pass
        sh = 0
        for (et, amp) in JOLTS:                       # 驚かせる所で画面を揺らす
            if 0 <= tt - et < 0.45:
                sh = amp * (1 - (tt - et) / 0.45)
        im = frame(bg, k, zoom * 1.12, txt, shown, cur["who"], sh)
        p.stdin.write(im.tobytes())
    p.stdin.close(); p.wait(); parts.append(os.path.basename(path))
    print("場面", b["scene"], f"{t1 - t0:.1f}秒", flush=True)
card([("第一夜　了", 64, 430, (220, 220, 230)), ("つづく", 40, 560, (160, 170, 190))], int(END * FPS) + 2, os.path.join(OUT, "parts", "p999.mp4"))
parts.append("p999.mp4")
open(os.path.join(OUT, "parts", "list.txt"), "w").write("".join(f"file '{x}'\n" for x in parts))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", os.path.join(OUT, "parts", "list.txt"), "-i", os.path.join(OUT, "audio.m4a"),
                "-c:v", "copy", "-c:a", "copy", "-shortest", os.path.join(OUT, "novel.mp4")], check=True)
allr = difflib.SequenceMatcher(None, yomi("".join(r["text"] for r in REPORT)), yomi("".join(r["heard"] for r in REPORT)), autojunk=False).ratio()
json.dump({"match": round(allr, 4), "lines": REPORT}, open(os.path.join(OUT, "listen_report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("完成", f"{total:.1f}秒", "聞き起こしの一致", f"{allr:.1%}")
for r in REPORT:
    if r["match"] < 0.9:
        print("  合わない文", f"{r['match']:.0%}", r["text"], "→", r["heard"])
