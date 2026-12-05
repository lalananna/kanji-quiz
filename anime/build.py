"""ショートアニメの準備と仕上げ。
  python3 anime/build.py voice ep.json work/   … 声と効果音を作って、Blender 用の台本(script.json)と音(audio.wav)を作る
  python3 anime/build.py compose ep.json work/ frames/ out.mp4 … 描画した絵に字幕・画面効果・音をつけて動画にする
台本は「shots」形式（1カット＝dur 秒。say でセリフ、sfx で効果音、fx で画面効果）。
"""
import json, os, sys, subprocess, urllib.parse, urllib.request, wave, math, io, random
import numpy as np

AIVIS = os.environ.get("AIVIS_URL", "http://127.0.0.1:10101")
SR = 44100
VOICES = {"pola": ("コハク", "あまあま", 0.12), "roomie": ("まお", "ふつー", 0.0)}


def req(path, data=None, raw=False):
    r = urllib.request.Request(AIVIS + path, data=data, method="POST" if data is not None else "GET",
                               headers={"Content-Type": "application/json"} if data is not None else {})
    b = urllib.request.urlopen(r, timeout=300).read()
    return b if raw else json.loads(b)


def speaker_id(name, style):
    for sp in req("/speakers"):
        if sp["name"] == name:
            return next((st["id"] for st in sp["styles"] if st["name"] == style), sp["styles"][0]["id"])
    raise SystemExit(f"声が見つからない: {name}")


def wav_to_np(b):
    w = wave.open(io.BytesIO(b))
    a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    if w.getnchannels() == 2:
        a = a.reshape(-1, 2).mean(axis=1)
    if w.getframerate() != SR:
        x = np.linspace(0, len(a) - 1, int(len(a) * SR / w.getframerate()))
        a = np.interp(x, np.arange(len(a)), a)
    return a.astype(np.float32)


def _t(d):
    return np.linspace(0, d, int(SR * d), False)


def sfx(kind):
    rng = np.random.default_rng(len(kind))
    if kind == "chin":       # 電子レンジのチン
        t = _t(1.2)
        return (0.5 * np.exp(-t * 3.5) * (np.sin(2 * np.pi * 2093 * t) + 0.5 * np.sin(2 * np.pi * 4186 * t) + 0.25 * np.sin(2 * np.pi * 3136 * t))).astype(np.float32)
    if kind == "bigchin":    # 宇宙船の巨大なチーーン
        t = _t(3.0)
        a = np.exp(-t * 0.9) * (np.sin(2 * np.pi * 523 * t) + 0.6 * np.sin(2 * np.pi * 1046 * t) + 0.4 * np.sin(2 * np.pi * 784 * t) + 0.3 * np.sin(2 * np.pi * 262 * t))
        echo = np.zeros_like(a)
        for k, g in ((int(SR * 0.25), 0.4), (int(SR * 0.5), 0.2)):
            echo[k:] += a[:-k] * g
        return (0.55 * (a + echo) / 2).astype(np.float32)
    if kind == "beep":       # ピロピロ（交信）
        t = _t(2.0)
        f = 900 + 500 * np.sign(np.sin(2 * np.pi * 7 * t)) + 200 * np.sin(2 * np.pi * 0.5 * t)
        ph = 2 * np.pi * np.cumsum(f) / SR
        return (0.18 * np.sign(np.sin(ph)) * np.minimum(1, (2.0 - t) * 3)).astype(np.float32)
    if kind == "ring":       # 目覚ましのジリリリ
        t = _t(1.6)
        gate = (np.sin(2 * np.pi * 28 * t) > 0).astype(float)
        tone = np.sin(2 * np.pi * 2350 * t) + 0.6 * np.sin(2 * np.pi * 3520 * t) + 0.3 * np.sin(2 * np.pi * 4700 * t)
        return (0.22 * tone * (0.35 + 0.65 * gate) * np.minimum(1, (1.6 - t) * 6)).astype(np.float32)
    if kind == "bigring":    # 巨大目覚ましのジリリリ（低く・響く）
        t = _t(2.6)
        gate = (np.sin(2 * np.pi * 14 * t) > 0).astype(float)
        tone = np.sin(2 * np.pi * 620 * t) + 0.7 * np.sin(2 * np.pi * 930 * t) + 0.4 * np.sin(2 * np.pi * 1240 * t)
        a = tone * (0.3 + 0.7 * gate) * np.minimum(1, (2.6 - t) * 2)
        echo = np.zeros_like(a)
        for k, g in ((int(SR * 0.18), 0.35), (int(SR * 0.36), 0.18)):
            echo[k:] += a[:-k] * g
        return (0.3 * (a + echo)).astype(np.float32)
    if kind == "sparkle":
        out = np.zeros(int(SR * 1.0), np.float32)
        for i, f in enumerate((1568, 2093, 2637, 3136)):
            t = _t(0.5)
            s = int(SR * i * 0.09)
            out[s:s + len(t)] += (0.25 * np.exp(-t * 7) * np.sin(2 * np.pi * f * t)).astype(np.float32)
        return out
    if kind == "rumble":     # ゴゴゴ
        t = _t(4.0)
        n = rng.standard_normal(len(t))
        k = np.ones(400) / 400
        low = np.convolve(n, k, mode="same") * 8
        return (0.5 * low * np.minimum(1, t / 1.2) * np.minimum(1, (4.0 - t) * 2)).astype(np.float32)
    if kind == "rip":
        t = _t(0.6)
        n = rng.standard_normal(len(t))
        return (n * (np.exp(-((t - 0.12) / 0.09) ** 2) + 0.4 * np.exp(-((t - 0.3) / 0.05) ** 2)) * 0.35).astype(np.float32)
    return np.zeros(int(SR * 0.3), np.float32)


def bgm(dur):
    """やさしいループBGM（C-G-Am-F のアルペジオ）"""
    out = np.zeros(int(SR * dur), np.float32)
    chords = [(261.6, 329.6, 392.0), (196.0, 246.9, 293.7), (220.0, 261.6, 329.6), (174.6, 220.0, 261.6)]
    step = 0.25
    n = 0
    for k in range(int(dur / step)):
        c = chords[(k // 8) % 4]
        f = c[k % 3] * (2 if k % 6 >= 3 else 1)
        t = _t(0.35)
        s = int(SR * k * step)
        tone = 0.06 * np.exp(-t * 6) * (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t))
        e = min(len(out), s + len(t))
        out[s:e] += tone[:e - s].astype(np.float32)
    return out


def mix_into(buf, a, at):
    s = int(at * SR)
    if s + len(a) > len(buf):
        buf = np.concatenate([buf, np.zeros(s + len(a) - len(buf), np.float32)])
    buf[s:s + len(a)] += a
    return buf


def voice(ep_path, work):
    ep = json.load(open(ep_path, encoding="utf-8"))
    fps = ep.get("fps", 15)
    os.makedirs(work, exist_ok=True)
    ids = {k: speaker_id(*v[:2]) for k, v in VOICES.items()}
    t = 0.0
    voice_buf = np.zeros(1, np.float32)
    pola_buf = np.zeros(1, np.float32)
    fx_buf = np.zeros(1, np.float32)
    shots, subs = [], []
    for sh in ep["shots"]:
        dur = sh["dur"]
        if sh.get("say"):
            sy = sh["say"]
            sid = ids[sy["who"]]
            q = req(f"/audio_query?text={urllib.parse.quote(sy.get('voice', sy['text']))}&speaker={sid}", data=b"")
            q["pitchScale"] = VOICES[sy["who"]][2]
            a = wav_to_np(req(f"/synthesis?speaker={sid}", data=json.dumps(q).encode(), raw=True))
            at = t + sy.get("at", 0.2)
            dur = max(dur, sy.get("at", 0.2) + len(a) / SR + 0.25)
            voice_buf = mix_into(voice_buf, a, at)
            if sy["who"] == "pola":
                pola_buf = mix_into(pola_buf, a, at)
            subs.append({"t0": at, "t1": at + len(a) / SR + 0.3, "text": sy["text"], "who": sy["who"]})
        for kind, off in sh.get("sfx", []):
            fx_buf = mix_into(fx_buf, sfx(kind), t + off)
        s2 = {k: v for k, v in sh.items() if k not in ("say", "sfx")}
        s2.update(t0=round(t, 3), t1=round(t + dur, 3))
        shots.append(s2)
        t += dur
    total = t
    n = int(total * SR)
    pad = lambda a: np.concatenate([a, np.zeros(max(0, n - len(a)), np.float32)])[:n]
    voice_buf, pola_buf, fx_buf = pad(voice_buf), pad(pola_buf), pad(fx_buf)
    music = bgm(total)
    # セリフ中は BGM を下げる
    env = np.convolve(np.abs(voice_buf), np.ones(4410) / 4410, mode="same")
    music *= np.clip(1 - env * 25, 0.35, 1)
    full = voice_buf + fx_buf * 0.9 + music
    full /= max(1.0, np.abs(full).max() / 0.95)
    N = int(total * fps)
    hop = SR // fps
    mouth = [float(np.sqrt(np.mean(pola_buf[f * hop:(f + 1) * hop] ** 2))) for f in range(N)]
    mx = max(mouth) or 1
    mouth = [round(min(1, m / mx * 1.6), 3) for m in mouth]
    blinks = [round(x, 2) for x in np.arange(2.3, total, 3.3)]
    script = {"fps": fps, "shots": shots, "mouth": mouth, "blinks": blinks, "samples": ep.get("samples", 4),
              "scene": ep.get("scene", "room"), "onigiri": ep.get("onigiri", False), "ahoge_len": 0.085,
              "nori_off_at": None}
    json.dump(script, open(os.path.join(work, "script.json"), "w", encoding="utf-8"), ensure_ascii=False)
    json.dump({"subs": subs, "shots": shots}, open(os.path.join(work, "subs.json"), "w", encoding="utf-8"), ensure_ascii=False)
    pcm = (np.clip(full, -1, 1) * 32767).astype(np.int16)
    w = wave.open(os.path.join(work, "audio.wav"), "wb")
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes()); w.close()
    print(f"音：{total:.1f}秒 / {N}フレーム")


def speed_lines(im, t, strength=1.0):
    from PIL import ImageDraw
    W, H = im.size
    ov = im.copy()
    d = ImageDraw.Draw(ov)
    r = random.Random(int(t * 15))
    cx, cy = W / 2, H * 0.4
    for _ in range(70):
        a = r.uniform(0, 2 * math.pi)
        r0 = r.uniform(0.42, 0.55) * W
        r1 = W * 1.2
        w = r.uniform(2, 7)
        p0 = (cx + math.cos(a) * r0, cy + math.sin(a) * r0)
        p1 = (cx + math.cos(a) * r1, cy + math.sin(a) * r1)
        d.line([p0, p1], fill=(255, 255, 255), width=int(w))
    from PIL import Image
    return Image.blend(im, ov, 0.55 * strength)


def compose(ep_path, work, frames, out):
    from PIL import Image, ImageDraw, ImageFont
    ep = json.load(open(ep_path, encoding="utf-8"))
    fps = ep.get("fps", 15)
    meta = json.load(open(os.path.join(work, "subs.json"), encoding="utf-8"))
    subs, shots = (meta["subs"], meta["shots"]) if isinstance(meta, dict) else (meta, [])
    fdir = os.path.join(os.path.dirname(__file__), "..", "fonts")
    ttf = sorted(f for f in os.listdir(fdir) if f.lower().endswith((".ttf", ".otf")))
    bold = [f for f in ttf if "Bold" in f] or ttf
    fp = os.path.join(fdir, bold[0])
    font, small, tiny = ImageFont.truetype(fp, 58), ImageFont.truetype(fp, 40), ImageFont.truetype(fp, 26)
    files = sorted(f for f in os.listdir(frames) if f.endswith(".png"))
    tmp = os.path.join(work, "comp")
    os.makedirs(tmp, exist_ok=True)
    rng = random.Random(3)
    for i, fn in enumerate(files):
        t = i / fps
        im = Image.open(os.path.join(frames, fn)).convert("RGB")
        W, H = im.size
        sh = next((s for s in shots if s["t0"] <= t < s["t1"]), {})
        st = t - sh.get("t0", 0)
        fx = sh.get("fx", [])
        if "lines" in fx:
            im = speed_lines(im, t)
        if "shake" in fx:
            dx, dy = rng.randint(-14, 14), rng.randint(-14, 14)
            big = im.resize((W + 40, H + 40))
            im = big.crop((20 + dx, 20 + dy, 20 + dx + W, 20 + dy + H))
        if "flash" in fx and st < 0.6:
            im = Image.blend(im, Image.new("RGB", im.size, (255, 255, 250)), max(0, 0.85 - st * 1.4))
        d = ImageDraw.Draw(im)
        if t < 2.2:
            d.rounded_rectangle([60, 120, W - 60, 250], 40, fill=(255, 255, 255))
            d.text((W / 2, 185), f"宇宙人ポラ #{ep.get('no', 1)}「{ep['title']}」", font=small, fill=(90, 70, 110), anchor="mm")
        s = next((x for x in subs if x["t0"] <= t < x["t1"]), None)
        if s:
            col = (110, 80, 170) if s["who"] == "pola" else (70, 70, 80)
            tw = d.textlength(s["text"], font=font)
            f2 = font if tw < W - 120 else ImageFont.truetype(fp, int(58 * (W - 120) / tw))
            tw = d.textlength(s["text"], font=f2)
            d.rounded_rectangle([W / 2 - tw / 2 - 40, H - 420, W / 2 + tw / 2 + 40, H - 300], 50, fill=(255, 255, 255))
            d.text((W / 2, H - 360), s["text"], font=f2, fill=col, anchor="mm")
        d.text((W - 30, H - 40), "音声：AivisSpeech: コハク・まお", font=tiny, fill=(150, 150, 160), anchor="rm")
        im.save(os.path.join(tmp, f"c_{i:05d}.png"))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", os.path.join(tmp, "c_%05d.png"),
                    "-i", os.path.join(work, "audio.wav"), "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "20", "-c:a", "aac", "-b:a", "160k", "-shortest", out], check=True)
    print("動画:", out)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "voice":
        voice(sys.argv[2], sys.argv[3])
    elif cmd == "compose":
        compose(*sys.argv[2:6])
