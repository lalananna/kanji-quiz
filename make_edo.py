"""「江戸の常識」縦ショート（1080x1920）を作る。

  python3 make_edo.py edo/ep001.json out.mp4
    → out.mp4 と out.json（YouTube 用のタイトル・概要欄＝出典つき）

画面：上＝シリーズ名と見出し／中＝浮世絵（パブリックドメイン）をゆっくり動かす／下＝要点の大字幕と、
ナレーションの字幕。いちばん下の 220px はショートのボタンに隠れるので何も置かない。
品質のきまり（tools/edo_check.py で検査）：事実を言う場面は出典2つ以上、絵は全部 credits.json に出典あり。
"""
import json
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import make_video_puyomi as V

ROOT = os.path.dirname(os.path.abspath(__file__))
W, H, FPS, SR = 1080, 1920, 30, V.SR
F, MARU_K, MARU_B, SERIF = V.F, V.MARU_K, V.MARU_B, V.SERIF
INK = (38, 34, 52)          # 墨
AI = (30, 48, 88)           # 藍
SHU = (196, 58, 40)         # 朱
WASHI = (240, 232, 214)
PANEL = (40, 420, 1040, 1380)   # 絵を置く枠


def washi():
    rng = np.random.default_rng(3)
    a = np.full((H, W, 3), WASHI, np.float32)
    a += rng.normal(0, 4, (H, W, 1))
    fib = Image.fromarray(rng.integers(0, 255, (H // 4, W // 4), np.uint8)).resize((W, H)).filter(ImageFilter.GaussianBlur(6))
    a += (np.asarray(fib, np.float32)[..., None] - 128) * 0.05
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 120], fill=AI)
    return im


def text_c(d, y, s, f, fill, stroke=0, sfill=None):
    d.text(((W - d.textlength(s, font=f)) / 2, y), s, font=f, fill=fill, stroke_width=stroke, stroke_fill=sfill)


def fit(d, s, path, size, maxw):
    f = F(path, size)
    while d.textlength(s, font=f) > maxw and size > 30:
        size -= 4
        f = F(path, size)
    return f


def wrap(d, s, f, maxw):
    out, cur = [], ""
    for ch in s:
        if d.textlength(cur + ch, font=f) > maxw and cur:
            if ch in "、。！？」）":
                cur += ch
                continue
            out.append(cur)
            cur = ch
        else:
            cur += ch
    return out + ([cur] if cur else [])


def base(ep):
    im = washi()
    d = ImageDraw.Draw(im)
    f = F(SERIF, 54)
    label = f"江戸の常識　其の{ep['no']}"
    text_c(d, 30, label, f, (245, 236, 215))
    # 見出し（ずっと出しておく）
    hf = F(SERIF, 92)
    for i, ln in enumerate(ep["hook"]):
        f2 = fit(d, ln, SERIF, 92, 1000)
        text_c(d, 150 + i * 118, ln, f2, INK if i == 0 else SHU)
    # 枠の影
    x1, y1, x2, y2 = PANEL
    sh = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sh).rectangle([x1 + 10, y1 + 14, x2 + 10, y2 + 14], fill=110)
    im.paste((60, 50, 40), (0, 0), sh.filter(ImageFilter.GaussianBlur(14)))
    return im


def kenburns(src, move, p):
    """枠の大きさに合わせて切り出す。p=0→1 で動く"""
    pw, ph = PANEL[2] - PANEL[0], PANEL[3] - PANEL[1]
    iw, ih = src.size
    s0 = max(pw / iw, ph / ih)
    z = {"in": 1.0 + 0.12 * p, "out": 1.12 - 0.12 * p}.get(move, 1.06)
    s = s0 * z
    cw, ch = pw / s, ph / s
    ex, ey = max(0.0, iw - cw), max(0.0, ih - ch)
    fx, fy = 0.5, 0.5
    if move == "pan":
        fx = 0.1 + 0.8 * p
    elif move == "up":
        fy = 0.85 - 0.7 * p
    elif move == "down":
        fy = 0.15 + 0.7 * p
    box = (ex * fx, ey * fy, ex * fx + cw, ey * fy + ch)
    return src.resize((pw, ph), Image.LANCZOS, box=box)


def bgm(sec):
    """オリジナルの和風BGM（ペンタトニックのつま弾き＋低い持続音）。小さく流す"""
    t = np.arange(int(SR * sec)) / SR
    out = 0.025 * np.sin(2 * np.pi * 73.4 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.1 * t))
    notes = [293.7, 329.6, 440.0, 493.9, 587.3, 659.3, 440.0, 392.0]
    rng = np.random.default_rng(5)
    step = 0.6
    for k in range(int(sec / step)):
        if rng.random() < 0.35:
            continue
        f0 = notes[rng.integers(len(notes))]
        st = int(k * step * SR)
        n = min(int(SR * 1.4), len(t) - st)
        tt = np.arange(n) / SR
        y = (np.sin(2 * np.pi * f0 * tt) + 0.4 * np.sin(2 * np.pi * 2 * f0 * tt)) * np.exp(-tt * 3.2)
        out[st:st + n] += 0.05 * y
    return out.astype(np.float32)


def build(ep_path, out):
    ep = json.load(open(ep_path, encoding="utf-8"))
    credits = json.load(open(os.path.join(ROOT, "edo", "img", "credits.json"), encoding="utf-8"))
    bg0 = base(ep)
    # 声（文ごと）
    scenes = []
    for sc in ep["scenes"]:
        voices = sc.get("voice") or sc["say"]
        parts = []
        for s, v in zip(sc["say"], voices):
            a = V.tts(v)
            parts.append((s, a))
        scenes.append((sc, parts))
    # 音と時間割
    audio, timeline = [], []   # timeline: (開始, 終わり, 場面, 字幕)
    t = 0.0
    for sc, parts in scenes:
        t_sc = t
        for s, a in parts:
            audio.append((t, a))
            timeline.append((t, t + len(a) / SR, sc, s))
            t += len(a) / SR + 0.15
        t += 0.2
        sc["_t"] = (t_sc, t)
    total = t + 0.4
    mix = np.zeros(int(SR * total) + SR, np.float32)
    for st, a in audio:
        i = int(st * SR)
        mix[i:i + len(a)] += a
    mix[:int(SR * total)] += bgm(total)[:int(SR * total)]
    tmp = tempfile.mkdtemp()
    wav = os.path.join(tmp, "a.wav")
    pcm = (np.clip(mix[:int(SR * total)], -1, 1) * 32767).astype("<i2")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    imgs = {k: Image.open(os.path.join(ROOT, "edo", "img", k + ".jpg")).convert("RGB") for k in credits}
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a",
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                             "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart",
                             out[:-4] + ".tmp.mp4"], stdin=subprocess.PIPE)
    capf = F(MARU_K, 96)
    subf = F(MARU_B, 46)
    credf = F(MARU_B, 26)
    n = int(total * FPS)
    cache = {}
    for fi in range(n):
        tt = fi / FPS
        sc = next((s for s, _ in scenes if s["_t"][0] <= tt < s["_t"][1]), scenes[-1][0])
        t0, t1 = sc["_t"]
        p = min(1, max(0, (tt - t0) / max(0.1, t1 - t0)))
        key = (id(sc), tt >= t0 + 0.25)
        frame = bg0.copy()
        # 絵（場面の切り替わりは 0.25 秒で前の場面から溶ける）
        pic = kenburns(imgs[sc["img"]], sc.get("move", "in"), p)
        idx = [s for s, _ in scenes].index(sc)
        if idx > 0 and tt - t0 < 0.25:
            prev = scenes[idx - 1][0]
            pp = kenburns(imgs[prev["img"]], prev.get("move", "in"), 1.0)
            pic = Image.blend(pp, pic, (tt - t0) / 0.25)
        frame.paste(pic, PANEL[:2])
        d = ImageDraw.Draw(frame)
        d.rectangle(PANEL, outline=INK, width=6)
        # 出典（絵の下・右寄せ）
        cr = "図：" + credits[sc["img"]]["ja"]
        d.text((PANEL[2] - d.textlength(cr, font=credf), PANEL[3] + 10), cr, font=credf, fill=(110, 95, 80))
        # 要点の大字幕（場面の頭で少し跳ねて出る）
        cap = sc["caption"]
        cf = fit(d, cap, MARU_K, 96, 1000)
        pop = min(1, (tt - t0) / 0.18)
        y = 1440 - int((1 - pop) * 30)
        text_c(d, y, cap, cf, SHU if sc.get("end") else INK, stroke=8, sfill=(255, 250, 240))
        # ナレーション字幕
        cur = next((s for a, b, scx, s in timeline if a <= tt < b + 0.18), None)
        if cur:
            for i, ln in enumerate(wrap(d, cur, subf, 980)[:2]):
                text_c(d, 1580 + i * 60, ln, subf, (60, 52, 70))
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    os.replace(out[:-4] + ".tmp.mp4", out)
    # 概要欄（出典つき）
    used = []
    for sc, _ in scenes:
        for s in sc.get("sources", []):
            if s not in used:
                used.append(s)
    src_lines = "\n".join(f"・{ep['sources'][s]['name']}\n　{ep['sources'][s]['url']}" for s in used)
    img_lines = "\n".join(sorted({f"・{credits[sc['img']]['ja']}（{credits[sc['img']]['license']}、Wikimedia Commons）"
                                  for sc, _ in scenes}))
    desc = (f"{ep['title']}\n江戸の常識は、今の非常識。江戸の暮らしを1話1分で。\n次回：{ep['next']}\n\n"
            f"【参考にした資料】\n{src_lines}\n\n【絵】\n{img_lines}\n\n"
            f"#江戸時代 #歴史 #雑学 #江戸の常識\n\n{V.credit()}")
    meta = {"title": f"{ep['title']}【江戸の常識 #{ep['no']}】", "description": desc, "duration": total}
    json.dump(meta, open(out[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return meta


if __name__ == "__main__":
    m = build(sys.argv[1], sys.argv[2])
    print(json.dumps(m, ensure_ascii=False, indent=1))
