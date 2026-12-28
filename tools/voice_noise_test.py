#!/usr/bin/env python3
"""声の「ザー」というノイズの原因を探す：処理の各段階で高い音域（ノイズ）の量を測る"""
import io, json, os, subprocess, sys, urllib.parse, urllib.request, wave
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import make_story_film as M
U = "http://127.0.0.1:10101"
def req(p, data=None):
    r = urllib.request.Request(U + p, data=data, method="POST" if data is not None else "GET", headers={"Content-Type": "application/json"} if data else {})
    return urllib.request.urlopen(r, timeout=600).read()
sid = M.speaker_id()
TXT = ["1985年3月。イランとイラクの戦争が首都テヘランの空にまで迫ってたんだ。", "空港には、帰る手段をなくした日本人が取り残されていたんだ。"]
f = np.fft.rfftfreq(4096, 1 / 48000)
def stats(x, sr=48000):
    if sr != 48000:
        x = np.interp(np.linspace(0, len(x) - 1, int(len(x) * 48000 / sr)), np.arange(len(x)), x)
    fr = np.fft.rfftfreq(4096, 1 / 48000)
    S = np.array([np.abs(np.fft.rfft(x[i:i + 4096] * np.hanning(4096))) ** 2 for i in range(0, len(x) - 4096, 2048)])
    e = 10 * np.log10(S.sum(1) + 1e-12)
    speech = e > e.max() - 30                       # 話している所
    quiet = (e < e.max() - 45) & (e > e.max() - 90)  # 語の間の静かな所
    b = lambda m, a, c: 10 * np.log10(S[m][:, (fr >= a) & (fr < c)].mean() + 1e-15) if m.any() else float("nan")
    return f"話し中 low {b(speech,100,1000):6.1f} 6-12k {b(speech,6000,12000):6.1f} 12-20k {b(speech,12000,20000):6.1f} | 間 全体 {b(quiet,100,20000):6.1f} 12-20k {b(quiet,12000,20000):6.1f}"
os.makedirs("out", exist_ok=True)
for ti, text in enumerate(TXT):
    q = json.loads(req(f"/audio_query?text={urllib.parse.quote(text)}&speaker={sid}", b""))
    for osr in (48000, 44100):
        q2 = dict(q, speedScale=0.92, intonationScale=0.7, tempoDynamicsScale=0.85, pitchScale=0.0, outputSamplingRate=osr)
        w = req(f"/synthesis?speaker={sid}", json.dumps(q2).encode())
        with wave.open(io.BytesIO(w)) as wf:
            sr = wf.getframerate(); ch = wf.getnchannels()
            x = np.frombuffer(wf.readframes(wf.getnframes()), "<i2").astype(np.float32) / 32768
        print(f"[{ti}] エンジン出力 要求{osr} → 実際 {sr}Hz {ch}ch  {stats(x, sr)}", flush=True)
        open(f"out/raw_{ti}_{osr}.wav", "wb").write(w)
    a = M.tts(text, sid)
    print(f"[{ti}] tts()後（切り詰め・正規化）      {stats(a)}", flush=True)
    OLD = ("highpass=f=65,equalizer=f=120:t=q:w=0.8:g=3,equalizer=f=320:t=q:w=1.2:g=-3,equalizer=f=4200:t=q:w=1.5:g=2,"
           "deesser=i=0.5:m=0.5:f=0.55,acompressor=threshold=-24dB:ratio=3:attack=8:release=200:makeup=3,asoftclip=type=tanh:param=0.9")
    steps = {"新しい加工": M.FILM_VOICE, "前の加工": OLD,
             "ノイズ除去だけ": "afftdn=nr=18:nf=-50:tn=1"}
    for k, af in steps.items():
        pad = np.zeros(int(48000 * 0.6), np.float32)
        y = M.ff_filter(np.concatenate([pad, a, pad, a, pad]), af)
        print(f"[{ti}] 処理 {k:14s}            {stats(y)}", flush=True)
        if ti == 0:
            M.write_wav(f"out/proc_{k}.wav", y)
# 完成と同じ AAC にしたとき
M.write_wav("out/v.wav", M.ff_filter(M.tts(TXT[0], sid), M.FILM_VOICE))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "out/v.wav", "-c:a", "aac", "-b:a", "256k", "out/v.m4a"])
y = np.frombuffer(subprocess.check_output(["ffmpeg", "-v", "error", "-i", "out/v.m4a", "-ac", "1", "-ar", "48000", "-f", "f32le", "-"]), np.float32)
print("AAC 後                               ", stats(y))
for fn in os.listdir("out"):
    if fn.endswith(".wav"):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"out/{fn}", "-b:a", "192k", f"out/{fn[:-4]}.mp3"]); os.remove(f"out/{fn}")
