#!/usr/bin/env python3
"""世界の泣ける実話：実写素材（Pixabay の動画・パブリックドメインの写真）で動画を作る。
横長（本編）も縦長（ティザー）も作れる。台本の各行に shots を書く：
  {"px": 47339, "t": 2.0, "fx": 0.5}   … Pixabay 動画 id、使い始め秒、横の切り出し位置(0〜1)
  {"wm": "story/footage/wm/xxx.jpg"}   … 写真（ゆっくり寄る）
使い方: python3 make_story_real.py story/s001_real_sample.json out/x.mp4
"""
import json, os, subprocess, sys, tempfile, urllib.parse, urllib.request, wave

import cv2
import numpy as np
from PIL import Image, ImageDraw

import make_edo3 as E
import make_video_puyomi as V

ROOT = os.path.dirname(os.path.abspath(__file__))
FPS, SR = 30, V.SR
F, MARU_K, MARU_B, SERIF = V.F, V.MARU_K, V.MARU_B, V.SERIF
XF = 0.5
CACHE = os.path.join(ROOT, ".footage_cache")


def px_file(pid, vertical):
    """Pixabay の動画を取ってくる（作るときだけ・手元に保存）"""
    os.makedirs(CACHE, exist_ok=True)
    fn = os.path.join(CACHE, f"{pid}_{'v' if vertical else 'h'}.mp4")
    if os.path.exists(fn):
        return fn
    key = os.environ["PIXABAY_API_KEY"]

    def fetch(req, timeout):
        import time, urllib.error
        for i in range(8):                       # 混んでいる時（429）は待って取り直す
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    return r.read()
            except urllib.error.HTTPError as e:
                if e.code not in (429, 500, 502, 503) or i == 7:
                    raise
                time.sleep(int(e.headers.get("Retry-After") or 0) or 10 * (i + 1))
    UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) kanji-quiz/1.0", "Referer": "https://pixabay.com/"}
    for _try in range(3):                   # 2027-01-01：まれに 404 が返る。やり直して、それでも駄目ならどの映像かを書いて止める
        try:
            meta = json.loads(fetch(urllib.request.Request("https://pixabay.com/api/videos/?" + urllib.parse.urlencode({"key": key, "id": pid}), headers=UA), 60))
            break
        except urllib.error.HTTPError as e:
            print(f"Pixabay の映像 {pid} が取れない（{e.code}）", flush=True)
            if _try == 2:
                raise
            __import__("time").sleep(20)
    v = meta["hits"][0]["videos"]
    order = ["large", "medium", "small"] if vertical else ["medium", "large", "small"]
    for k in order:
        u = (v.get(k) or {}).get("url")
        if u and (v[k].get("width", 0) >= (1080 if vertical else 1920) or k == "small"):
            break
    with open(fn + ".part", "wb") as f:
        f.write(fetch(urllib.request.Request(u, headers=UA), 180))
    os.replace(fn + ".part", fn)
    return fn


def probe_dur(fn):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", fn]))


class Clip:
    """1つのカットを、必要な長さ・画面の大きさの連続した絵として読み出す"""

    def __init__(self, shot, dur, W, H, k):
        self.W, self.H = W, H
        self.n = 0
        self.still = None
        if "wm" in shot:
            im = cv2.cvtColor(cv2.imread(os.path.join(ROOT, shot["wm"])), cv2.COLOR_BGR2RGB)
            s = max(W / im.shape[1], H / im.shape[0]) * 1.12
            im = cv2.resize(im, (int(im.shape[1] * s), int(im.shape[0] * s)), interpolation=cv2.INTER_LANCZOS4)
            if shot.get("bw", True):
                g = cv2.cvtColor(im, cv2.COLOR_RGB2GRAY)
                im = cv2.merge([g, g, g])
                im = np.clip(im.astype(np.float32) * [1.06, 1.0, 0.88], 0, 255).astype(np.uint8)   # 古写真の色
            self.still, self.dur, self.k = im, dur, k
            return
        fn = px_file(shot["px"], H > W)
        avail = max(0.5, probe_dur(fn) - shot.get("t", 0) - 0.1)
        slow = min(2.0, max(1.0, dur / avail))          # 足りなければ少しゆっくり
        fx = shot.get("fx", 0.5)
        z = shot.get("zoom", 1.0)                      # 拡大して不要な物（現代の街灯など）を画面の外へ出す
        zw, zh = int(W * z) // 2 * 2, int(H * z) // 2 * 2
        vf = (f"setpts={slow:.3f}*PTS,fps={FPS},scale={zw}:{zh}:force_original_aspect_ratio=increase:flags=lanczos,"
              f"crop={W}:{H}:(iw-{W})*{fx}:(ih-{H})*{shot.get('fy', 0.5)},"
              f"eq=saturation={shot.get('sat', 0.88)}:contrast=1.04:brightness={shot.get('br', 0.0)}")
        self.p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-stream_loop", "-1", "-ss", str(shot.get("t", 0)), "-i", fn,
                                   "-t", f"{dur + 0.2:.2f}", "-an", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                  stdout=subprocess.PIPE)
        self.last = np.zeros((H, W, 3), np.uint8)

    def read(self):
        self.n += 1
        if self.still is not None:
            r = min(1.0, self.n / (self.dur * FPS))
            z = 1 + 0.07 * r
            ih, iw = self.still.shape[:2]
            cw, ch = int(self.W * (iw / self.W) / z / (iw / self.W)), 0
            sw, sh = iw / z, ih / z
            x0 = (iw - sw) * (0.5 + (0.15 if self.k % 2 else -0.15) * r)
            y0 = (ih - sh) / 2
            M = np.float32([[self.W / sw, 0, -x0 * self.W / sw], [0, self.H / sh, -y0 * self.H / sh]])
            return cv2.warpAffine(self.still, M, (self.W, self.H), flags=cv2.INTER_LINEAR)
        b = self.p.stdout.read(self.W * self.H * 3)
        if len(b) == self.W * self.H * 3:
            self.last = np.frombuffer(b, np.uint8).reshape(self.H, self.W, 3)
        return self.last

    def close(self):
        if self.still is None:
            self.p.stdout.close()
            self.p.kill()


def vignette(W, H):
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2)
    return np.clip(1.0 - 0.35 * np.clip(d - 0.55, 0, 1) ** 1.4, 0, 1)[..., None].astype(np.float32)


def layer_h(ep, ln, sub, ch_k, W, H):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    if sub:
        sf = F(MARU_K, 54)
        rows = E.balance(d, sub, sf, 1640)
        y0 = H - 70 - len(rows) * 76
        for i, t in enumerate(rows):
            w = d.textlength(t, font=sf)
            E.stroke_text(d, ((W - w) / 2, y0 + i * 76), t, sf, (255, 255, 255), sw=8)
    lab = f" {ep['series']} "
    lf = F(MARU_K, 30)
    d.rounded_rectangle([30, 28, 30 + d.textlength(lab, font=lf) + 16, 78], radius=12, fill=(150, 25, 35, 220))
    d.text((38, 34), lab, font=lf, fill=(255, 255, 255))
    note = ln.get("note") or ep.get("disclaimer", "※映像はイメージです")
    nf = F(MARU_B, 24)
    d.text((W - 30 - d.textlength(note, font=nf), 36), note, font=nf, fill=(255, 255, 255, 220), stroke_width=3, stroke_fill=(0, 0, 0, 170))
    if ln.get("chapter") and ch_k > 0:
        a = int(255 * ch_k)
        num, _, name = ln["chapter"].partition("　")
        f1, f2 = F(SERIF, 52), F(SERIF, 104)
        cy = 380
        d.rectangle([0, cy - 40, W, cy + 210], fill=(0, 0, 0, int(130 * ch_k)))
        d.text(((W - d.textlength(num, font=f1)) / 2, cy - 14), num, font=f1, fill=(255, 214, 120, a))
        d.text(((W - d.textlength(name, font=f2)) / 2, cy + 56), name, font=f2, fill=(255, 255, 255, a), stroke_width=4, stroke_fill=(0, 0, 0, a))
    return lay


def layer_v(ep, ln, sub, first_k, W, H):
    """縦（ショート）：上に大きな見出し、中ほどに字幕。下の約3割はアプリのボタンで隠れるので使わない"""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    lab = f" {ep['series']} "
    lf = F(MARU_K, 40)
    d.rounded_rectangle([40, 150, 40 + d.textlength(lab, font=lf) + 20, 214], radius=14, fill=(150, 25, 35, 230))
    d.text((50, 157), lab, font=lf, fill=(255, 255, 255))
    cap = ln.get("caption")
    if first_k > 0 and ep.get("punch"):
        for i, s in enumerate(ep["punch"]):
            base = min(170, int(170 * 960 / max(1, d.textlength(s, font=F(MARU_K, 170)))))
            f = F(MARU_K, base)
            w = d.textlength(s, font=f)
            E.stroke_text(d, ((W - w) / 2, 520 + i * (base + 30)), s, f, (255, 230, 90) if i else (255, 255, 255), sw=14)
    elif cap:
        base = min(120, int(120 * 960 / max(1, d.textlength(cap, font=F(MARU_K, 120)))))
        f = F(MARU_K, base)
        w = d.textlength(cap, font=f)
        E.stroke_text(d, ((W - w) / 2, 330), cap, f, (255, 236, 120), sw=12)
    if sub:
        sf = F(MARU_K, 58)
        rows = E.balance(d, sub, sf, 960)
        y0 = 1180
        for i, t in enumerate(rows):
            w = d.textlength(t, font=sf)
            E.stroke_text(d, ((W - w) / 2, y0 + i * 82), t, sf, (255, 255, 255), sw=9)
    note = ep.get("disclaimer", "※映像はイメージです")
    nf = F(MARU_B, 28)
    d.text(((W - d.textlength(note, font=nf)) / 2, 236), note, font=nf, fill=(255, 255, 255, 220), stroke_width=3, stroke_fill=(0, 0, 0, 170))
    return lay


def build(ep_path, out):
    ep = json.load(open(ep_path, encoding="utf-8"))
    vertical = ep.get("format") == "short"
    W, H = (1080, 1920) if vertical else (1920, 1080)
    V.SPEED_MUL = 1.08 if vertical else 1.0
    gap, ch_gap = (0.12, 0.3) if vertical else (0.35, 0.9)
    lines = ep["lines"]
    t, voice, plan = (0.15 if vertical else 0.6), [], []
    for li, ln in enumerate(lines):
        if ln.get("chapter") and li > 0:
            t += ch_gap
        a = V.tts(ln.get("voice") or ln["say"], ln.get("style", "normal"))
        st = t + (1.4 if ln.get("chapter") else 0)
        voice.append((st, a))
        end = st + len(a) / SR + (gap if li < len(lines) - 1 else (1.5 if vertical else 3.5))
        ln["_t"], ln["_v"] = (t, end), (st, st + len(a) / SR)
        k = len(ln["shots"])
        for si, sh in enumerate(ln["shots"]):
            plan.append({"shot": sh, "t0": t + (end - t) * si / k, "t1": t + (end - t) * (si + 1) / k, "line": li})
        t = end
    for i in range(len(plan) - 1):
        plan[i]["t1"] = plan[i + 1]["t0"]
    plan[0]["t0"] = 0.0
    total = t
    n = int(SR * total)
    mix = np.zeros(n + SR * 2, np.float32)
    for st, a in voice:
        i = int(st * SR)
        mix[i:i + len(a)] += a
    mix[:n] += E.bgm_emotional(total)[:n] * (0.75 if vertical else 0.6)
    mix = mix[:n] / max(1.0, (np.max(np.abs(mix[:n])) or 1) / 0.95)
    tmp = tempfile.mkdtemp()
    wav = os.path.join(tmp, "a.wav")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype("<i2").tobytes())
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                             "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out[:-4] + ".tmp.mp4"],
                            stdin=subprocess.PIPE)
    vig = vignette(W, H)
    clips = {}
    lay_cache = {}
    nf = int(total * FPS)
    for fi in range(nf):
        tt = fi / FPS
        k = next((i for i, q in enumerate(plan) if q["t0"] <= tt < q["t1"]), len(plan) - 1)
        for j in list(clips):
            if j < k:
                clips.pop(j).close()
        p = plan[k]
        if k not in clips:
            clips[k] = Clip(p["shot"], p["t1"] - p["t0"] + XF + 0.1, W, H, k)
        frame = clips[k].read()
        if k + 1 < len(plan) and tt > p["t1"] - XF:
            q = plan[k + 1]
            if k + 1 not in clips:
                clips[k + 1] = Clip(q["shot"], q["t1"] - q["t0"] + XF + 0.1, W, H, k + 1)
            a = (tt - (p["t1"] - XF)) / XF
            frame = cv2.addWeighted(frame, 1 - a, clips[k + 1].read(), a, 0)
        frame = (frame.astype(np.float32) * vig).astype(np.uint8)
        if tt < 0.5 and not vertical:
            frame = (frame * (tt / 0.5)).astype(np.uint8)
        if tt > total - 1.5:
            frame = (frame * max(0.0, (total - tt) / 1.5)).astype(np.uint8)
        li = p["line"]
        ln = lines[li]
        sub = ln["say"] if ln["_v"][0] - 0.1 <= tt <= ln["_v"][1] + gap else ""
        if vertical:
            fk = 1.0 if (li == 0 and tt < 2.6) else 0.0
            key = (li, bool(sub), fk)
            if key not in lay_cache:
                lay_cache[key] = layer_v(ep, ln, sub, fk, W, H)
        else:
            ch_k = 0.0
            if ln.get("chapter"):
                u = tt - ln["_t"][0]
                ch_k = max(0.0, min(1.0, u / 0.4, (3.4 - u) / 0.5))
            key = (li, bool(sub), round(ch_k, 1))
            if key not in lay_cache:
                lay_cache[key] = layer_h(ep, ln, sub, ch_k, W, H)
        im = Image.fromarray(frame)
        im.paste(lay_cache[key], (0, 0), lay_cache[key])
        proc.stdin.write(im.tobytes())
    for c in clips.values():
        c.close()
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    os.replace(out[:-4] + ".tmp.mp4", out)
    used = sorted({s["px"] for ln in lines for s in ln["shots"] if "px" in s})
    json.dump({"duration": total, "pixabay_ids": used}, open(out[:-4] + ".json", "w"), indent=1)
    return total


if __name__ == "__main__":
    print(build(sys.argv[1], sys.argv[2]))
