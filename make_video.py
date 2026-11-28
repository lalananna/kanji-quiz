"""漢字クイズ動画を JSON から自動生成する。
使い方: python3 make_video.py quiz.json out.mp4 [--frames-only]
"""
import json, os, subprocess, sys, tempfile, shutil
import numpy as np
import pyopenjtalk
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, SR = 1080, 1920, 30, 48000
import glob
def _find(name):
    hits = glob.glob(f"/usr/share/fonts/**/{name}", recursive=True)
    return hits[0] if hits else None
SANS = _find("NotoSansCJK-Black.ttc") or _find("NotoSansCJK-Bold.ttc")
SANS_B = _find("NotoSansCJK-Bold.ttc")
SERIF = _find("NotoSerifCJK-Bold.ttc")

BG = (255, 246, 229)
INK = (34, 40, 66)
ACCENT = (232, 93, 47)
SUB = (110, 104, 96)
CARD = (255, 255, 255)

def font(path, size):
    return ImageFont.truetype(path, size, index=0)

# ---------- 音声 ----------
def tts(text, speed=1.15):
    x, sr = pyopenjtalk.tts(text, speed=speed)
    x = x.astype(np.float32) / 32768.0
    if sr != SR:
        idx = np.linspace(0, len(x) - 1, int(len(x) * SR / sr))
        x = np.interp(idx, np.arange(len(x)), x).astype(np.float32)
    peak = np.max(np.abs(x)) or 1
    return x / peak * 0.9

def tone(freqs, dur, vol=0.25):
    t = np.arange(int(SR * dur)) / SR
    y = sum(np.sin(2 * np.pi * f * t) for f in freqs) / len(freqs)
    env = np.exp(-t * 18)
    return (y * env * vol).astype(np.float32)

def chime():
    a = tone([880, 1320], 0.35, 0.3)
    b = tone([1175, 1760], 0.5, 0.3)
    out = np.zeros(int(SR * 0.6), np.float32)
    out[:len(a)] += a
    s = int(SR * 0.12)
    out[s:s + len(b)] += b[:len(out) - s]
    return out

# ---------- 描画 ----------
def centered(d, y, text, f, fill):
    w = d.textlength(text, font=f)
    d.text(((W - w) / 2, y), text, font=f, fill=fill)

def wrap(d, text, f, maxw):
    lines, cur = [], ""
    for ch in text:
        if d.textlength(cur + ch, font=f) > maxw and ch not in "、。」）！？":
            lines.append(cur); cur = ch
        else:
            cur += ch
    if cur: lines.append(cur)
    return lines

BREAK_AFTER = set("のがはにをでともへや、。」）？！")

def balanced_wrap(d, text, f, maxw, max_lines=3):
    """助詞や句読点のあとで区切り、行の長さがなるべくそろう折り返し（サムネ用）"""
    import itertools
    cuts = [i + 1 for i, ch in enumerate(text[:-1]) if ch in BREAK_AFTER and text[i + 1] not in "、。」）？！"]
    best = None
    for n in range(1, max_lines + 1):
        for combo in itertools.combinations(cuts, n - 1):
            idx = (0,) + combo + (len(text),)
            lines = [text[a:b] for a, b in zip(idx, idx[1:])]
            widths = [d.textlength(x, font=f) for x in lines]
            if max(widths) > maxw:
                continue
            score = max(widths) - min(widths)
            if best is None or score < best[0]:
                best = (score, lines)
        if best:
            return best[1]
    return wrap(d, text, f, maxw)

def base(label=None, header="漢字クイズ", band=INK):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    # 上部の帯
    d.rectangle([0, 0, W, 220], fill=band)
    centered(d, 62, header, font(SANS, 84), BG)
    if label:
        f = font(SANS_B, 46)
        tw = d.textlength(label, font=f)
        d.rounded_rectangle([(W - tw) / 2 - 36, 270, (W + tw) / 2 + 36, 360], 45, fill=ACCENT)
        centered(d, 278, label, f, (255, 255, 255))
    # 下部クレジット（ショートのUIに隠れにくい位置）
    centered(d, 1500, "音声：Open JTalk", font(SANS_B, 30), SUB)
    return im, d

def kanji_block(d, kanji, y, size):
    f = font(SERIF, size)
    while d.textlength(kanji, font=f) > W - 300:
        size -= 20; f = font(SERIF, size)
    # 白いカード
    d.rounded_rectangle([90, y - 40, W - 90, y + size + 80], 48, fill=CARD)
    centered(d, y, kanji, f, INK)

def two_tone(d, y, parts, size):
    """色違いの文字を1行に並べて中央ぞろえ。parts=[(文字, 色), ...]"""
    f = font(SANS, size)
    total = sum(d.textlength(t, font=f) for t, _ in parts)
    while total > W - 100:
        size -= 6; f = font(SANS, size)
        total = sum(d.textlength(t, font=f) for t, _ in parts)
    x = (W - total) / 2
    for t, c in parts:
        d.text((x, y), t, font=f, fill=c)
        x += d.textlength(t, font=f)

def pill(d, y, text, size, fill, color):
    f = font(SANS_B, size)
    while d.textlength(text, font=f) > W - 240:
        size -= 4; f = font(SANS_B, size)
    tw = d.textlength(text, font=f)
    d.rounded_rectangle([(W - tw) / 2 - 44, y, (W + tw) / 2 + 44, y + size + 44], (size + 44) // 2, fill=fill)
    centered(d, y + 14, text, f, color)

def scene_intro(q):
    """サムネも兼ねる最初の画面：第1問の漢字を大きく"""
    im, d = base()
    two_tone(d, 450, [("この漢字、", INK), ("読める？", ACCENT)], 104)
    kanji = q["questions"][0]["kanji"]
    size = 400
    f = font(SERIF, size)
    while d.textlength(kanji, font=f) > W - 300:
        size -= 20; f = font(SERIF, size)
    top, bottom = 610, 1210
    d.rounded_rectangle([80, top, W - 80, bottom], 60, fill=CARD, outline=INK, width=8)
    bb = d.textbbox((0, 0), kanji, font=f)
    d.text(((W - (bb[0] + bb[2])) / 2, (top + bottom) / 2 - (bb[1] + bb[3]) / 2), kanji, font=f, fill=INK)
    pill(d, 1250, q["title"], 58, INK, BG)
    centered(d, 1375, f"全{len(q['questions'])}問・答えは動画で", font(SANS_B, 54), ACCENT)
    return im

def scene_ask(qq, n, total, count=None):
    im, d = base(f"第{n}問 / {total}")
    kanji_block(d, qq["kanji"], 470, 300)
    centered(d, 940, "ヒント：" + qq["hint"], font(SANS_B, 54), SUB)
    if count is not None:
        cx, cy, r = W // 2, 1210, 130
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ACCENT)
        f = font(SANS, 170)
        s = str(count)
        bb = d.textbbox((0, 0), s, font=f)
        d.text((cx - (bb[0] + bb[2]) / 2, cy - (bb[1] + bb[3]) / 2), s, font=f, fill=(255, 255, 255))
    else:
        centered(d, 1150, "読めたらコメントへ！", font(SANS_B, 56), INK)
    return im

def scene_answer(qq, n, total):
    im, d = base(f"第{n}問 / {total}")
    kanji_block(d, qq["kanji"], 430, 200)
    centered(d, 770, "正解は…", font(SANS_B, 60), SUB)
    size = 160
    f = font(SANS, size)
    while d.textlength(qq["answer"], font=f) > W - 200:
        size -= 10; f = font(SANS, size)
    centered(d, 850 + (160 - size) // 2, qq["answer"], f, ACCENT)
    # 豆知識
    ft = font(SANS_B, 46)
    lines = wrap(d, qq["trivia"], ft, W - 260)
    top = 1110
    d.rounded_rectangle([90, top, W - 90, top + 90 + 66 * len(lines)], 36, fill=CARD, outline=ACCENT, width=5)
    d.text((130, top + 24), "豆知識", font=font(SANS, 40), fill=ACCENT)
    for i, ln in enumerate(lines):
        d.text((130, top + 80 + 66 * i), ln, font=ft, fill=INK)
    return im

def scene_outro(q):
    im, d = base()
    centered(d, 560, "何問わかった？", font(SANS, 120), INK)
    centered(d, 760, "コメントで教えてね", font(SANS_B, 72), ACCENT)
    y = 940
    for qq in q["questions"]:
        centered(d, y, f"{qq['kanji']} ＝ {qq['answer']}", font(SANS_B, 64), INK)
        y += 100
    return im


# ================= 雑学クイズ（3択） =================
ZBAND = (20, 74, 92)
LETTERS = ["A", "B", "C"]
LETTERS_VOICE = ["エー", "ビー", "シー"]
MUTED = (236, 229, 216)

def zbase(label=None):
    return base(label, header="雑学クイズ", band=ZBAND)

def fit(d, text, path, size, maxw, step=4):
    f = font(path, size)
    while d.textlength(text, font=f) > maxw and size > 20:
        size -= step; f = font(path, size)
    return f

def draw_question(d, text, top, size=62, line=86):
    f = font(SANS, size)
    lines = wrap(d, text, f, W - 260)
    h = 60 + line * len(lines)
    d.rounded_rectangle([90, top, W - 90, top + h], 44, fill=CARD)
    for i, ln in enumerate(lines):
        centered(d, top + 26 + line * i, ln, f, INK)
    return top + h

def draw_choices(d, qq, top, reveal=False, row=108, gap=22):
    for i, c in enumerate(qq["choices"]):
        y = top + i * (row + gap)
        correct = reveal and i == qq["answer"]
        faded = reveal and not correct
        fill = ACCENT if correct else (MUTED if faded else CARD)
        tcol = (255, 255, 255) if correct else (SUB if faded else INK)
        d.rounded_rectangle([90, y, W - 90, y + row], 54, fill=fill,
                            outline=None if (correct or faded) else (222, 210, 190), width=4)
        cx, cy, r = 160, y + row // 2, 36
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255) if correct else (ZBAND if not faded else (200, 192, 180)))
        fl = font(SANS, 44)
        bb = d.textbbox((0, 0), LETTERS[i], font=fl)
        d.text((cx - (bb[0] + bb[2]) / 2, cy - (bb[1] + bb[3]) / 2), LETTERS[i], font=fl,
               fill=ACCENT if correct else (255, 255, 255))
        fc = fit(d, c, SANS_B, 50, W - 90 - 230)
        bb = d.textbbox((0, 0), c, font=fc)
        d.text((220, cy - (bb[1] + bb[3]) / 2), c, font=fc, fill=tcol)
    return top + 3 * row + 2 * gap

def scene_z_intro(q):
    """サムネも兼ねる最初の画面：第1問の問題文を大きく"""
    im, d = zbase()
    two_tone(d, 450, [("知ってたら", INK), ("話のネタ！", ACCENT)], 100)
    text = q["questions"][0]["q"]
    size = 92
    while True:
        f = font(SANS, size)
        lines = balanced_wrap(d, text, f, W - 260)
        if len(lines) <= 2 or (len(lines) == 3 and size <= 80) or size <= 60:
            break
        size -= 6
    line = int(size * 1.35)
    top, bottom = 610, 1210
    d.rounded_rectangle([80, top, W - 80, bottom], 60, fill=CARD, outline=ZBAND, width=8)
    y0 = (top + bottom) / 2 - line * len(lines) / 2 - 55
    for i, ln in enumerate(lines):
        centered(d, y0 + line * i, ln, f, INK)
    # A・B・C の丸
    fl = font(SANS, 54)
    for i, L in enumerate(LETTERS):
        cx, cy, r = W / 2 + (i - 1) * 150, bottom - 95, 46
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ZBAND)
        bb = d.textbbox((0, 0), L, font=fl)
        d.text((cx - (bb[0] + bb[2]) / 2, cy - (bb[1] + bb[3]) / 2), L, font=fl, fill=(255, 255, 255))
    pill(d, 1250, q["title"], 58, ZBAND, BG)
    centered(d, 1375, f"3択クイズ 全{len(q['questions'])}問", font(SANS_B, 54), ACCENT)
    return im

def scene_z_ask(qq, n, total, count=None):
    im, d = zbase(f"第{n}問 / {total}")
    y = draw_question(d, qq["q"], 410)
    y = draw_choices(d, qq, y + 50)
    if count is not None:
        cx, cy, r = W // 2, y + 140, 95
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ACCENT)
        f = font(SANS, 130)
        bb = d.textbbox((0, 0), str(count), font=f)
        d.text((cx - (bb[0] + bb[2]) / 2, cy - (bb[1] + bb[3]) / 2), str(count), font=f, fill=(255, 255, 255))
    else:
        centered(d, y + 70, "A・B・C、どれ？", font(SANS_B, 56), INK)
    return im

def scene_z_answer(qq, n, total):
    im, d = zbase(f"第{n}問 / {total}")
    y = draw_question(d, qq["q"], 400, size=48, line=66)
    y = draw_choices(d, qq, y + 36, reveal=True, row=96, gap=18)
    ft = font(SANS_B, 42)
    lines = wrap(d, qq["explain"], ft, W - 260)
    top = y + 40
    d.rounded_rectangle([90, top, W - 90, top + 84 + 60 * len(lines)], 36, fill=CARD, outline=ZBAND, width=5)
    d.text((130, top + 22), "話のネタ", font=font(SANS, 38), fill=ZBAND)
    for i, ln in enumerate(lines):
        d.text((130, top + 74 + 60 * i), ln, font=ft, fill=INK)
    return im

def scene_z_outro(q):
    im, d = zbase()
    centered(d, 520, "何問わかった？", font(SANS, 120), INK)
    centered(d, 710, "コメントで教えてね", font(SANS_B, 72), ACCENT)
    y = 900
    for i, qq in enumerate(q["questions"], 1):
        centered(d, y, f"第{i}問の答え：{LETTERS[qq['answer']]}", font(SANS_B, 60), INK)
        y += 95
    return im

def build_z(q):
    scenes = []
    total = len(q["questions"])
    v = tts(q.get("intro_voice", f"知ってたら話のネタになる、雑学クイズ。{q['title']}、{total}問です。"))
    scenes.append((scene_z_intro(q), len(v) / SR + 0.5, v))
    for i, qq in enumerate(q["questions"], 1):
        cv = qq.get("choices_voice", qq["choices"])
        parts = [tts(f"第{i}問。{qq.get('q_voice', qq['q'])}")]
        for L, c in zip(LETTERS_VOICE, cv):
            parts += [np.zeros(int(SR * 0.15), np.float32), tts(f"{L}、{c}。")]
        v = np.concatenate(parts)
        scenes.append((scene_z_ask(qq, i, total), len(v) / SR + 0.3, v))
        for c in (3, 2, 1):
            scenes.append((scene_z_ask(qq, i, total, c), 1.0, tone([660], 0.15)))
        a = qq["answer"]
        v = np.concatenate([chime(), tts(f"正解は、{LETTERS_VOICE[a]}、{cv[a]}！"),
                            np.zeros(int(SR * 0.25), np.float32), tts(qq.get("explain_voice", qq["explain"]))])
        scenes.append((scene_z_answer(qq, i, total), len(v) / SR + 0.6, v))
    v = tts(q.get("outro_voice", "何問わかったか、コメントで教えてね。フォローすると、毎日話のネタが届きます。"))
    scenes.append((scene_z_outro(q), len(v) / SR + 1.0, v))
    return scenes

# ---------- 組み立て ----------
def build(q):
    """(画像, 秒数, 音声) のリストを返す"""
    if q.get("type") == "zatsugaku":
        return build_z(q)
    scenes = []
    total = len(q["questions"])
    v = tts(q.get("intro_voice", f"この漢字、読めますか？ {q['title']}、{total}問です。"))
    scenes.append((scene_intro(q), len(v) / SR + 0.5, v))
    for i, qq in enumerate(q["questions"], 1):
        v = tts(f"第{i}問。ヒントは、{qq['hint']}。")
        scenes.append((scene_ask(qq, i, total), len(v) / SR + 0.3, v))
        for c in (3, 2, 1):
            scenes.append((scene_ask(qq, i, total, c), 1.0, tone([660], 0.15)))
        v = np.concatenate([chime(), tts(f"正解は、{qq['answer']}！"),
                            np.zeros(int(SR * 0.25), np.float32), tts(qq.get("trivia_voice", qq["trivia"]))])
        scenes.append((scene_answer(qq, i, total), len(v) / SR + 0.6, v))
    v = tts(q.get("outro_voice", "何問わかったか、コメントで教えてね。フォローすると、毎日1本ずつ届きます。"))
    scenes.append((scene_outro(q), len(v) / SR + 1.0, v))
    return scenes

def encode(scenes, out):
    tmp = tempfile.mkdtemp()
    parts, audio = [], []
    for k, (im, dur, snd) in enumerate(scenes):
        frames = max(1, round(dur * FPS))
        dur = frames / FPS
        png = os.path.join(tmp, f"s{k}.png"); im.save(png)
        part = os.path.join(tmp, f"s{k}.mp4"); part_tmp = part[:-4] + ".tmp.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", png,
                        "-vf", f"format=yuv420p,loop=-1:1,trim=duration={dur}",
                        "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                        "-r", str(FPS), part_tmp], check=True)
        os.rename(part_tmp, part)
        parts.append(part)
        a = np.zeros(frames * SR // FPS, np.float32)
        a[:min(len(snd), len(a))] += snd[:len(a)]
        audio.append(a)
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{p}'\n" for p in parts)
    wav = os.path.join(tmp, "a.wav")
    pcm = (np.clip(np.concatenate(audio), -1, 1) * 32767).astype("<i2")
    import wave
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    vid = os.path.join(tmp, "v.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                    "-c", "copy", vid], check=True)
    out_tmp = out[:-4] + ".tmp.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", vid, "-i", wav, "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart",
                    out_tmp], check=True)
    os.rename(out_tmp, out)
    shutil.rmtree(tmp)

if __name__ == "__main__":
    q = json.load(open(sys.argv[1], encoding="utf-8"))
    out = sys.argv[2]
    if "--frames-only" in sys.argv:
        total = len(q["questions"])
        scene_intro(q).save("f_intro.png")
        scene_ask(q["questions"][2], 3, total, 2).save("f_ask.png")
        scene_answer(q["questions"][1], 2, total).save("f_answer.png")
        scene_outro(q).save("f_outro.png")
    else:
        encode(build(q), out)
        print("done", out)
