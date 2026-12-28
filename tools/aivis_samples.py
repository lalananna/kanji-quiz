#!/usr/bin/env python3
"""AivisSpeech（無料・商用可モデルのみ）で予告編風ナレーションのサンプルを作る"""
import io, json, os, subprocess, sys, time, urllib.parse, urllib.request, wave
import numpy as np
URL = os.environ.get("AIVIS_URL", "http://127.0.0.1:10101")
MODELS = {  # ACML 1.0（商用可）のモデルだけ
    "47e53151-a378-46f3-abee-ce13aa07feb1": "阿井田茂",
    "b2bee8fc-3f65-4c99-9607-a1075a10066b": "立神ケイ",
    "470a41e2-863f-4bf2-8a20-bf7cde0d8f7b": "TANAKA",
    "80fe2db4-5891-4550-a3f3-dff9a91c0946": "ろてじん匿名",
}
TEXT = ["千八百九十年、九月十六日、夜。", "紀伊大島の沖で、一隻の軍艦が、嵐に飲み込まれました。",
        "闇の中、生き残った男たちが目指したのは、崖の上に灯る、小さな光でした。",
        "そして、九十五年後。その恩は、思いもよらない形で、返ってくることになります。"]
out = sys.argv[1]
os.makedirs(out, exist_ok=True)


def req(path, data=None, method="GET", ctype="application/json"):
    r = urllib.request.Request(URL + path, data=data, method=method, headers={"Content-Type": ctype} if data else {})
    return urllib.request.urlopen(r, timeout=900).read()


for uuid, name in MODELS.items():
    try:
        dl = f"https://api.aivis-project.com/v1/aivm-models/{uuid}/download?model_type=AIVMX"
        import requests
        r = requests.post(URL + "/aivm_models/install", files={"url": (None, dl)}, timeout=900)
        if r.status_code >= 300:
            raise RuntimeError(f"{r.status_code} {r.text[:300]}")
        print("installed", name, flush=True)
    except Exception as e:
        print("install fail", name, e, flush=True)
sp = json.loads(req("/speakers"))
print([(s["name"], [x["name"] for x in s["styles"]]) for s in sp], flush=True)
n = 0
for s in sp:
    if s["name"] in ("まお", "コハク"):   # 最初から入っている女性の声は飛ばす
        continue
    for st in s["styles"]:
        if st["name"] in ("Shout", "Surprise", "surprise", "Happy", "Silly", "Anger", "怒り", "close-shout", "far-shout", "Far", "Mid"):
            continue
        parts = []
        try:
            for t in TEXT:
                q = json.loads(req(f"/audio_query?text={urllib.parse.quote(t)}&speaker={st['id']}", data=b"", method="POST"))
                q.update(speedScale=0.92, prePhonemeLength=0.1, postPhonemeLength=0.6)
                w = req(f"/synthesis?speaker={st['id']}", data=json.dumps(q).encode(), method="POST")
                with wave.open(io.BytesIO(w)) as wf:
                    sr = wf.getframerate()
                    x = np.frombuffer(wf.readframes(wf.getnframes()), "<i2").astype(np.float32) / 32768
                parts.append(x / (np.abs(x).max() or 1) * 0.85)
        except Exception as e:
            print("synth fail", s["name"], st["name"], e, flush=True)
            continue
        v = np.concatenate(parts)
        n += 1
        base = os.path.join(out, f"{n:02d}_{s['name']}_{st['name']}")
        with wave.open(base + ".wav", "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes((v * 32767).astype("<i2").tobytes())
        # 映画のナレーション品質に整える（響きは付けない）：
        #  低い不要音を切る → 胸の厚み(120Hz)を少し → こもり(300Hz)を抜く → 子音の明瞭さ(4kHz) → 刺さる「サ行」を抑える
        #  → ゆるく圧縮して声の大きさをそろえる → 真空管のような軽い温かみ → YouTube の標準音量(-16LUFS)へ
        film = ("highpass=f=65,equalizer=f=120:t=q:w=0.8:g=3,equalizer=f=320:t=q:w=1.2:g=-3,equalizer=f=4200:t=q:w=1.5:g=2,"
                "deesser=i=0.5:m=0.5:f=0.55,acompressor=threshold=-24dB:ratio=3:attack=8:release=200:makeup=3,"
                "asoftclip=type=tanh:param=0.9,loudnorm=I=-16:TP=-1.5:LRA=7")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", base + ".wav", "-af", film, "-ar", "48000", "-b:a", "192k", base + "_映画品質.mp3"])
        # 同じ処理＋声の質感はそのままに1半音だけ低く（自然さを保つ方式）
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", base + ".wav", "-af", "rubberband=pitch=0.944:formant=preserved," + film,
                        "-ar", "48000", "-b:a", "192k", base + "_映画品質_少し低く.mp3"])
        os.remove(base + ".wav")
        print("made", base, flush=True)
