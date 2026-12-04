"""ショートアニメの準備と仕上げ。
  python3 anime/build.py voice ep.json work/   … 声を作って、Blender 用の台本(script.json)と音声(audio.wav)を作る
  python3 anime/build.py compose ep.json work/ frames/ out.mp4 … 描画した絵に字幕と音をつけて動画にする
"""
import json, os, sys, subprocess, urllib.parse, urllib.request, wave, math
import numpy as np

AIVIS = os.environ.get("AIVIS_URL", "http://127.0.0.1:10101")
SR = 44100
VOICES = {  # 誰 → (話者名, スタイル名, 高さ)
    "pola": ("コハク", "あまあま", 0.12),
    "roomie": ("まお", "ふつー", 0.0),
}


def req(path, data=None, raw=False):
    r = urllib.request.Request(AIVIS + path, data=data, method="POST" if data is not None else "GET",
                               headers={"Content-Type": "application/json"} if data is not None else {})
    b = urllib.request.urlopen(r, timeout=300).read()
    return b if raw else json.loads(b)


def speaker_id(name, style):
    for sp in req("/speakers"):
        if sp["name"] == name:
            for st in sp["styles"]:
                if st["name"] == style:
                    return st["id"]
            return sp["styles"][0]["id"]
    raise SystemExit(f"声が見つからない: {name}")


def wav_to_np(b):
    import io
    w = wave.open(io.BytesIO(b))
    a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    if w.getnchannels() == 2:
        a = a.reshape(-1, 2).mean(axis=1)
    sr = w.getframerate()
    if sr != SR:
        x = np.linspace(0, len(a) - 1, int(len(a) * SR / sr))
        a = np.interp(x, np.arange(len(a)), a)
    return a


def sfx(kind, dur):
    t = np.linspace(0, dur, int(SR * dur), False)
    if kind == "rip":   # ビリッ（フィルムをはがす音）
        n = np.random.default_rng(1).standard_normal(len(t))
        env = np.exp(-((t - 0.12) / 0.09) ** 2) + 0.4 * np.exp(-((t - 0.3) / 0.05) ** 2)
        return (n * env * 0.35).astype(np.float32)
    return np.zeros(len(t), np.float32)


def voice(ep_path, work):
    ep = json.load(open(ep_path, encoding="utf-8"))
    fps = ep.get("fps", 15)
    os.makedirs(work, exist_ok=True)
    ids = {k: speaker_id(*v[:2]) for k, v in VOICES.items()}
    audio, shots, subs, mouth_env = [], [], [], []
    t = 0.0
    for ln in ep["lines"]:
        pre = ln.get("pre", 0.25)
        audio.append(np.zeros(int(SR * pre), np.float32))
        t0 = t
        t += pre
        if ln["who"] == "sfx":
            a = sfx(ln["sfx"], ln.get("dur", 0.6))
            who_pola = False
        else:
            sid = ids[ln["who"]]
            q = req(f"/audio_query?text={urllib.parse.quote(ln.get('voice', ln['text']))}&speaker={sid}", data=b"")
            q["pitchScale"] = VOICES[ln["who"]][2]
            a = wav_to_np(req(f"/synthesis?speaker={sid}", data=json.dumps(q).encode(), raw=True))
            who_pola = ln["who"] == "pola"
        ts = t
        audio.append(a)
        t += len(a) / SR
        if ln.get("text"):
            subs.append({"t0": ts, "t1": t + 0.15, "text": ln["text"], "who": ln["who"]})
        post = ln.get("post", 0.15)
        audio.append(np.zeros(int(SR * post), np.float32))
        t += post
        shots.append({"t0": t0, "t1": t, "cam": ln.get("cam", "mid"), "expr": ln.get("expr", "normal"),
                      "motion": ln.get("motion", "idle"), "ahoge": ln.get("ahoge", "normal"), "look": ln.get("look", [0, 0]),
                      "pola_talks": who_pola, "ts": ts, "te": ts + len(a) / SR})
    full = np.concatenate(audio)
    N = int(len(full) / SR * fps) + 1
    hop = SR // fps
    mouth = []
    for f in range(N):
        tt = f / fps
        s = next((x for x in shots if x["t0"] <= tt < x["t1"]), shots[-1])
        seg = full[f * hop:(f + 1) * hop]
        v = float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0.0
        mouth.append(v if s["pola_talks"] and s["ts"] <= tt <= s["te"] else 0.0)
    mx = max(mouth) or 1
    mouth = [round(min(1, m / mx * 1.6), 3) for m in mouth]
    blinks = [round(x, 2) for x in np.arange(1.3, len(full) / SR, 3.1)]
    nori_line = ep.get("nori_line")
    script = {"fps": fps, "shots": shots, "mouth": mouth, "blinks": blinks, "samples": ep.get("samples", 4),
              "nori_off_at": shots[nori_line]["ts"] + 0.1 if nori_line is not None else None, "ahoge_len": 0.085}
    json.dump(script, open(os.path.join(work, "script.json"), "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(subs, open(os.path.join(work, "subs.json"), "w", encoding="utf-8"), ensure_ascii=False)
    pcm = (np.clip(full, -1, 1) * 32767).astype(np.int16)
    w = wave.open(os.path.join(work, "audio.wav"), "wb")
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes()); w.close()
    print(f"声：{len(full)/SR:.1f}秒 / {N}フレーム")


def compose(ep_path, work, frames, out):
    from PIL import Image, ImageDraw, ImageFont
    ep = json.load(open(ep_path, encoding="utf-8"))
    fps = ep.get("fps", 15)
    subs = json.load(open(os.path.join(work, "subs.json"), encoding="utf-8"))
    fdir = os.path.join(os.path.dirname(__file__), "..", "fonts")
    ttf = sorted(f for f in os.listdir(fdir) if f.lower().endswith((".ttf", ".otf")))
    bold = [f for f in ttf if "Bold" in f] or ttf
    font = ImageFont.truetype(os.path.join(fdir, bold[0]), 58)
    small = ImageFont.truetype(os.path.join(fdir, bold[0]), 40)
    files = sorted(f for f in os.listdir(frames) if f.endswith(".png"))
    tmp = os.path.join(work, "comp")
    os.makedirs(tmp, exist_ok=True)
    for i, fn in enumerate(files):
        t = i / fps
        im = Image.open(os.path.join(frames, fn)).convert("RGB")
        d = ImageDraw.Draw(im)
        W, H = im.size
        if t < 2.2:   # タイトル
            d.rounded_rectangle([60, 120, W - 60, 250], 40, fill=(255, 255, 255))
            d.text((W / 2, 185), f"宇宙人ポラ #1「{ep['title']}」", font=small, fill=(90, 70, 110), anchor="mm")
        s = next((x for x in subs if x["t0"] <= t < x["t1"]), None)
        if s:
            col = (110, 80, 170) if s["who"] == "pola" else (70, 70, 80)
            tw = d.textlength(s["text"], font=font)
            f2 = font if tw < W - 120 else ImageFont.truetype(font.path, int(58 * (W - 120) / tw))
            tw = d.textlength(s["text"], font=f2)
            d.rounded_rectangle([W / 2 - tw / 2 - 40, H - 420, W / 2 + tw / 2 + 40, H - 300], 50, fill=(255, 255, 255, 235))
            d.text((W / 2, H - 360), s["text"], font=f2, fill=col, anchor="mm")
        d.text((W - 30, H - 40), "音声：AivisSpeech: コハク・まお", font=ImageFont.truetype(font.path, 26), fill=(150, 150, 160), anchor="rm")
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
