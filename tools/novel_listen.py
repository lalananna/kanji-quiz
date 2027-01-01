#!/usr/bin/env python3
"""サウンドノベル：できた動画の声を聞き起こして、台本とずれている所を洗い出す（2027-01-02）"""
import difflib, json, subprocess, sys
import numpy as np
from faster_whisper import WhisperModel
video, epf = sys.argv[1], sys.argv[2]
ep = json.load(open(epf, encoding="utf-8"))
pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
a = np.frombuffer(pcm, np.float32)
m = WhisperModel("medium", device="cpu", compute_type="int8")
segs, _ = m.transcribe(a, language="ja", beam_size=5, vad_filter=True,
                       initial_prompt="汐見荘。宿帳。美咲。連絡船。黒電話。")
heard = [(s.start, s.end, s.text) for s in segs]
for s in heard:
    print(f"{s[0]:6.1f} {s[2]}", flush=True)
norm = lambda t: "".join(ch for ch in t if ch not in "、。…？！「」 　,.?!")
script = norm("".join(l["text"] for l in ep["lines"]))
got = norm("".join(h[2] for h in heard))
sm = difflib.SequenceMatcher(None, script, got, autojunk=False)
print("\n一致率", round(sm.ratio() * 100, 1), "%")
print("\nずれている所（台本 → 聞こえた音）")
for op, a1, a2, b1, b2 in sm.get_opcodes():
    if op != "equal":
        print(f"  {script[max(0,a1-6):a1]}［{script[a1:a2]} → {got[b1:b2]}］{script[a2:a2+6]}")
