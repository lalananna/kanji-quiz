#!/usr/bin/env python3
"""AivisSpeech（無料・商用可モデルのみ）で予告編風ナレーションのサンプルを作る"""
import io, json, os, subprocess, sys, time, urllib.parse, urllib.request, wave
import numpy as np
URL = os.environ.get("AIVIS_URL", "http://127.0.0.1:10101")
MODELS = {  # ACML 1.0（商用可）のモデルだけ
    "47e53151-a378-46f3-abee-ce13aa07feb1": "阿井田茂",
    "b2bee8fc-3f65-4c99-9607-a1075a10066b": "立神ケイ",
    "470a41e2-863f-4bf2-8a20-bf7cde0d8f7b": "TANAKA",
    "696c98a2-c0b7-4fe7-8cf2-c7e9b8a9bd82": "ろてじん長老",
    "80fe2db4-5891-4550-a3f3-dff9a91c0946": "ろてじん匿名",
    "e5bd2b5e-90a8-4fb3-a69f-2fbd2d3a8a43": "hinakoyuhara",
}
TEXT = ["一八九〇年。", "九月十六日、夜。", "嵐の海に、一隻の軍艦が消えた。", "そして、九十五年後。", "その恩は、空から返ってきた。"]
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
        if st["name"] in ("Shout", "Surprise", "surprise", "Happy", "Silly", "Anger", "怒り", "close-shout", "far-shout"):
            continue
        parts = []
        try:
            for t in TEXT:
                q = json.loads(req(f"/audio_query?text={urllib.parse.quote(t)}&speaker={st['id']}", data=b"", method="POST"))
                q.update(speedScale=0.9, prePhonemeLength=0.1, postPhonemeLength=0.45)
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
        # そのまま版と、予告編版（約1.5半音下げて声の胴を太く・低音を足し・圧縮・響き）
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", base + ".wav", "-b:a", "160k", base + "_そのまま.mp3"])
        af = (f"asetrate={sr}*0.915,aresample={sr},atempo=1.0929,highpass=f=40,equalizer=f=95:t=q:w=0.9:g=7,"
              "equalizer=f=250:t=q:w=1:g=-2,equalizer=f=3500:t=q:w=1.2:g=3,acompressor=threshold=-22dB:ratio=5:attack=4:release=150:makeup=5,"
              "aecho=0.85:0.45:70|130:0.16|0.08,alimiter=limit=0.95")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", base + ".wav", "-af", af, "-b:a", "160k", base + "_予告編.mp3"])
        os.remove(base + ".wav")
        print("made", base, flush=True)
