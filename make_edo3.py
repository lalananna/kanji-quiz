"""「江戸の常識」縦ショート（テンポ重視・明るい版）。

  python3 make_edo3.py edo/ep001.json out.mp4   （絵は edo/ai/ep001/<shot>.jpg と _depth.png）

ショート動画の定石：
- 0秒目から声と特大テロップ（"punch"）と効果音で掴む。
- 1文ごとに絵を切り替え、1カット1.5〜3秒。切り替えは寄りの勢い（パンチイン）＋シュッという音。
- 明るい絵＋明るく色を整える（暗いグラデーションは使わない。文字は太いフチで読ませる）。
- 明るいテンポのBGM（120BPM・オリジナル）。ナレーションは速め。
- 最後は「次回」で終わり、頭に戻ってもつながる。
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
from make_edo import fit, wrap

ROOT = os.path.dirname(os.path.abspath(__file__))
W, H, FPS, SR = 1080, 1920, 30, V.SR
F, MARU_K, MARU_B, SERIF = V.F, V.MARU_K, V.MARU_B, V.SERIF
YELLOW = (255, 214, 0)
RED = (235, 45, 45)
V.SPEED_MUL = 1.08   # 1.22 は「、」の間が多かったときの値。自然な話し言葉では毎秒9音くらいに
_YS, _XS = np.mgrid[0:H, 0:W].astype(np.float32)


# ---------------- 絵 ----------------
def grade(im):
    """明るく・色を少し濃く"""
    hsv = cv2.cvtColor(im, cv2.COLOR_RGB2HSV).astype(np.float32)
    hsv[..., 1] = np.clip(hsv[..., 1] * 1.12, 0, 255)
    v = hsv[..., 2] / 255.0
    lo, hi = np.percentile(v, 2), np.percentile(v, 98)
    v = np.clip((v - lo) / max(0.2, hi - lo), 0, 1)
    v = v ** 0.82
    hsv[..., 2] = v * 255
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)


def load(path, soft=False):
    im = cv2.cvtColor(cv2.imread(os.path.join(ROOT, path)), cv2.COLOR_BGR2RGB)
    im = im if soft else grade(im)
    dp = cv2.imread(os.path.join(ROOT, path[:-4] + "_depth.png"), cv2.IMREAD_GRAYSCALE)
    s = max(W / im.shape[1], H / im.shape[0]) * 1.1
    size = (int(im.shape[1] * s), int(im.shape[0] * s))
    im = cv2.resize(im, size, interpolation=cv2.INTER_LANCZOS4)
    dp = cv2.GaussianBlur(cv2.resize(dp, size).astype(np.float32) / 255.0, (0, 0), 9)
    return im, dp


def focus_lines(seed):
    """漫画の集中線（中心はあける）。RGBA"""
    rng = np.random.default_rng(seed)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    cx, cy, R = W / 2, H * 0.47, 2400
    a = 0.0
    while a < 2 * np.pi:
        w = rng.uniform(0.002, 0.007)
        r0 = rng.uniform(0.42, 0.62)
        x0, y0 = cx + np.cos(a) * W * r0, cy + np.sin(a) * W * r0 * 1.25
        pts = [(x0, y0), (cx + np.cos(a - w) * R, cy + np.sin(a - w) * R), (cx + np.cos(a + w) * R, cy + np.sin(a + w) * R)]
        d.polygon(pts, fill=(15, 15, 15, 230))
        a += w * 2 + rng.uniform(0.003, 0.012)
    return lay


def shot_frame(im, dp, t, dur, k):
    """t 秒目。入りで 1.12→1.0 に寄せ戻す勢い、そのあと奥行きに合わせてゆっくり寄る"""
    ih, iw = dp.shape
    cx, cy = iw / 2, ih / 2
    X = _XS + (iw - W) / 2
    Y = _YS + (ih - H) / 2
    d = cv2.remap(dp, X, Y, cv2.INTER_LINEAR)
    punch = 0.10 * max(0.0, 1 - t / 0.22) ** 2
    drift = 0.07 * min(1.0, t / max(dur, 0.5))
    z = 1 + drift * (0.5 + 0.8 * d) + punch
    side = (1 if k % 2 == 0 else -1) * 28 * min(1.0, t / max(dur, 0.5))
    mx = cx + (X - cx) / z - side * (0.2 + d)
    my = cy + (Y - cy) / z
    return cv2.remap(im, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


# ---------------- 音 ----------------
def _env(n, a=0.005, r=0.2):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t / r)


def sfx_hit():
    n = int(SR * 0.6)
    t = np.arange(n) / SR
    body = np.sin(2 * np.pi * (90 * np.exp(-t * 6) + 45) * t) * np.exp(-t * 7)
    noise = np.random.default_rng(1).normal(0, 1, n) * np.exp(-t * 30) * 0.4
    return (0.75 * (body + noise)).astype(np.float32)


def sfx_whoosh():
    n = int(SR * 0.28)
    t = np.arange(n) / SR
    x = np.random.default_rng(2).normal(0, 1, n)
    x = np.convolve(x, np.ones(6) / 6, "same")
    return (0.16 * x * np.sin(np.pi * t / t[-1]) ** 2).astype(np.float32)


def sfx_pop():
    n = int(SR * 0.09)
    t = np.arange(n) / SR
    return (0.22 * np.sin(2 * np.pi * (900 + 1400 * t / t[-1]) * t) * np.exp(-t * 40)).astype(np.float32)


def bgm_emotional(sec, bpm=76):
    """感動系（明るめ）：ピアノのアルペジオ C–G–Am–F ＋やわらかいパッド。後半に向けて少しずつ盛り上がる。オリジナル"""
    n = int(SR * sec)
    out = np.zeros(n, np.float32)
    beat = 60 / bpm
    prog = [[261.6, 329.6, 392.0, 523.3], [196.0, 246.9, 293.7, 392.0], [220.0, 261.6, 329.6, 440.0], [174.6, 220.0, 261.6, 349.2]]
    roots = [130.8, 98.0, 110.0, 87.3]
    order = [0, 1, 2, 3, 2, 1, 2, 3]
    t0, i = 0.0, 0
    while t0 < sec:
        bar = int(t0 // (beat * 4)); ch = prog[bar % 4]
        prog_ratio = min(1.0, t0 / max(sec, 1))
        for k in range(2):                                   # 8分音符のアルペジオ
            ss = int((t0 + k * beat / 2) * SR)
            if ss >= n:
                break
            f0 = ch[order[(i * 2 + k) % 8]] * (2 if (i * 2 + k) % 8 in (3, 7) else 1)
            m = min(int(SR * 1.2), n - ss); tt = np.arange(m) / SR
            y = (np.sin(2 * np.pi * f0 * tt) + 0.3 * np.sin(4 * np.pi * f0 * tt) + 0.08 * np.sin(6 * np.pi * f0 * tt)) * np.exp(-tt * 2.6) * np.minimum(1, tt / 0.004)
            out[ss:ss + m] += 0.045 * y
        if i % 4 == 0:                                       # 小節の頭：低音とパッド
            st = int(t0 * SR); m = min(int(SR * beat * 4), n - st); tt = np.arange(m) / SR
            sw = np.sin(np.pi * tt / (beat * 4)) ** 0.7
            out[st:st + m] += 0.06 * np.sin(2 * np.pi * roots[bar % 4] * tt) * np.exp(-tt * 0.6)
            pad = sum(np.sin(2 * np.pi * f * tt * (1 + 0.002 * np.sin(2 * np.pi * 0.5 * tt))) for f in ch[:3])
            out[st:st + m] += (0.012 + 0.03 * prog_ratio) * pad * sw
        if prog_ratio > 0.45 and i % 2 == 0:                 # 後半はやさしいキックで前へ
            st = int(t0 * SR); m = min(int(SR * 0.2), n - st); tt = np.arange(m) / SR
            out[st:st + m] += 0.07 * np.sin(2 * np.pi * (55 + 60 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 14)
        i += 1
        t0 += beat
    fade = np.minimum(1, np.arange(n) / (SR * 0.5)) * np.minimum(1, (n - np.arange(n)) / (SR * 1.2))
    return (out * fade).astype(np.float32)


def bgm(sec, bpm=120):
    """明るい和風ポップ（ペンタトニックの三味線風フレーズ＋ベース＋キック＋手拍子）。オリジナル"""
    n = int(SR * sec)
    out = np.zeros(n, np.float32)
    beat = 60 / bpm
    rng = np.random.default_rng(7)
    scale = [392.0, 440.0, 523.3, 587.3, 659.3, 784.0]      # G A C D E G（明るい五音）
    bass = [98.0, 98.0, 130.8, 110.0]
    phrase = [0, 2, 3, 2, 4, 3, 2, 0, 1, 2, 4, 5, 4, 3, 2, 1]
    i = 0
    t0 = 0.0
    while t0 < sec:
        st = int(t0 * SR)
        # 三味線風（8分音符）
        for h in range(2):
            ss = st + int(h * beat / 2 * SR)
            if ss >= n:
                break
            f0 = scale[phrase[(i * 2 + h) % 16]]
            m = min(int(SR * 0.35), n - ss)
            tt = np.arange(m) / SR
            y = (np.sin(2 * np.pi * f0 * tt) + 0.5 * np.sin(2 * np.pi * 2 * f0 * tt) + 0.25 * np.sin(2 * np.pi * 3 * f0 * tt)) * np.exp(-tt * 9)
            out[ss:ss + m] += 0.05 * y
        # ベース（1拍）
        m = min(int(SR * beat), n - st)
        tt = np.arange(m) / SR
        out[st:st + m] += 0.07 * np.sin(2 * np.pi * bass[(i // 4) % 4] * tt) * np.exp(-tt * 3)
        # キック（1・3拍）と手拍子（2・4拍）
        if i % 2 == 0:
            m = min(int(SR * 0.18), n - st)
            tt = np.arange(m) / SR
            out[st:st + m] += 0.16 * np.sin(2 * np.pi * (60 + 90 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 18)
        else:
            m = min(int(SR * 0.12), n - st)
            tt = np.arange(m) / SR
            out[st:st + m] += 0.06 * rng.normal(0, 1, m) * np.exp(-tt * 35)
        i += 1
        t0 += beat
    fade = np.minimum(1, np.arange(n) / (SR * 0.3)) * np.minimum(1, (n - np.arange(n)) / (SR * 0.6))
    return (out * fade).astype(np.float32)


# ---------------- 文字 ----------------
def stroke_text(d, xy, s, f, fill, sw=12, sf=(0, 0, 0)):
    d.text(xy, s, font=f, fill=fill, stroke_width=sw, stroke_fill=sf)


def balance(d, s, f, maxw):
    """字幕を1〜2行に。2行のときは「た！」だけ残るような折り返しを避け、読点や助詞のあとで半分くらいに分ける"""
    if d.textlength(s, font=f) <= maxw:
        return [s]
    best, bi = None, 0
    for i in range(2, len(s) - 2):
        a, b = d.textlength(s[:i], font=f), d.textlength(s[i:], font=f)
        if max(a, b) > maxw or s[i] in "、。！？!?」ーっゃゅょぁぃぅぇぉッャュョんン":
            continue
        c = abs(a - b) / maxw
        c -= 0.45 if s[i - 1] in "、。！？」" else (0.2 if s[i - 1] in "をはがにもで" else -0.3)
        if best is None or c < best:
            best, bi = c, i
    return [s[:bi], s[bi:]] if bi else wrap(d, s, f, maxw)[:2]


def draw_text_layer(ep, line, tt, t_line0, sub, first):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    # 左上：シリーズ名
    lab = f" {ep.get('series', '江戸の常識')} #{ep['no']} "
    lf = F(MARU_K, 40)
    lw = d.textlength(lab, font=lf)
    d.rounded_rectangle([36, 70, 36 + lw + 20, 132], radius=14, fill=(200, 30, 40, 235))
    d.text((46, 78), lab, font=lf, fill=(255, 255, 255))
    if first and tt < 2.4:
        # 0秒目の特大テロップ
        k = min(1.0, tt / 0.15)
        sc = 1.35 - 0.35 * k
        for i, s in enumerate(ep["punch"]):
            # 長い文字は画面幅（左右50pxの余白）に収まるまで小さくする
            base = min(190, int(190 * 980 / max(1, d.textlength(s, font=F(MARU_K, 190)))))
            f = F(MARU_K, int(base * sc))
            w = d.textlength(s, font=f)
            stroke_text(d, ((W - w) / 2, 560 + i * int(230 * sc)), s, f, YELLOW if i == 0 else (255, 255, 255), sw=16)
    else:
        # 上：見出し（白い帯）
        tf = fit(d, ep["topline"], MARU_K, 64, 980)
        tw = d.textlength(ep["topline"], font=tf)
        d.rounded_rectangle([(W - tw) / 2 - 24, 170, (W + tw) / 2 + 24, 270], radius=18, fill=(255, 255, 255, 240))
        d.text(((W - tw) / 2, 182), ep["topline"], font=tf, fill=(20, 20, 20))
        # 要点の大テロップ（黄色の帯・ポンと出る）
        cap = line["caption"]
        k = min(1.0, (tt - t_line0) / 0.12)
        cf = fit(d, cap, MARU_K, int(104 * (0.8 + 0.2 * k)), 1000)
        cw = d.textlength(cap, font=cf)
        y = 1180
        d.rounded_rectangle([(W - cw) / 2 - 30, y - 14, (W + cw) / 2 + 30, y + cf.size + 30], radius=22,
                            fill=(255, 214, 0, 245) if not line.get("end") else (235, 45, 45, 245))
        d.text(((W - cw) / 2, y), cap, font=cf, fill=(20, 20, 20) if not line.get("end") else (255, 255, 255))
    # ナレーション字幕
    if sub:
        sf = F(MARU_K, 56)
        for i, ln in enumerate(balance(d, sub, sf, 1000)):
            w = d.textlength(ln, font=sf)
            stroke_text(d, ((W - w) / 2, 1440 + i * 74), ln, sf, (255, 255, 255), sw=9)
    d.text((40, 1640), "※映像はAIによる再現イメージです", font=F(MARU_B, 26), fill=(255, 255, 255, 200),
           stroke_width=3, stroke_fill=(0, 0, 0, 160))
    return lay


# ---------------- 組み立て ----------------
def build(ep_path, out):
    ep = json.load(open(ep_path, encoding="utf-8"))
    no = f"ep{ep['no']:03d}"
    lines = ep["lines"]
    # 声
    t, plan, voice = 0.0, [], []
    for li, ln in enumerate(lines):
        a = V.tts(ln.get("voice") or ln["say"], ln.get("style", "normal"))
        dur = len(a) / SR + ((0.02 if ln["say"].rstrip().endswith("、") else 0.08) if li < len(lines) - 1 else 0.6)
        voice.append((t, a))
        k = len(ln["shots"])
        for si, sh in enumerate(ln["shots"]):
            plan.append({"shot": sh, "t0": t + dur * si / k, "t1": t + dur * (si + 1) / k, "line": li})
        ln["_t"] = (t, t + dur)
        t += dur
    total = t
    n = int(SR * total)
    mix = np.zeros(n + SR, np.float32)
    for st, a in voice:
        i = int(st * SR)
        mix[i:i + len(a)] += a
    mix[:n] += (bgm_emotional(total) if ep.get("bgm") == "emotional" else bgm(total))[:n] * 0.9
    mix[:int(SR * 0.6)] += sfx_hit()[:int(SR * 0.6)]
    for p in plan[1:]:
        i = int(max(0, p["t0"] - 0.12) * SR)
        w = sfx_whoosh()
        mix[i:i + len(w)] += w
    for ln in lines[1:]:
        i = int(ln["_t"][0] * SR)
        pp = sfx_pop()
        mix[i:i + len(pp)] += pp
    peak = np.max(np.abs(mix[:n])) or 1
    mix = mix[:n] / max(1.0, peak / 0.95)
    tmp = tempfile.mkdtemp()
    wav = os.path.join(tmp, "a.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype("<i2").tobytes())
    manga = ep.get("style") == "manga"
    fls = [focus_lines(i) for i in range(3)] if manga else []
    imgs = {p["shot"]: load(f"{ep.get('ai_dir', 'edo/ai/' + no)}/{ep.get('pick', {}).get(p['shot'], p['shot'] + '_0')}.jpg", manga) for p in plan}
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a",
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                             "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
                             out[:-4] + ".tmp.mp4"], stdin=subprocess.PIPE)
    lay_cache = {}
    cover = None
    try:   # 最初の3コマ（0.1秒）をサムネ画像にする（Instagram のカバーと、YouTube のおすすめコマ用）
        import make_thumb
        cp = os.path.join(tempfile.mkdtemp(), "cover.jpg")
        make_thumb.cover_short(ep, cp)
        cover = Image.open(cp).convert("RGB").resize((W, H))
    except Exception as e:
        print("サムネを作れませんでした:", e)
    for fi in range(int(total * FPS)):
        tt = fi / FPS
        if cover is not None and fi < 3:
            proc.stdin.write(cover.tobytes())
            continue
        p = next((q for q in plan if q["t0"] <= tt < q["t1"]), plan[-1])
        k = plan.index(p)
        frame = shot_frame(*imgs[p["shot"]], tt - p["t0"], p["t1"] - p["t0"], k)
        ln = lines[p["line"]]
        if manga and tt - p["t0"] < 2 / FPS and k > 0:   # カットの頭に白フラッシュ（漫画のコマ替わり）
            frame = cv2.addWeighted(frame, 0.45, np.full_like(frame, 255), 0.55, 0)
        im = Image.fromarray(frame)
        if manga and (p["line"] == 0 or ln.get("fx") == "focus"):
            fl = fls[(fi // 2) % 3]
            im.paste(fl, (0, 0), fl)
        first = p["line"] == 0
        key = (p["line"], min(8, int((tt - ln["_t"][0]) / 0.02)), first and tt < 2.4)
        if key not in lay_cache:
            lay_cache[key] = draw_text_layer(ep, ln, tt, ln["_t"][0], ln["say"], first)
        lay = lay_cache[key]
        im.paste(lay, (0, 0), lay)
        proc.stdin.write(im.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    os.replace(out[:-4] + ".tmp.mp4", out)
    used = []
    for ln in lines:
        for s in ln.get("sources", []):
            if s not in used:
                used.append(s)
    src = "\n".join(f"・{ep['sources'][s]['name']}\n　{ep['sources'][s]['url']}" for s in used)
    SER = ep.get("series", "江戸の常識")
    desc = (f"{ep['title']}\n{ep.get('tagline', '江戸の常識は、今の非常識。江戸の暮らしを1話1分で。')}\n次回：{ep['next']}\n\n"
            f"【参考にした資料】\n{src}\n\n※映像はAIで作った再現イメージです（実際の写真・記録映像ではありません）。\n\n"
            f"{ep.get('hashtags', '#江戸時代 #歴史 #雑学 #江戸の常識')} #shorts\n\n{V.credit()}")
    meta = {"title": f"{ep['title']}【{SER} #{ep['no']}】", "description": desc, "duration": total}
    json.dump(meta, open(out[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return meta


if __name__ == "__main__":
    print(json.dumps(build(sys.argv[1], sys.argv[2]), ensure_ascii=False, indent=1))
