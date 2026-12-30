#!/usr/bin/env python3
"""英語の声の聞き比べ見本を作る（2026-12-30）。
  無料で使える英語の読み上げ（Kokoro・Chatterbox）で s008 の冒頭7行を読ませ、
  本編と同じ曲を薄く敷いた mp3 を声ごとに作る。出力は out/ に。
  python3 tools/en_voice_sample.py kokoro|chatterbox"""
import json, os, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SR = 24000
engine = sys.argv[1]
lines = json.load(open("story/en/s008.json", encoding="utf-8"))["lines"][:7]
os.makedirs("out", exist_ok=True)

# 声の仕上げ（落ち着いた語り向け：低域を少し足し、耳に刺さる高域を抑え、音量をそろえる）
CHAIN = ("highpass=f=60,equalizer=f=120:t=q:w=1:g=2,equalizer=f=4500:t=q:w=1.5:g=-2,"
         "deesser=i=0.5,acompressor=threshold=-20dB:ratio=2.5:attack=10:release=200:makeup=2,alimiter=limit=0.9")


def ff(x, af, sr=SR):
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", "-af", af,
                        "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"], input=x.astype(np.float32).tobytes(), capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32)


def music(dur):
    fn = "music/full/sb_reverie.mp3"
    x = np.frombuffer(subprocess.check_output(["ffmpeg", "-loglevel", "error", "-i", fn, "-t", f"{dur:.2f}", "-ac", "1",
                                               "-ar", str(SR), "-f", "f32le", "-"]), np.float32)
    x = np.pad(x, (0, max(0, int(dur * SR) - len(x))))[: int(dur * SR)]
    return x / (np.abs(x).max() + 1e-9)


def mix(parts, name):
    gap = np.zeros(int(0.9 * SR), np.float32)
    v = np.concatenate(sum([[ff(p, CHAIN), gap] for p in parts], [np.zeros(int(1.2 * SR), np.float32)]))
    m = music(len(v) / SR + 0.1)[: len(v)] * 0.10
    y = v * 0.9 + m
    y = ff(y, "loudnorm=I=-16:TP=-1.5:LRA=11")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-b:a", "160k",
                    f"out/{name}.mp3"], input=y.tobytes(), check=True)
    print("作成", name, f"{len(y) / SR:.1f}秒", flush=True)


if engine == "kokoro":
    from kokoro import KPipeline
    for lang, voices in (("a", ["am_michael", "am_onyx", "am_fenrir", "am_eric"]), ("b", ["bm_george", "bm_lewis", "bm_daniel", "bm_fable"])):
        pipe = KPipeline(lang_code=lang)
        for v in voices:
            for speed in (0.9,):
                parts = []
                for t in lines:
                    a = np.concatenate([np.asarray(r.audio, np.float32) for r in pipe(t, voice=v, speed=speed)])
                    parts.append(a)
                mix(parts, f"kokoro_{v}")
elif engine == "kokoro_ja":                   # 英語の声（オニキスなど）に日本語を話させる（2026-12-30）
    from kokoro import KPipeline
    ja = [l.get("voice") or l["say"] for l in json.load(open("story/s008_film.json", encoding="utf-8"))["lines"][:7]]
    pipe = KPipeline(lang_code="j")
    for v, sp in (("am_onyx", 0.9), ("am_onyx", 0.8), ("bm_fable", 0.9), ("jm_kumo", 0.9)):
        parts = [np.concatenate([np.asarray(r.audio, np.float32) for r in pipe(t, voice=v, speed=sp)]) for t in ja]
        mix(parts, f"ja_{v}_{sp}")
elif engine == "chatterbox":
    import torch
    from chatterbox.tts import ChatterboxTTS
    m = ChatterboxTTS.from_pretrained(device="cpu")
    for ex, cfg in ((0.35, 0.5), (0.6, 0.35)):
        parts = []
        for t in lines:
            w = m.generate(t, exaggeration=ex, cfg_weight=cfg)
            a = w.squeeze().cpu().numpy().astype(np.float32)
            parts.append(ff(a, "anull", sr=m.sr))
        mix(parts, f"chatterbox_ex{ex}")
