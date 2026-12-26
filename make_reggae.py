"""江戸の常識・レゲエ版（試作）：オリジナルのダンスホール・レゲエのビートに乗せて、韻を踏んで江戸の話を伝える。
  python3 make_reggae.py edo/reggae_ep019.json out.mp4
ビートはすべてこのプログラムで合成したオリジナル（既存曲の使用なし）。声は VOICEVOX（VOICEVOX_URL があれば）。"""
import json, os, subprocess, sys
import numpy as np, cv2
from PIL import Image, ImageDraw
import make_video_puyomi as V

W, H, FPS, SR = 1080, 1920, 30, V.SR
BPM = 100
BEAT = 60 / BPM
BAR = BEAT * 4
S16 = BEAT / 4
rng = np.random.default_rng(7)


# ---------------- ビート（オリジナル合成） ----------------
def env(n, a=0.002, d=0.2):
    t = np.arange(n) / SR
    return np.minimum(t / a, 1) * np.exp(-t / d)


def kick():
    n = int(SR * 0.45); t = np.arange(n) / SR
    f = 48 + 110 * np.exp(-t * 28)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 6.5)
    return np.tanh(x * 2.4) * 0.95


def snare():
    n = int(SR * 0.25); t = np.arange(n) / SR
    nz = rng.standard_normal(n) * np.exp(-t * 22)
    tone = np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30)
    x = nz * 0.7 + tone * 0.5
    return np.convolve(x, [0.25, 0.5, 0.25], 'same').astype(np.float32) * 0.6


def rim():
    n = int(SR * 0.06); t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 1700 * t) + 0.6 * np.sin(2 * np.pi * 820 * t)) * np.exp(-t * 90) * 0.35


def hat(open_=False):
    n = int(SR * (0.12 if open_ else 0.035)); t = np.arange(n) / SR
    x = rng.standard_normal(n)
    x = x - np.convolve(x, np.ones(6) / 6, "same")   # 高い音だけ
    return x * np.exp(-t * (18 if open_ else 110)) * 0.18


def chord_stab(freqs, length=0.13):
    """裏打ちのオルガン／ギターの刻み（レゲエの「スカンク」）"""
    n = int(SR * length); t = np.arange(n) / SR
    x = sum(np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) + 0.15 * np.sign(np.sin(2 * np.pi * f * t)) for f in freqs)
    return x / len(freqs) * env(n, 0.003, 0.07) * 0.32


def bass_note(f, length):
    n = int(SR * length); t = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(4 * np.pi * f * t)
    return np.tanh(x * 1.6) * env(n, 0.004, length * 0.9) * 0.55


def mtof(m):
    return 440 * 2 ** ((m - 69) / 12)


# Am – F – G – Em（オリジナルの進行）
PROG = [(57, [69, 72, 76]), (53, [65, 69, 72]), (55, [67, 71, 74]), (52, [64, 67, 71])]
BASS_RHYTHM = [(0, 3, 0), (3, 2, 0), (6, 2, 7), (8, 3, 0), (11, 2, 12), (14, 2, 7)]   # (16分の位置, 長さ, 半音)


def put(buf, x, at):
    i = int(at * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(x))
    buf[i:j] += x[:j - i]


def beat_track(n_bars, intro_bars=1):
    total = int(SR * (n_bars * BAR + 1.5))
    drums, music, bass = (np.zeros(total, np.float32) for _ in range(3))
    K, Sn, R, Hc, Ho = kick(), snare(), rim(), hat(), hat(True)
    for b in range(n_bars):
        t0 = b * BAR
        root, ch = PROG[b % 4]
        full = b >= intro_bars
        for s in range(16):
            ts = t0 + s * S16
            if full and s in (0, 6, 8, 14):                # ダンスホールのキック
                put(drums, K, ts)
            if full and s in (4, 12):
                put(drums, Sn, ts)
            if s in (3, 7, 11, 15) and (full or s >= 11):  # リム（はねる感じ）
                put(drums, R, ts)
            put(drums, (Ho if s in (2, 10) else Hc) * (1.0 if s % 2 else 0.6), ts)
            if s in (2, 6, 10, 14):                        # 裏打ちの刻み
                put(music, chord_stab([mtof(m) for m in ch]), ts)
        if full:
            for pos, ln, semi in BASS_RHYTHM:
                put(bass, bass_note(mtof(root - 24 + semi), ln * S16 * 0.95), t0 + pos * S16)
    # 頭のサイレン風の上がり（オリジナル）
    n = int(SR * BAR * intro_bars); t = np.arange(n) / SR
    siren = np.sin(2 * np.pi * np.cumsum(500 + 500 * (t / t[-1]) ** 1.5 + 60 * np.sin(2 * np.pi * 6 * t)) / SR) * 0.08 * (t / t[-1])
    music[:n] += siren
    mix = drums * 0.9 + music + bass
    return mix


# ---------------- 声 ----------------
def rap(text, target):
    """1小節にはまる速さで読ませる"""
    V.SPEED_MUL = 1.0
    x = V.tts(text, "shout")
    d = len(x) / SR
    if d > target:
        V.SPEED_MUL = min(1.75, d / target * 1.02)
        x = V.tts(text, "shout")
    return x


def dub_delay(x, t_delay, fb=0.45, taps=3):
    """最後の言葉を山びこのように返す（ダブ・エコー）"""
    tail = x[-int(SR * 0.5):]
    out = np.zeros(len(x) + int(SR * t_delay * taps) + len(tail), np.float32)
    out[:len(x)] += x
    for k in range(1, taps + 1):
        i = len(x) - len(tail) + int(SR * t_delay * k)
        out[i:i + len(tail)] += tail * (fb ** k)
    return out


# ---------------- 絵 ----------------
def load(path):
    im = cv2.cvtColor(cv2.imread(path), cv2.COLOR_BGR2RGB)
    h, w = im.shape[:2]
    s = max(W / w, H / h) * 1.18
    return cv2.resize(im, (int(w * s), int(h * s)), interpolation=cv2.INTER_CUBIC)


def frame_from(im, zoom, dx):
    h, w = im.shape[:2]
    cw, ch = min(w, int(W / zoom)), min(h, int(H / zoom))   # 絵は1.18倍に広げてあるので、左右に動かす余白がある
    x0 = int(np.clip((w - cw) / 2 + dx * (w - cw) / 2, 0, w - cw)); y0 = int((h - ch) / 2)
    return cv2.resize(im[y0:y0 + ch, x0:x0 + cw], (W, H), interpolation=cv2.INTER_LINEAR)


RASTA = [(204, 30, 40), (250, 200, 20), (20, 150, 70)]


def text_layer(a, b, F):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    fa = F(V.MARU_B, 74); fb = F(V.MARU_B, 128)
    def center(s, f, y, fill, sw):
        while d.textlength(s, font=f) > W - 80:
            f = F(V.MARU_B, f.size - 6)
        w = d.textlength(s, font=f)
        d.text(((W - w) / 2, y), s, font=f, fill=fill, stroke_width=sw, stroke_fill=(10, 10, 10))
    if a:
        center(a, fa, 1130, (255, 255, 255), 9)
    center(b, fb, 1230, (255, 214, 0), 12)          # 韻をふむ言葉は黄色で大きく
    return lay


def frame_chrome(F, no):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for i, c in enumerate(RASTA):                   # 上のラスタカラーの帯
        d.rectangle((0, i * 14, W, i * 14 + 14), fill=c + (255,))
    lab = f"江戸の常識 #{no} レゲエ版"
    lf = F(V.MARU_B, 46)
    lw = d.textlength(lab, font=lf)
    d.rounded_rectangle((36, 70, 36 + lw + 40, 140), 18, fill=(204, 30, 40, 235))
    d.text((56, 78), lab, font=lf, fill=(255, 255, 255))
    d.text((40, 1660), "※映像はAIによる再現イメージです　※曲はオリジナル", font=F(V.MARU_K, 30), fill=(255, 255, 255),
           stroke_width=3, stroke_fill=(0, 0, 0))
    return lay


def main(src, out):
    ep = json.load(open(src, encoding="utf-8"))
    lines = ep["lines"]
    intro = 1
    n_bars = intro + len(lines) + 1
    music = beat_track(n_bars, intro)
    vox = np.zeros_like(music)
    for i, ln in enumerate(lines):
        x = rap(ln.get("voice", ln["a"] + ln["b"]), BAR * 0.92)
        if ln.get("echo"):
            x = dub_delay(x, BEAT * 0.75)
        put(vox, x * 0.95, (intro + i) * BAR + 0.03)
    # 声の下でビートを少し下げる
    k = int(SR * 0.08); c = np.cumsum(np.abs(vox), dtype=np.float64); env_v = ((c[k:] - c[:-k]) / k).astype(np.float32)
    env_v = np.concatenate([np.zeros(k, np.float32), env_v])
    duck = 1 - 0.35 * np.clip(env_v * 6, 0, 1)
    mix = music * duck + vox
    mix = np.tanh(mix * 1.1) * 0.92
    wav = out + ".wav"
    import wave
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes())

    F = V.F
    imgs = {}
    for ln in lines:
        for s in ln["shots"]:
            if s not in imgs:
                imgs[s] = load(os.path.join(ep["ai_dir"], f"{s}_0.jpg"))
    chrome = frame_chrome(F, ep["no"])
    texts = [text_layer(ln["a"], ln["b"], F) for ln in lines]
    dur = n_bars * BAR + 0.6
    nfr = int(dur * FPS)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    for fi in range(nfr):
        t = fi / FPS
        bar = int(t // BAR)
        li = int(np.clip(bar - intro, 0, len(lines) - 1))
        ln = lines[li] if bar >= intro else lines[0]
        tb = t - bar * BAR
        shots = ln["shots"] if bar >= intro else [lines[0]["shots"][0]]
        sh = shots[min(len(shots) - 1, int(tb / (BAR / len(shots))))]
        tk = min((tb - k * BEAT * 2) % (BEAT * 2) for k in range(1))   # 2拍ごとのキックからの時間
        pulse = 0.035 * np.exp(-tk * 9) if bar >= intro else 0
        zoom = 1.0 + 0.06 * (tb / BAR) + pulse
        fr = frame_from(imgs[sh], zoom, 0.25 * np.sin(bar * 1.7))
        if tb < 2 / FPS and bar >= intro:          # 小節の頭で白く光る
            fr = cv2.addWeighted(fr, 0.5, np.full_like(fr, 255), 0.5, 0)
        im = Image.fromarray(fr)
        im.paste(chrome, (0, 0), chrome)
        if bar >= intro and bar < intro + len(lines):
            tl = texts[li]
            pop = min(1.0, tb / 0.12)
            bob = int(10 * np.exp(-((tb % BEAT) * 12)))   # 拍ごとに文字が跳ねる
            if pop < 1:
                s = 0.8 + 0.2 * pop
                tl2 = tl.resize((int(W * s), int(H * s)))
                im.paste(tl2, (int(W * (1 - s) / 2), int(H * (1 - s) / 2) - bob), tl2)
            else:
                im.paste(tl, (0, -bob), tl)
        elif bar < intro:
            tl = text_layer("江戸の常識", "レゲエで覚えろ！", F)
            im.paste(tl, (0, 0), tl)
        p.stdin.write(np.asarray(im.convert("RGB")).tobytes())
    p.stdin.close(); p.wait()
    os.remove(wav)
    json.dump({"title": ep["title"], "duration": dur}, open(out[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False)
    print("OK", out, round(dur, 1), "s")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
