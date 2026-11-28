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

def base(label=None, progress=None):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    # 上部の帯
    d.rectangle([0, 0, W, 220], fill=INK)
    centered(d, 62, "漢字クイズ", font(SANS, 84), BG)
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

def scene_intro(q):
    im, d = base()
    centered(d, 520, "この漢字、", font(SANS, 120), INK)
    centered(d, 680, "読める？", font(SANS, 170), ACCENT)
    centered(d, 960, f"{q['title']}", font(SANS_B, 72), INK)
    centered(d, 1070, f"全{len(q['questions'])}問", font(SANS_B, 72), INK)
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

# ---------- 組み立て ----------
def build(q):
    """(画像, 秒数, 音声) のリストを返す"""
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
