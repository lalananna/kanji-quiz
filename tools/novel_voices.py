#!/usr/bin/env python3
"""サウンドノベル：声の聞き比べ（2027-01-02）。同じセリフを候補の声で読ませる。雑音取りも入れる"""
import io, json, os, subprocess, sys, urllib.parse, urllib.request, wave
import numpy as np
AIVIS = "http://127.0.0.1:10101"; SR = 48000
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
def _req(p, data=None, method="GET"):
    r = urllib.request.Request(AIVIS + p, data=data, method=method, headers={"Content-Type": "application/json"} if data else {})
    return urllib.request.urlopen(r, timeout=900).read()
SPK = json.loads(_req("/speakers"))
def sid(m, s):
    for x in SPK:
        if x["name"] == m:
            return next((y["id"] for y in x["styles"] if y["name"] == s), x["styles"][0]["id"])
    return None
CLEAN = ("afftdn=nr=18:nf=-50:tn=1,lowpass=f=7500,highpass=f=70,deesser=i=0.6,"
         "acompressor=threshold=-22dB:ratio=2.5:attack=10:release=200:makeup=2,alimiter=limit=0.95")
def tts(t, m, s, speed):
    i = sid(m, s)
    q = json.loads(_req(f"/audio_query?text={urllib.parse.quote(t)}&speaker={i}", data=b"", method="POST"))
    q.update(speedScale=speed, intonationScale=1.0, prePhonemeLength=0.05, postPhonemeLength=0.1, outputSamplingRate=44100)
    w = _req(f"/synthesis?speaker={i}", data=json.dumps(q).encode(), method="POST")
    with wave.open(io.BytesIO(w)) as wf:
        sr = wf.getframerate(); x = np.frombuffer(wf.readframes(wf.getnframes()), "<i2").astype(np.float32) / 32768
    return x, sr
MALE = ["台風が来ると分かっていたら、あの島には渡らなかった。", "最後の連絡船が出たのは夕方の五時。僕が乗ったのが、その日の最終便になった。",
        "……いらっしゃい。今夜はもう船は出ませんよ。"]
FEMALE = ["あなたも、最後の船で来たんですか？", "実は昨日からおかしいんです。この宿のお客さんは、私ひとりのはずなのに。"]
cands = [("阿井田 茂", "Calm", MALE), ("阿井田 茂", "Heavy", MALE), ("阿井田 茂", "Mid", MALE), ("natto-z", "ノーマル", MALE),
         ("kokuren_3rd", "ノーマル", MALE), ("fumifumi", "ノーマル", MALE), ("にせ", "ノーマル", MALE),
         ("まお", "おちつき", FEMALE), ("まお", "せつなめ", FEMALE), ("コハク", "せつなめ", FEMALE), ("コハク", "ノーマル", FEMALE), ("Anneli", "落ち着き", FEMALE)]
for m, s, texts in cands:
    if sid(m, s) is None:
        print("ない", m); continue
    parts = []
    for t in texts:
        x, sr = tts(t, m, s, 0.95)
        parts.append(x); parts.append(np.zeros(int(sr * 0.8), np.float32))
    x = np.concatenate(parts)
    fn = os.path.join(out, f"{m}_{s}.mp3".replace(" ", ""))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", "-af", CLEAN + ",loudnorm=I=-16",
                    "-ar", "44100", "-b:a", "160k", fn], input=x.tobytes(), check=True)
    print("作成", fn, flush=True)
