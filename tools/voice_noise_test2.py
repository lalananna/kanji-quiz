#!/usr/bin/env python3
"""声の「ザー」（話している最中の息のような雑音）を調べる 2026-12-29
同じ文を、いくつかの処理で作り、雑音の量（声の倍音の間の雑音）とスペクトログラムを出す。"""
import json, os, sys, subprocess, urllib.parse
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import make_story_film as M
OUT = "out"; os.makedirs(OUT, exist_ok=True)
TXT = ["オタは、コンゴの深い森で生まれた。森のたみと呼ばれる、体の小さな人たちの1人だったんだ。",
       "でもある日、サル舎の檻に入れられた。見物人は大勢やってきた。"]
SR = M.SR

def noise_db(x):
    """声のある所で、3〜10kHz の『倍音の谷』の強さ（低いほど雑音が少ない）と、話している時の 3-10k 全体"""
    N = 2048; fr = np.fft.rfftfreq(N, 1 / SR)
    S = np.array([np.abs(np.fft.rfft(x[i:i + N] * np.hanning(N))) ** 2 for i in range(0, len(x) - N, 512)])
    e = 10 * np.log10(S.sum(1) + 1e-12); v = e > e.max() - 25
    band = S[v][:, (fr >= 3000) & (fr < 10000)]
    valley = 10 * np.log10(np.percentile(band, 20, axis=1).mean() + 1e-15)
    total = 10 * np.log10(band.mean() + 1e-15)
    low = 10 * np.log10(S[v][:, (fr >= 200) & (fr < 1000)].mean() + 1e-15)
    return f"谷(3-10k) {valley - low:6.1f}dB  帯域(3-10k) {total - low:6.1f}dB  （200-1kHz 比）"

def spec_png(x, fn):
    N, H = 2048, 256
    S = np.array([np.abs(np.fft.rfft(x[i:i + N] * np.hanning(N))) for i in range(0, min(len(x), SR * 8) - N, H)]).T
    D = 20 * np.log10(S + 1e-9); D = np.clip((D - (D.max() - 90)) / 90, 0, 1)
    Image.fromarray((np.flipud(D) * 255).astype(np.uint8)).resize((900, 450)).save(fn)

def dfn(x):
    from df.enhance import enhance, init_df
    import torch
    if not hasattr(dfn, "m"):
        dfn.m = init_df()
    model, st, _ = dfn.m
    y = M.ff_filter(x, f"aresample={st.sr()}") if st.sr() != SR else x
    e = enhance(model, st, torch.from_numpy(y[None].astype(np.float32))).numpy()[0]
    return e

styles = {}
for s in json.loads(M._req("/speakers")):
    if s["name"] == M.VOICE[0]:
        styles = {x["name"]: x["id"] for x in s["styles"]}
print("スタイル", styles, flush=True)
res = []
for ti, t in enumerate(TXT):
    for sname, sid in [(M.VOICE[1], styles[M.VOICE[1]])]:
        raw = M.tts(t, sid)
        variants = {"raw": raw, "now": M.ff_filter(raw, M.FILM_VOICE)}
        if sname == M.VOICE[1]:
            ss = M.denoise_ss(raw)
            variants["ss"] = ss
            variants["ss_now"] = M.ff_filter(ss, M.FILM_VOICE.replace("afftdn=nr=18:nf=-50:tn=1,", ""))
            variants["ss3_now"] = M.ff_filter(M.denoise_ss(raw, over=3.0, floor_db=-32), M.FILM_VOICE.replace("afftdn=nr=18:nf=-50:tn=1,", ""))
            variants["nr40"] = M.ff_filter(raw, M.FILM_VOICE.replace("nr=18:nf=-50", "nr=40:nf=-60"))
            variants["lp7k"] = M.ff_filter(raw, M.FILM_VOICE.replace("11000", "7000"))
        for k, x in variants.items():
            name = f"t{ti}_{sname}_{k}"
            M.write_wav(f"{OUT}/{name}.wav", x)
            spec_png(x, f"{OUT}/{name}.png")
            line = f"{name:28s} {noise_db(x)}"
            print(line, flush=True); res.append(line)
open(f"{OUT}/result.txt", "w").write("\n".join(res))
