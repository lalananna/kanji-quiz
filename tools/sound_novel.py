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


SPK = [] if os.environ.get("NOVEL_FAKE") else json.loads(_req("/speakers"))
for w, p_, acc in ([] if os.environ.get("NOVEL_FAKE") else ep.get("dict", [])):       # 読み間違いはユーザー辞書で直す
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
    elif fx == "ghost":                        # 幽霊：低く、遠く、響く
        chain = CLEAN + "asetrate=44100*0.86,aresample=44100,atempo=1.1,tremolo=f=31:d=0.75,highpass=f=200,lowpass=f=4800,aecho=0.8:0.6:60|150:0.35|0.2,volume=0.95"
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
import re, difflib
if not os.environ.get("NOVEL_FAKE"):
    from faster_whisper import WhisperModel
    import fugashi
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


def tts(text, c, kana=None, emo=None):
    """2027-01-02：「…」は声に読ませない（文の途中も）。「…」で区切って別々に作り、無音の間でつなぐ"""
    parts = [x for x in re.split(r"…+", text)]
    if len(parts) <= 1:
        return tts1(text, c, kana, emo)
    out = []
    for k, x in enumerate(parts):
        x = x.strip("、。 　").lstrip("っッ、")
        if k > 0 and out:
            out.append(np.zeros(int(SR * 0.45), np.float32))
        if re.search(r"[ぁ-んァ-ン一-龥A-Za-z0-9]", x):
            out.append(tts1(x + ("" if x.endswith(("。", "？", "！", "?", "!")) else ("。" if k == len(parts) - 1 else "、")), c, None, emo))
    return np.concatenate(out) if out else np.zeros(int(SR * 0.5), np.float32)


def tts1(text, c, kana=None, emo=None):
    """候補を順に作って聞き起こし、台本どおりに聞こえる版だけを使う"""
    if os.environ.get("NOVEL_FAKE"):
        REPORT.append({"text": text, "used": "試し", "heard": text, "match": 1.0})
        return (np.sin(2 * np.pi * 220 * np.arange(int(SR * len(text) / 7)) / SR) * 0.2).astype(np.float32)
    text = re.sub(r"^…+", "", text)          # 2027-01-02：頭の「……」は読ませない（「あ」「え」という余計な声が入る）。間は時間で取る
    c = dict(c)
    if emo:
        c["speed"] = c.get("speed", 0.92) * emo.get("speed", 1); c["inton"] = emo.get("inton", c.get("inton", 1.0))
    sp = c.get("speed", 0.92)
    cands = []
    if kana:
        q, n = _safe_accent(_query(text, c, sp), kana, c)
        if n: cands.append(("アクセント直し", q))
    cands += [("元の読み", _query(text, c, sp)), ("少しゆっくり", _query(text, c, sp * 0.93)), ("ゆっくり", _query(text, c, sp * 0.85)),
              ("もっとゆっくり", _query(text, c, sp * 0.76))]   # 2027-01-02：1.5倍速で崩れる文は、その文だけ速さを落として聞き取れる版を使う
    if kana:
        q, n = _safe_accent(_query(text, c, sp * 0.93), kana, c)
        if n: cands.append(("アクセント直し・ゆっくり", q))
    best = None
    cands = cands + cands                     # 同じ読み方でも作るたびに少し違うので、もう一巡試す
    for name, q in cands:
        x = _synth(q, c)
        hd = hear(x)
        sc = score(text, hd)
        if c.get("fx") == "ghost":              # 幽霊の声は加工が強いので、加工前の声で確かめる
            sc = max(sc, 0.0)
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


def bell_ring(sec=1.3):
    """昔の黒電話：小槌が二つの鐘を1秒に約20回交互に打つ「ジリリリン」"""
    n = int(SR * (sec + 0.9)); out = np.zeros(n, np.float32); t = np.arange(int(SR * 0.9)) / SR
    modes = [(1.0, 1.0), (2.76, 0.6), (5.40, 0.35), (8.93, 0.2)]               # 鐘の倍音（整数倍でない金属の響き）
    for k in range(int(sec * 21)):
        f0 = 1050 if k % 2 == 0 else 1180
        strike = sum(a * np.sin(2 * np.pi * f0 * m * t) * np.exp(-t / (0.35 / m)) for m, a in modes)
        strike += rng.standard_normal(len(t)).astype(np.float32) * np.exp(-t / 0.004) * 0.6      # 打つ瞬間のカチッ
        i = int(k * SR / 21); out[i:i + len(t)] += strike.astype(np.float32)[:n - i]
    return ff(out / (np.abs(out).max() or 1), "highpass=f=400,acompressor=threshold=-14dB:ratio=3") * 0.95


def croak(dur=1.8, seed=0, rate0=22, rate1=38):
    """2027-01-02：女の幽霊の、喉の奥で鳴るような「ア゛ア゛ア゛…」。声帯のきしみ（ボーカルフライ）を合成して作る"""
    rng = np.random.default_rng(seed); n = int(SR * dur); out = np.zeros(n + SR // 10, np.float32)
    t = 0.0; k = 0
    tt = np.arange(int(SR * 0.03)) / SR
    while t < dur:
        r = rate0 + (rate1 - rate0) * (t / dur)
        i = int(t * SR)
        a = (0.55 + 0.45 * rng.random()) * min(1.0, t / 0.35 + 0.15)
        click = sum(g * np.sin(2 * np.pi * (f * (0.97 + 0.06 * rng.random())) * tt) * np.exp(-tt * d)
                    for f, g, d in ((520, 1.0, 180), (880, 0.8, 220), (2450, 0.35, 380), (3300, 0.2, 500)))
        out[i:i + len(click)] += (a * click).astype(np.float32)
        t += (1.0 / r) * (0.75 + 0.5 * rng.random()); k += 1
    breath = rng.standard_normal(len(out)).astype(np.float32)
    out += ff(breath, "bandpass=f=1400:w=1800") * 0.06
    fo = int(SR * 0.3); out[-fo:] *= np.linspace(1, 0, fo)
    return out / (np.abs(out).max() or 1) * 0.85


def tinnitus(dur=1.6, f=3150):
    """キーンという耳鳴り。幽霊が出る直前の小さな違和感（わざとらしい大音量の代わり）"""
    t = np.arange(int(SR * dur)) / SR
    env = np.minimum(1, t / (dur * 0.7)) * np.minimum(1, (dur - t) / 0.12)
    return (np.sin(2 * np.pi * f * t) * env * 0.5).astype(np.float32)


SE_DIR = os.environ.get("NOVEL_SE", "/tmp/se")
def se_file(name, gain=1.0, start=0.0, dur=None):
    fn = os.path.join(SE_DIR, name)
    cmd = ["ffmpeg", "-v", "error", "-ss", str(start)] + (["-t", str(dur)] if dur else []) + ["-i", fn, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    x = np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32).copy()
    pk = np.abs(x).max() or 1.0
    return x / pk * 0.9 * gain


def se(kind):
    f = ep.get("se_files", {}).get(kind)
    if f and os.path.exists(os.path.join(SE_DIR, f["file"] if isinstance(f, dict) else f)):
        f = f if isinstance(f, dict) else {"file": f}
        x = se_file(f["file"], f.get("gain", 1.0), f.get("start", 0.0), f.get("dur"))
        if f.get("dur"):
            fo = min(int(SR * 0.4), len(x)); x[-fo:] *= np.linspace(1, 0, fo)      # 切った終わりは短く消す
        if f.get("layers"):                                                      # 宿じゅうの電話など：ずらして重ねる
            out = np.zeros(len(x) + int(SR * max(f["layers"])), np.float32)
            for k, o in enumerate(f["layers"]):
                i = int(SR * o); out[i:i + len(x)] += x * (0.85 ** k)
            x = out / max(1.0, np.abs(out).max() / 0.9)
        return x
    if kind in ("storm",):
        n = int(SR * 4); return ff(noise(n, "brown"), "lowpass=f=180") * env(n, 0.05, 1.2) * 1.2
    if kind in ("knock", "bang", "bang3"):
        k_n = {"knock": 3, "bang": 1, "bang3": 3}[kind]; gap = 0.33 if kind == "knock" else 0.55
        out = np.zeros(int(SR * (0.6 + gap * k_n)), np.float32)
        for k in range(k_n):
            n = int(SR * 0.25); t = np.arange(n) / SR
            b = (np.sin(2 * np.pi * 70 * t) + noise(n) * 0.5) * np.exp(-t / (0.03 if kind == "knock" else 0.07))
            s_ = int(SR * (0.02 + gap * k)); out[s_:s_ + n] += b * (0.9 if kind == "knock" else 1.6)
        return ff(out, "lowpass=f=1400")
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
        return ff(buzz, "lowpass=f=2500") + (np.sin(2 * np.pi * 50 * t) * np.exp(-t / 0.25) * (t >= 0.35)).astype(np.float32) * 0.8
    if kind in ("hit", "scare"):
        n = int(SR * 3); t = np.arange(n) / SR
        boom = np.sin(2 * np.pi * 38 * t) * np.exp(-t / 0.9)
        cl = sum(np.sin(2 * np.pi * f * t) for f in (1760, 1864, 2217, 2489)) / 4 * np.exp(-t / 1.2) * 0.45
        x = (boom + cl).astype(np.float32)
        if kind == "scare":                                                     # 突然の大きな音：金属をこするような叫び＋低い衝撃
            scr = np.sin(2 * np.pi * np.cumsum(2400 + 900 * np.sin(2 * np.pi * 7 * t)) / SR) * np.exp(-t / 0.7) * 0.6
            x = x * 1.3 + scr.astype(np.float32) + noise(n) * np.exp(-t / 0.08).astype(np.float32) * 0.8
        return ff(x, "aecho=0.8:0.6:120|260:0.3|0.2")
    if kind == "ring":
        return np.concatenate([bell_ring(1.3), np.zeros(int(SR * 1.4), np.float32), bell_ring(1.3)])
    if kind == "ring2":
        return np.concatenate([bell_ring(1.3), np.zeros(int(SR * 1.4), np.float32), bell_ring(1.3), np.zeros(int(SR * 1.4), np.float32), bell_ring(1.3)])
    if kind == "ringall":                                                       # 宿じゅうの電話が一斉に
        a = bell_ring(3.5); b = np.roll(bell_ring(3.5), int(SR * 0.13)) * 0.8; c = np.roll(ff(bell_ring(3.5), "lowpass=f=2500"), int(SR * 0.27)) * 0.7
        return (a + b + c) * 0.8
    if kind == "pickup":
        n = int(SR * 0.25); t = np.arange(n) / SR
        return (noise(n) * np.exp(-t / 0.02) * 0.5).astype(np.float32)
    if kind == "hangup":
        out = [se("pickup")]
        for k in range(3):
            n = int(SR * 0.45); t = np.arange(n) / SR
            out += [(np.sin(2 * np.pi * 400 * t) * 0.18).astype(np.float32), np.zeros(int(SR * 0.45), np.float32)]
        return np.concatenate(out)
    if kind == "water":
        n = int(SR * 4); x = ff(noise(n), "bandpass=f=600:w=500") * (0.4 + 0.3 * rng.random(n).astype(np.float32))
        return ff(x, "lowpass=f=2500") * np.hanning(n).astype(np.float32) * 0.5
    if kind == "crash":
        n = int(SR * 1.6); t = np.arange(n) / SR
        x = sum(np.sin(2 * np.pi * f * t) * np.exp(-t / d_) for f, d_ in ((620, 0.5), (1430, 0.35), (2890, 0.25), (4100, 0.2)))
        for k in range(4):                                                      # 転がる
            i = int(SR * (0.25 + 0.18 * k)); x[i:] += 0.4 * np.sin(2 * np.pi * 1430 * t[:n - i]) * np.exp(-t[:n - i] / 0.15) / (k + 1)
        return (x / 3 + noise(n) * np.exp(-t / 0.05) * 0.8).astype(np.float32) * 1.2
    if kind == "scratch":
        n = int(SR * 2.4); out = np.zeros(n, np.float32)
        for k in range(8):
            m = int(SR * 0.16); t = np.arange(m) / SR
            sc = ff(noise(m), "bandpass=f=3200:w=2500") * np.hanning(m).astype(np.float32) * 0.5
            i = int(SR * 0.28 * k); out[i:i + m] += sc[:n - i]
        return out
    if kind == "drag":
        n = int(SR * 5); t = np.arange(n) / SR
        return ff(noise(n, "brown"), "lowpass=f=400") * (0.5 + 0.5 * np.sin(2 * np.pi * 0.8 * t) ** 2).astype(np.float32) * np.linspace(1, 0.1, n).astype(np.float32) * 0.9
    return np.zeros(1, np.float32)


def ambience(n, storm):
    t = np.arange(n) / SR
    af = ep.get("amb_files", {})
    if af and all(os.path.exists(os.path.join(SE_DIR, v)) for v in af.values()):      # 2027-01-02：本物の風と雨の録音を敷く
        def loop(name):
            x = se_file(name, 1.0); x = x / (np.sqrt(np.mean(x ** 2)) + 1e-6)
            return np.tile(x, n // len(x) + 1)[:n].astype(np.float32)
        wind, rain = ff(loop(af["wind"]), "lowpass=f=1800") * 0.05, ff(loop(af["rain"]), "lowpass=f=5000") * 0.02
        drone = (np.sin(2 * np.pi * 55 * t) * 0.6 + np.sin(2 * np.pi * 82.6 * t) * 0.35) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.05 * t) ** 2)
        return (wind + rain) * storm + drone.astype(np.float32) * 0.04 * np.clip(storm + 0.4, 0.3, 1.2)
    wind = ff(noise(n, "brown"), "lowpass=f=600,highpass=f=40") * (0.35 + 0.25 * np.sin(2 * np.pi * 0.07 * t) + 0.15 * np.sin(2 * np.pi * 0.19 * t))
    rain = ff(noise(n), "highpass=f=1500,lowpass=f=6000") * 0.025
    drone = (np.sin(2 * np.pi * 55 * t) * 0.6 + np.sin(2 * np.pi * 82.6 * t) * 0.35 + np.sin(2 * np.pi * 110.7 * t) * 0.15)
    drone *= 0.5 + 0.5 * np.sin(2 * np.pi * 0.05 * t) ** 2
    return (wind * 0.22 + rain) * storm + drone.astype(np.float32) * 0.05 * np.clip(storm + 0.4, 0.3, 1.2)


# ───────── 絵 ─────────
def grade(path, light=False):
    im = Image.open(path).convert("RGB")
    sc = max(W * 1.12 / im.width, H * 1.12 / im.height)
    im = im.resize((int(im.width * sc), int(im.height * sc)), Image.LANCZOS)
    if light:                                                                   # 小道具（文字を読ませる）・驚かせる顔は明るめ
        im = ImageEnhance.Brightness(ImageEnhance.Color(im).enhance(0.7)).enhance(0.85)
        return im
    im = ImageEnhance.Color(im).enhance(0.35)
    im = ImageEnhance.Brightness(im).enhance(0.5)
    im = ImageEnhance.Contrast(im).enhance(1.3)
    a = np.asarray(im).astype(np.float32)
    a[..., 0] *= 0.85; a[..., 2] *= 1.12
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    r = np.sqrt(((xx - a.shape[1] / 2) / (a.shape[1] / 2)) ** 2 + ((yy - a.shape[0] / 2) / (a.shape[0] / 2)) ** 2)
    a *= np.clip(1.15 - 0.75 * r ** 1.6, 0.15, 1)[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


GRAIN = [Image.fromarray(np.clip(128 + rng.normal(0, 22, (H // 2, W // 2)), 0, 255).astype(np.uint8)).resize((W, H)) for _ in range(6)]


def crop(bg, zoom, shake=0):
    w, h = int(W * zoom), int(H * zoom)
    cx, cy = bg.width / 2 + rng.uniform(-shake, shake), bg.height / 2 + rng.uniform(-shake, shake)
    return bg.crop((int(cx - w / 2), int(cy - h / 2), int(cx + w / 2), int(cy + h / 2))).resize((W, H), Image.BILINEAR)


def frame(bg, k, zoom, text, shown, who, shake=0, red=False, over=None):
    base = Image.new("RGB", (W, H), (0, 0, 0)) if bg is None else crop(bg, zoom, shake)
    if over is not None:                                                        # 一瞬の顔（サブリミナル・驚かせ）
        base = crop(over[0], 0.92, over[2]) if over[1] >= 0.99 else Image.blend(base, crop(over[0], 0.92), over[1])
    if bg is not None or over is not None:
        base = Image.blend(base, Image.merge("RGB", [GRAIN[k % 6]] * 3), 0.07)
    if text:
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        d.rectangle((0, H - 360, W, H), fill=(0, 0, 0, 150))
        f = FONT("Medium", 46)
        y = H - 320
        if who not in ("語り",):
            name = {"囁き": "？？？", "電話の声": "？？？", "千代": "？？？"}.get(who, who)
            d.text((150, y), f"【{name}】", font=FONT("SemiBold", 38), fill=(214, 196, 150, 255)); y += 58
        s = text[:shown]
        rows, row = [], ""
        for ch in s:
            if d.textlength(row + ch, font=f) > W - 300:
                rows.append(row); row = ch
            else:
                row += ch
        rows.append(row)
        col = (205, 25, 25, 255) if red else (235, 235, 240, 255)
        for r_ in rows[:4]:
            jx = rng.uniform(-3, 3) if red else 0
            d.text((150 + jx, y + (rng.uniform(-2, 2) if red else 0)), r_, font=f, fill=col); y += 66
        base = Image.alpha_composite(base.convert("RGBA"), ov).convert("RGB")
    return base


def card_frames(lines_, n_frames, p):
    for k in range(n_frames):
        a = min(1, k / (FPS * 1.0), (n_frames - k) / (FPS * 0.8))
        im = Image.new("RGB", (W, H), (0, 0, 0)); d = ImageDraw.Draw(im)
        for (txt, size, y, col) in lines_:
            f = FONT("SemiBold", size); tw = d.textlength(txt, font=f)
            d.text(((W - tw) / 2, y), txt, font=f, fill=tuple(int(c * a) for c in col))
        p.stdin.write(im.tobytes())


# ───────── 組み立て ─────────
import glob
cast, pick = ep["cast"], ep["pick"]
PROPS = os.environ.get("NOVEL_PROPS", "/tmp/props")
def load(key, light=False):
    pp = os.path.join(PROPS, f"{key}.jpg")
    if os.path.exists(pp):
        return grade(pp, light=True)
    return grade(sorted(glob.glob(os.path.join(IMG, f"*_{pick[key]}.jpg")))[0], light=light)
scenes = {l["scene"] for l in ep["lines"] if l.get("scene") and l["scene"] != "black"}
bgs = {sc: load(sc) for sc in scenes}
faces = {k: load(k, light=True) for k in {l.get("flash") for l in ep["lines"]} | {l.get("sub") for l in ep["lines"]} if k and k != "none"}

segs, t = [], 5.0                                                               # 最初の5秒は題名
voice_track = []
for ln in ep["lines"]:
    if ln.get("card"):
        dur = 6.0 if ln.get("end") else 3.6
        segs.append({**ln, "scene": "card", "t0": t, "t1": t + dur}); t += dur
        continue
    c = dict(cast[ln["who"]], **({"style": ln["style"]} if ln.get("style") else {}))
    a = np.zeros(int(SR * 1.2), np.float32) if ln.get("novoice") else tts(ln.get("say", ln["text"]), c, ln.get("kana"), ln.get("emo"))
    if c.get("fx") == "ghost" and not os.environ.get("NOVEL_FAKE"):
        a = np.concatenate([croak(1.3, seed=len(segs)) * 0.55, np.zeros(int(SR * 0.15), np.float32), a])   # say：読み方を指定（佐伯＝さえき など）
    lead = 2.9 if ln.get("se") in ("ring", "ring2") else (3.2 if ln.get("se") == "ringall" else (0.8 if ln["text"].startswith("……") else 0.35))
    st = t + lead
    dur = len(a) / SR
    tail = ep.get("gap", 0.55) + ln.get("pause", 0)
    seg = {**ln, "t0": t, "v0": st, "v1": st + dur}
    if ln.get("flash"):
        seg["fl"] = (t + 0.15) if ln.get("flash_at") == "start" else (st + dur + 0.25)
        if ln.get("flash_at") != "start":
            tail += 1.6
        else:
            seg["v0"] += 1.0; seg["v1"] += 1.0; st += 1.0
    seg["t1"] = st + dur + tail
    segs.append(seg); voice_track.append((st, a, ln.get("pan", 0)))
    t = seg["t1"]
    print(f"{ln['who']}：{ln['text'][:20]}  {dur:.1f}秒", flush=True)
total = t
N = int(total * SR)
L_, R_ = np.zeros(N, np.float32), np.zeros(N, np.float32)
venv = np.zeros(N, np.float32)
for st, a, pan in voice_track:
    i = int(st * SR); a = a[:N - i]
    gl, gr = (1 - max(0, pan)) , (1 + min(0, pan))
    L_[i:i + len(a)] += a * gl; R_[i:i + len(a)] += a * gr; venv[i:i + len(a)] = 1
venv = np.convolve(venv, np.ones(SR // 5) / (SR // 5), "same")
storm = np.full(N, 0.06, np.float32)
LV = {"sea": 1.0, "port": 0.9, "inn": 0.55, "window": 0.25, "dawn": 0.0, "ferry": 0.0, "island": 0.0}   # 2027-01-02：嵐は外だけ
for s_ in segs:
    s_.setdefault("scene", None)
for s_ in segs:
    lvl = 0.0 if s_.get("silent") else LV.get(s_["scene"], 0.06)
    storm[int(s_["t0"] * SR):int(s_["t1"] * SR)] = lvl
storm = np.convolve(storm, np.ones(SR // 3) / (SR // 3), "same").astype(np.float32)
bed = ambience(N, storm) * (1 - 0.65 * venv)
for s_ in segs:                                                                 # 夜明けからは波の音だけ（穏やかに）
    if s_["scene"] in ("dawn", "ferry", "island"):
        i0, i1 = int(s_["t0"] * SR), int(s_["t1"] * SR)
        bed[i0:i1] += ff(noise(i1 - i0, "brown"), "lowpass=f=500") * 0.08
LOUD = []
for s_ in segs:
    if s_.get("se"):
        x = tinnitus(1.4) * 0.14 if s_["se"] == "hit" else se(s_["se"]) * (0.5 if s_["se"] in ("bang", "bang3", "crash", "storm") else 1.0)
        i = int(s_["t0"] * SR) + (0 if s_["se"] in ("blackout", "ring", "ring2", "ringall", "pickup", "crash", "bang", "storm") else int(0.2 * SR))
        if s_["se"] in ("hit", "hangup"):
            i = int(s_["v1"] * SR)
        (LOUD if s_["se"] in ("ring", "ring2", "ringall", "hit", "blackout", "bang", "bang3", "crash") else [(None, None)]).append((i, x))
        if s_["se"] not in ("ring", "ring2", "ringall", "hit", "blackout", "bang", "bang3", "crash"):
            bed[i:i + len(x)] += x[:N - i] * 0.9
    if s_.get("fl") and s_.get("flash") != "none":
        fi = int(s_["fl"] * SR)
        LOUD.append((max(0, fi - int(SR * 1.5)), tinnitus(1.5) * 0.12))
        LOUD.append((fi, croak(1.6, seed=fi % 97) * 0.75))
L_ += bed; R_ += bed
for i, x in LOUD:
    if i is None: continue
    x = x[:N - i]; L_[i:i + len(x)] += x * 1.1; R_[i:i + len(x)] += x * 1.1
st_ = np.stack([L_, R_], 1).astype(np.float32)
p_ = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-af", "loudnorm=I=-16:TP=-1.0:LRA=18",
                     "-ar", str(SR), "-c:a", "aac", "-b:a", "192k", os.path.join(OUT, "audio.m4a")], input=st_.tobytes(), check=True)

JOLTS = [(s_["t0"], 28) for s_ in segs if s_.get("se") in ("ring", "ringall", "crash", "bang")] + [(s_["v1"], 22) for s_ in segs if s_.get("se") == "hit"] + \
        [(s_["fl"], 40) for s_ in segs if s_.get("fl")]
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                        "-c:v", "libx264", "-crf", "19", "-preset", "veryfast", "-pix_fmt", "yuv420p", os.path.join(OUT, "video.mp4")], stdin=subprocess.PIPE)
card_frames([(ep["title"], 130, 390, (230, 230, 238)), ("ヘッドホンでお聞きください", 40, 600, (160, 170, 190))], int(5.0 * FPS), enc)
fr = int(5.0 * FPS)
prev_scene, scene_t0 = None, 0
for s_ in segs:
    nf = int(round(s_["t1"] * FPS)) - fr
    if s_["scene"] == "card":
        lines_ = [(s_["card"], 84, 470, (225, 225, 232))]
        card_frames(lines_, nf, enc); fr += nf; prev_scene = "card"; continue
    if s_["scene"] != prev_scene:
        scene_t0 = s_["t0"]; prev_scene = s_["scene"]
    bg = bgs.get(s_["scene"])
    for k in range(nf):
        tt = (fr + k) / FPS
        zoom = 1.0 - 0.05 * min(1, (tt - scene_t0) / 25)
        frac = (tt - s_["v0"]) / max((s_["v1"] - s_["v0"]) * 0.85, 0.1)
        shown = int(len(s_["text"]) * min(1, max(0, frac)))
        txt = s_["text"] if s_["who"] == "語り" else f"「{s_['text']}」"
        shown = shown if s_["who"] == "語り" else (shown + 1 if shown else 0)
        sh = 0
        for (et, amp) in JOLTS:
            if 0 <= tt - et < 0.5:
                sh = max(sh, amp * (1 - (tt - et) / 0.5))
        over = None
        if s_.get("fl") and s_.get("flash") not in (None, "none") and 0 <= tt - s_["fl"] < 0.75:
            over = (faces[s_["flash"]], 1.0, 30)                                  # 突然、顔が画面いっぱいに
            txt = ""
        if s_.get("sub") and abs(tt - (s_["v0"] + s_["v1"]) / 2) < 1.0 / FPS:
            over = (faces[s_["sub"]], 1.0, 0)                                     # 1〜2コマだけ顔（見返すと気づく）
        im = frame(bg, fr + k, zoom, txt, shown, s_["who"], sh, s_.get("red"), over)
        enc.stdin.write(im.tobytes())
    fr += nf
enc.stdin.close(); enc.wait()
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(OUT, "video.mp4"), "-i", os.path.join(OUT, "audio.m4a"), "-c:v", "copy", "-c:a", "copy",
                "-shortest", os.path.join(OUT, "novel.mp4")], check=True)
os.remove(os.path.join(OUT, "video.mp4"))
allr = 1.0 if os.environ.get("NOVEL_FAKE") else difflib.SequenceMatcher(None, yomi("".join(r["text"] for r in REPORT)), yomi("".join(r["heard"] for r in REPORT)), autojunk=False).ratio()
json.dump({"match": round(allr, 4), "lines": REPORT}, open(os.path.join(OUT, "listen_report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("完成", f"{total:.1f}秒", "聞き起こしの一致", f"{allr:.1%}")
for r in REPORT:
    if r["match"] < 0.9:
        print("  合わない文", f"{r['match']:.0%}", r["text"], "→", r["heard"])
