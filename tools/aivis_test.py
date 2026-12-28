#!/usr/bin/env python3
"""同じ文を書き方を変えて読ませ、声の高さの跳ね上がりを数値で比べる"""
import io, json, os, sys, urllib.parse, urllib.request, wave, subprocess
import numpy as np
URL = "http://127.0.0.1:10101"
def req(path, data=None, method="GET"):
    r = urllib.request.Request(URL + path, data=data, method=method, headers={"Content-Type": "application/json"} if data else {})
    return urllib.request.urlopen(r, timeout=600).read()
sid = next(x["id"] for s in json.loads(req("/speakers")) if s["name"] == "阿井田 茂" for x in s["styles"] if x["name"] == "Heavy")
V = json.load(open(sys.argv[1], encoding="utf-8"))
os.makedirs("out", exist_ok=True)
def f0(x, sr):
    fr, out = 1024, []
    for i in range(0, len(x) - fr, 256):
        s = x[i:i + fr]
        if np.sqrt(np.mean(s ** 2)) < 0.02: continue
        ac = np.correlate(s, s, "full")[fr - 1:]
        lo, hi = sr // 300, sr // 60
        k = lo + np.argmax(ac[lo:hi])
        if ac[k] > 0.3 * ac[0]: out.append(sr / k)
    return np.array(out)
for name, val in V.items():
    text, inton = val[0], val[1]
    pit = val[2] if len(val) > 2 else 0.0
    q = json.loads(req(f"/audio_query?text={urllib.parse.quote(text)}&speaker={sid}", data=b"", method="POST"))
    q.update(speedScale=0.92, intonationScale=inton, tempoDynamicsScale=0.85, pitchScale=pit, outputSamplingRate=24000)
    w = req(f"/synthesis?speaker={sid}", data=json.dumps(q).encode(), method="POST")
    with wave.open(io.BytesIO(w)) as wf:
        x = np.frombuffer(wf.readframes(wf.getnframes()), "<i2").astype(np.float32) / 32768
    p = f0(x, 24000)
    print(f"{name:28s} 中央値 {np.median(p):5.0f}Hz  最高(上位5%) {np.percentile(p,95):5.0f}Hz  跳ね上がり {np.percentile(p,95)/np.median(p):4.2f}倍", flush=True)
    with wave.open(f"out/{name}.wav", "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(24000); wf.writeframes((x * 32767).astype("<i2").tobytes())
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", f"out/{name}.wav", "-b:a", "160k", f"out/{name}.mp3"]); os.remove(f"out/{name}.wav")
