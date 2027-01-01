#!/usr/bin/env python3
"""アクセント直し前／直し後の聞き比べ（2027-01-02）"""
import json, os, subprocess, sys
import numpy as np
sys.argv = [sys.argv[0], sys.argv[1], "/tmp", "/tmp/ab_out"]
exec(open("tools/sound_novel.py", encoding="utf-8").read().split("# ───────── 音（合成） ─────────")[0])
os.makedirs("/tmp/ab", exist_ok=True)
pick = [0, 1, 2, 12, 13, 9, 17, 19, 23]
cast2 = {"語り": {"model": "阿井田 茂", "style": "Calm", "speed": 0.9}, "僕": {"model": "阿井田 茂", "style": "Calm", "speed": 0.92},
         "主人": {"model": "阿井田 茂", "style": "Heavy", "speed": 0.86}, "美咲": {"model": "まお", "style": "おちつき", "speed": 0.92}}
for tag, use in (("直す前", False), ("直した後", True)):
    parts = []
    for i in pick:
        ln = ep["lines"][i]
        a = tts(ln["text"], cast2[ln["who"]], ln.get("kana") if use else None)
        parts += [a, np.zeros(int(SR * 0.7), np.float32)]
    x = np.concatenate(parts)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", "loudnorm=I=-16",
                    "-b:a", "160k", f"/tmp/ab/アクセント_{tag}.mp3"], input=x.tobytes(), check=True)
    print("作成", tag, flush=True)
