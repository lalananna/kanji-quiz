"""「江戸の常識」縦ショート（AI画像版）。1080x1920・全面の絵を、奥行きデータで立体的に動かす。

  python3 make_edo2.py edo/ep001.json out.mp4
台本の各場面に "ai": "edo/ai/ep001/s1_toro_bucket_0.jpg"（同じ名前の _depth.png も必要）を書く。
画面：上＝シリーズ名と見出し／全面＝絵（立体的に寄る・横に流れる）／下＝要点の大字幕とナレーション字幕。
いちばん下の 230px はショートのボタンに隠れるので文字を置かない。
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

import make_video_puyomi as V
from make_edo import bgm, fit, wrap

ROOT = os.path.dirname(os.path.abspath(__file__))
W, H, FPS, SR = 1080, 1920, 30, V.SR
F, MARU_K, MARU_B, SERIF = V.F, V.MARU_K, V.MARU_B, V.SERIF
SHU = (226, 70, 50)
FADE = 0.3
_YS, _XS = np.mgrid[0:H, 0:W].astype(np.float32)


def load_scene_img(path):
    """全面を覆う大きさ（少し余白つき）に拡大した絵と奥行き（0=遠い,1=近い）"""
    im = cv2.cvtColor(cv2.imread(os.path.join(ROOT, path)), cv2.COLOR_BGR2RGB)
    dp = cv2.imread(os.path.join(ROOT, path[:-4] + "_depth.png"), cv2.IMREAD_GRAYSCALE)
    s = max(W / im.shape[1], H / im.shape[0]) * 1.12
    size = (int(im.shape[1] * s), int(im.shape[0] * s))
    im = cv2.resize(im, size, interpolation=cv2.INTER_LANCZOS4)
    dp = cv2.resize(dp, size, interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0
    dp = cv2.GaussianBlur(dp, (0, 0), 9)
    return im, dp


def parallax(im, dp, move, p):
    """p=0→1。近いものほど大きく動く・寄る"""
    ih, iw = dp.shape
    cx, cy = iw / 2, ih / 2
    ys, xs = _YS, _XS
    X = xs + (iw - W) / 2
    Y = ys + (ih - H) / 2
    d = cv2.remap(dp, X, Y, cv2.INTER_LINEAR)
    e = p * p * (3 - 2 * p)   # なめらかに
    zoom = {"in": 0.10, "out": -0.08}.get(move, 0.05) * e
    pan = {"pan": 60, "left": -60}.get(move, 0) * (e - 0.5)
    rise = {"up": 50, "down": -50}.get(move, 0) * (e - 0.5)
    z = 1 + zoom * (0.4 + 0.9 * d)
    mx = cx + (X - cx) / z - pan * (0.3 + d)
    my = cy + (Y - cy) / z - rise * (0.3 + d)
    return cv2.remap(im, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def overlay_static(ep):
    """上下のグラデーションと見出し（全場面共通）"""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    a = np.zeros((H, W), np.float32)
    top = np.clip(1 - np.arange(H) / 520, 0, 1) ** 1.4 * 0.78
    bot = np.clip((np.arange(H) - 1180) / 520, 0, 1) ** 1.2 * 0.82
    a += np.maximum(top, bot)[:, None]
    ov.putalpha(Image.fromarray((a * 255).astype(np.uint8)))
    d = ImageDraw.Draw(ov)
    lab = f"江戸の常識　其の{ep['no']}"
    f = F(SERIF, 46)
    d.text(((W - d.textlength(lab, font=f)) / 2, 60), lab, font=f, fill=(235, 220, 190, 255))
    for i, ln in enumerate(ep["hook"]):
        f2 = fit(d, ln, SERIF, 96, 1000)
        d.text(((W - d.textlength(ln, font=f2)) / 2, 130 + i * 118), ln, font=f2,
               fill=(255, 255, 255, 255) if i == 0 else SHU + (255,), stroke_width=6, stroke_fill=(0, 0, 0, 255))
    return ov


def build(ep_path, out):
    ep = json.load(open(ep_path, encoding="utf-8"))
    scenes = []
    for sc in ep["scenes"]:
        voices = sc.get("voice") or sc["say"]
        scenes.append((sc, [(s, V.tts(v)) for s, v in zip(sc["say"], voices)]))
    audio, timeline, t = [], [], 0.0
    for sc, parts in scenes:
        t_sc = t
        for s, a in parts:
            audio.append((t, a))
            timeline.append((t, t + len(a) / SR, s))
            t += len(a) / SR + 0.15
        t += 0.2
        sc["_t"] = (t_sc, t)
    total = t + 0.4
    n_s = int(SR * total)
    mix = np.zeros(n_s + SR, np.float32)
    for st, a in audio:
        i = int(st * SR)
        mix[i:i + len(a)] += a
    mix[:n_s] += bgm(total)[:n_s]
    tmp = tempfile.mkdtemp()
    wav = os.path.join(tmp, "a.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(mix[:n_s], -1, 1) * 32767).astype("<i2").tobytes())
    imgs = {sc["ai"]: load_scene_img(sc["ai"]) for sc, _ in scenes}
    ov = overlay_static(ep)
    capf_cache = {}
    subf = F(MARU_B, 48)
    smallf = F(MARU_B, 26)
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a",
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                             "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart",
                             out[:-4] + ".tmp.mp4"], stdin=subprocess.PIPE)
    rng = np.random.default_rng(1)
    grain = [rng.normal(0, 5, (H // 2, W // 2)).astype(np.float32) for _ in range(6)]
    vign = (1 - 0.35 * (((np.mgrid[0:H, 0:W][1] - W / 2) / (W / 2)) ** 2 +
                        ((np.mgrid[0:H, 0:W][0] - H / 2) / (H / 2)) ** 2) / 2).astype(np.float32)[..., None]
    order = [s for s, _ in scenes]
    for fi in range(int(total * FPS)):
        tt = fi / FPS
        sc = next((s for s in order if s["_t"][0] <= tt < s["_t"][1]), order[-1])
        t0, t1 = sc["_t"]
        p = min(1, max(0, (tt - t0) / max(0.1, t1 - t0)))
        frame = parallax(*imgs[sc["ai"]], sc.get("move", "in"), p).astype(np.float32)
        k = order.index(sc)
        if k > 0 and tt - t0 < FADE:
            pv = order[k - 1]
            prev = parallax(*imgs[pv["ai"]], pv.get("move", "in"), 1.0).astype(np.float32)
            a = (tt - t0) / FADE
            frame = prev * (1 - a) + frame * a
        g = cv2.resize(grain[fi % 6], (W, H))
        frame = np.clip(frame * vign + g[..., None], 0, 255).astype(np.uint8)
        im = Image.fromarray(frame)
        im.paste(ov, (0, 0), ov)
        d = ImageDraw.Draw(im)
        cap = sc["caption"]
        if cap not in capf_cache:
            capf_cache[cap] = fit(d, cap, MARU_K, 100, 1000)
        cf = capf_cache[cap]
        pop = min(1, (tt - t0) / 0.18)
        y = 1360 - int((1 - pop) * 36)
        d.text(((W - d.textlength(cap, font=cf)) / 2, y), cap, font=cf,
               fill=SHU if sc.get("end") else (255, 255, 255), stroke_width=9, stroke_fill=(0, 0, 0))
        cur = next((s for a, b, s in timeline if a <= tt < b + 0.15), None)
        if cur:
            for i, ln in enumerate(wrap(d, cur, subf, 980)[:2]):
                d.text(((W - d.textlength(ln, font=subf)) / 2, 1510 + i * 62), ln, font=subf,
                       fill=(255, 248, 230), stroke_width=4, stroke_fill=(0, 0, 0))
        d.text((40, 1655), "※映像はAIによる再現イメージです", font=smallf, fill=(220, 210, 190))
        proc.stdin.write(im.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    os.replace(out[:-4] + ".tmp.mp4", out)
    used = []
    for sc, _ in scenes:
        for s in sc.get("sources", []):
            if s not in used:
                used.append(s)
    src = "\n".join(f"・{ep['sources'][s]['name']}\n　{ep['sources'][s]['url']}" for s in used)
    desc = (f"{ep['title']}\n江戸の常識は、今の非常識。江戸の暮らしを1話1分で。\n次回：{ep['next']}\n\n"
            f"【参考にした資料】\n{src}\n\n※映像はAIで作った再現イメージです（実際の写真・記録映像ではありません）。\n\n"
            f"#江戸時代 #歴史 #雑学 #江戸の常識\n\n{V.credit()}")
    meta = {"title": f"{ep['title']}【江戸の常識 #{ep['no']}】", "description": desc, "duration": total}
    json.dump(meta, open(out[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return meta


if __name__ == "__main__":
    print(json.dumps(build(sys.argv[1], sys.argv[2]), ensure_ascii=False, indent=1))
