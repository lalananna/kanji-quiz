#!/usr/bin/env python3
"""世界の泣ける実話：横長の本編（1920x1080）を作る。
台本は story/sNNN_long.json（lines の各行に say / shots / sources、章の頭の行に chapter）。
縦のショート（make_edo3.py）と違い、落ち着いて見られる作り：
  ・ゆっくり寄る絵＋カットの切り替えはふわっと重ねる（0.5秒）
  ・章の頭で章タイトルを出す（説明欄にもチャプターを書く）
  ・字幕は下に1〜2行、効果音なし、感動系BGM
使い方: python3 make_story_long.py story/s001_long.json out/long.mp4
"""
import json
import os
import subprocess
import sys
import tempfile
import wave

import cv2
import numpy as np
from PIL import Image, ImageDraw

import make_edo3 as E
import make_video_puyomi as V

ROOT = os.path.dirname(os.path.abspath(__file__))
W, H, FPS, SR = 1920, 1080, 30, V.SR
F, MARU_K, MARU_B, SERIF = V.F, V.MARU_K, V.MARU_B, V.SERIF
V.SPEED_MUL = 1.0          # 本編は少しゆっくり語る
XF = 0.5                   # カットを重ねる秒数
GAP = 0.35                 # 文と文のあいだ
CH_GAP = 0.9               # 章の頭の前の間
_YS, _XS = np.mgrid[0:H, 0:W].astype(np.float32)


def load(path):
    im = cv2.cvtColor(cv2.imread(os.path.join(ROOT, path)), cv2.COLOR_BGR2RGB)
    im = E.grade(im)
    dpp = os.path.join(ROOT, path[:-4] + "_depth.png")
    dp = cv2.imread(dpp, cv2.IMREAD_GRAYSCALE) if os.path.exists(dpp) else np.full(im.shape[:2], 128, np.uint8)
    s = max(W / im.shape[1], H / im.shape[0]) * 1.08
    size = (int(im.shape[1] * s), int(im.shape[0] * s))
    im = cv2.resize(im, size, interpolation=cv2.INTER_LANCZOS4)
    dp = cv2.GaussianBlur(cv2.resize(dp, size).astype(np.float32) / 255.0, (0, 0), 9)
    return im, dp


def shot_frame(im, dp, t, dur, k):
    """ゆっくり寄る（手前ほど大きく動く）＋左右に少し流す。勢いの寄せ（punch）はなし"""
    ih, iw = dp.shape
    cx, cy = iw / 2, ih / 2
    X = _XS + (iw - W) / 2
    Y = _YS + (ih - H) / 2
    d = cv2.remap(dp, X, Y, cv2.INTER_LINEAR)
    r = min(1.0, t / max(dur, 0.5))
    z = 1 + 0.06 * r * (0.5 + 0.7 * d)
    side = (1 if k % 2 == 0 else -1) * 30 * r
    mx = cx + (X - cx) / z - side * (0.2 + d)
    my = cy + (Y - cy) / z
    return cv2.remap(im, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def text_layer(ep, line, sub, ch_k):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    # 下：字幕の帯（読みやすいよう半透明の黒）
    if sub:
        sf = F(MARU_K, 54)
        rows = E.balance(d, sub, sf, 1640)
        y0 = H - 70 - len(rows) * 76
        d.rectangle([0, y0 - 26, W, H], fill=(0, 0, 0, 120))
        for i, ln in enumerate(rows):
            w = d.textlength(ln, font=sf)
            E.stroke_text(d, ((W - w) / 2, y0 + i * 76), ln, sf, (255, 255, 255), sw=7)
    # 左上：シリーズ名（小さく）
    lab = f" {ep['series']} "
    lf = F(MARU_K, 30)
    lw = d.textlength(lab, font=lf)
    d.rounded_rectangle([30, 28, 30 + lw + 16, 78], radius=12, fill=(150, 25, 35, 220))
    d.text((38, 34), lab, font=lf, fill=(255, 255, 255))
    d.text((W - 430, 36), "※映像はAIによる再現イメージです", font=F(MARU_B, 24), fill=(255, 255, 255, 210),
           stroke_width=3, stroke_fill=(0, 0, 0, 160))
    # 章タイトル（ふわっと出て消える）
    if line.get("chapter") and ch_k > 0:
        a = int(255 * ch_k)
        num, _, name = line["chapter"].partition("　")
        f1, f2 = F(SERIF, 52), F(SERIF, 104)
        w1, w2 = d.textlength(num, font=f1), d.textlength(name, font=f2)
        cy = 380
        d.rectangle([0, cy - 40, W, cy + 210], fill=(0, 0, 0, int(140 * ch_k)))
        d.text(((W - w1) / 2, cy - 14), num, font=f1, fill=(255, 214, 120, a))
        d.text(((W - w2) / 2, cy + 56), name, font=f2, fill=(255, 255, 255, a), stroke_width=4, stroke_fill=(0, 0, 0, a))
    return lay


def build(ep_path, out):
    ep = json.load(open(ep_path, encoding="utf-8"))
    lines = ep["lines"]
    # 声と時間割り
    t, voice, plan = 0.6, [], []
    for li, ln in enumerate(lines):
        if ln.get("chapter") and li > 0:
            t += CH_GAP
        a = V.tts(ln.get("voice") or ln["say"], ln.get("style", "normal"))
        st = t + (1.4 if ln.get("chapter") else 0)        # 章タイトルを先に少し見せてから語る
        voice.append((st, a))
        end = st + len(a) / SR + (GAP if li < len(lines) - 1 else 3.5)
        ln["_t"] = (t, end)
        ln["_v"] = (st, st + len(a) / SR)
        k = len(ln["shots"])
        for si, sh in enumerate(ln["shots"]):
            plan.append({"shot": sh, "t0": t + (end - t) * si / k, "t1": t + (end - t) * (si + 1) / k, "line": li})
        t = end
    # 章のあいだの空白も前のカットでうめる
    for i in range(len(plan) - 1):
        plan[i]["t1"] = plan[i + 1]["t0"]
    plan[0]["t0"] = 0.0
    total = t
    n = int(SR * total)
    mix = np.zeros(n + SR * 2, np.float32)
    for st, a in voice:
        i = int(st * SR)
        mix[i:i + len(a)] += a
    mix[:n] += E.bgm_emotional(total)[:n] * 0.6
    peak = np.max(np.abs(mix[:n])) or 1
    mix = mix[:n] / max(1.0, peak / 0.95)
    tmp = tempfile.mkdtemp()
    wav = os.path.join(tmp, "a.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype("<i2").tobytes())
    imgs = {}
    for p in plan:
        if p["shot"] not in imgs:
            imgs[p["shot"]] = load(f"{ep['ai_dir']}/{ep.get('pick', {}).get(p['shot'], p['shot'] + '_0')}.jpg")
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a",
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                             "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
                             out[:-4] + ".tmp.mp4"], stdin=subprocess.PIPE)
    lay_cache = {}
    nf = int(total * FPS)
    for fi in range(nf):
        tt = fi / FPS
        k = next((i for i, q in enumerate(plan) if q["t0"] <= tt < q["t1"]), len(plan) - 1)
        p = plan[k]
        frame = shot_frame(*imgs[p["shot"]], tt - p["t0"] + XF, p["t1"] - p["t0"] + XF, k)
        # 次のカットへふわっと重ねる
        if k + 1 < len(plan) and tt > p["t1"] - XF:
            q = plan[k + 1]
            a = (tt - (p["t1"] - XF)) / XF
            nxt = shot_frame(*imgs[q["shot"]], tt - (q["t0"] - XF), q["t1"] - q["t0"] + XF, k + 1)
            frame = cv2.addWeighted(frame, 1 - a, nxt, a, 0)
        if tt < 0.6:                                         # 黒からフェードイン
            frame = (frame * (tt / 0.6)).astype(np.uint8)
        if tt > total - 2.0:                                 # 終わりは黒へ
            frame = (frame * max(0.0, (total - tt) / 2.0)).astype(np.uint8)
        li = p["line"]
        ln = lines[li]
        # 字幕はその行を語っているあいだ（＋少し）だけ
        sub = ln["say"] if ln["_v"][0] - 0.1 <= tt <= ln["_v"][1] + GAP else ""
        ch_k = 0.0
        if ln.get("chapter"):
            u = tt - ln["_t"][0]
            ch_k = max(0.0, min(1.0, u / 0.4, (3.4 - u) / 0.5))
        key = (li, bool(sub), round(ch_k, 1))
        if key not in lay_cache:
            lay_cache[key] = text_layer(ep, ln, sub, ch_k)
        im = Image.fromarray(frame)
        lay = lay_cache[key]
        im.paste(lay, (0, 0), lay)
        proc.stdin.write(im.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    os.replace(out[:-4] + ".tmp.mp4", out)
    # 説明欄（チャプター・参考資料）
    def ts(s):
        s = int(s)
        return f"{s // 60}:{s % 60:02d}"
    chap = ["0:00 はじめに"] + [f"{ts(ln['_t'][0])} {ln['chapter'].replace('　', ' ')}" for ln in lines if ln.get("chapter")]
    used = []
    for ln in lines:
        for s in ln.get("sources", []):
            if s not in used:
                used.append(s)
    src = "\n".join(f"・{ep['sources'][s]['name']}\n　{ep['sources'][s]['url']}" for s in used)
    desc = (f"{ep['title']}\n{ep['tagline']}\n\n【チャプター】\n" + "\n".join(chap) +
            f"\n\n【参考にした資料】\n{src}\n\n※映像はAIで作った再現イメージです（実際の写真・記録映像ではありません）。"
            f"人物の姿は実在の人物を描いたものではありません。\n\n{ep['hashtags']}\n\n{V.credit()}")
    meta = {"title": f"{ep['title']}【{ep['series']}】", "description": desc, "duration": total, "chapters": chap}
    json.dump(meta, open(out[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return meta


if __name__ == "__main__":
    print(json.dumps(build(sys.argv[1], sys.argv[2]), ensure_ascii=False, indent=1))
