"""横長（1920x1080）の長い総集編動画：漢字クイズ／雑学クイズ 30問。

  python3 make_long.py kanji|zatsugaku [出力.mp4]
    → 出力の mp4 と、同じ名前の .json（タイトル・概要欄・チャプター・使ったクイズID）

使うクイズ：投稿済み（posted.json）のうち、まだ総集編に使っていないものを古い順に10本（3問×10＝30問）。
総集編に使ったものは longlog.json に記録する（記録は run 時ではなく、投稿が成功したあと long_post.py が行う）。
声と ぷよみ は縦動画（make_video_puyomi.py）と同じ。
"""
import json
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np
from PIL import Image, ImageDraw

import make_video_puyomi as V
import puyomi
from make_video import chime, tone

ROOT = os.path.dirname(os.path.abspath(__file__))
W, H, FPS, SR = 1920, 1080, 30, V.SR
LONGLOG = os.path.join(ROOT, "longlog.json")
PER_VIDEO = int(os.environ.get("LONG_PER", "10"))          # クイズ（3問ずつ）を何本まとめるか
COUNT = 5               # 考える時間（秒）
CHAR = 230              # ぷよみの大きさ
CHAR_X, CHAR_G = 1700, 1040
F, MARU_K, MARU_B, SERIF = V.F, V.MARU_K, V.MARU_B, V.SERIF
COCOA, PINK, LAV, LAV_L, PINK_L, WHITE = V.COCOA, V.PINK, V.LAV, V.LAV_L, V.PINK_L, V.WHITE
GREEN = (90, 190, 130)

SERIES = {
    "kanji": {"bank": "quizzes.json", "name": "漢字クイズ",
              "title": "【漢字クイズ】難読漢字30問！全部読めたら天才【総集編 #{no}】",
              "lead": "難読漢字30問、全部読めるかな？"},
    "zatsugaku": {"bank": "zatsugaku.json", "name": "雑学クイズ",
                  "title": "【雑学クイズ】知ってたら自慢できる30問！何問わかる？【総集編 #{no}】",
                  "lead": "知ってたら自慢できる雑学30問、何問わかるかな？"},
}


def load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except FileNotFoundError:
        return d


# ---------------- 絵 ----------------
_BG = None


def bg():
    global _BG
    if _BG is None:
        im = Image.new("RGB", (W, H), V.PINK_BG)
        d = ImageDraw.Draw(im)
        for row, y in enumerate(range(0, H + 110, 110)):
            for x in range(-110 + (row % 2) * 55, W + 110, 110):
                d.ellipse([x - 10, y - 10, x + 10, y + 10], fill=V.DOT)
        _BG = im
    return _BG.copy()


def pill(d, x, y, text, size, fill, color, pad=26):
    f = F(MARU_K, size)
    w = d.textlength(text, font=f)
    d.rounded_rectangle([x, y, x + w + pad * 2, y + size + pad], radius=(size + pad) // 2, fill=fill)
    d.text((x + pad, y + pad / 2 - size * 0.08), text, font=f, fill=color)
    return x + w + pad * 2


def fit(d, text, path, size, maxw):
    f = F(path, size)
    while d.textlength(text, font=f) > maxw and size > 24:
        size -= 4
        f = F(path, size)
    return f


def wrap(d, text, f, maxw):
    lines, cur = [], ""
    for ch in text:
        if d.textlength(cur + ch, font=f) > maxw and cur:
            if ch in "、。！？」）":
                cur += ch
                continue
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def header(d, s, n, total):
    x = pill(d, 50, 36, s["name"] + " 総集編", 44, PINK, WHITE)
    if n:
        pill(d, x + 20, 36, f"第{n}問 / {total}", 44, WHITE, COCOA)
    # 進み具合のバー
    d.rounded_rectangle([50, H - 34, W - 50, H - 18], radius=8, fill=(255, 236, 242))
    if n:
        d.rounded_rectangle([50, H - 34, 50 + (W - 100) * n / total, H - 18], radius=8, fill=PINK)


def card(d, box):
    d.rounded_rectangle(box, radius=40, fill=WHITE, outline=COCOA, width=6)


def bubble(d, text):
    if not text:
        return
    f = F(MARU_B, 40)
    lines = wrap(d, text, f, 430)[:3]
    x1, y2 = 1080, 760
    h = 40 + 54 * len(lines)
    d.rounded_rectangle([x1, y2 - h, x1 + 490, y2], radius=30, fill=WHITE, outline=COCOA, width=4)
    d.polygon([(x1 + 400, y2 - 4), (x1 + 470, y2 + 50), (x1 + 450, y2 - 4)], fill=WHITE)
    for i, ln in enumerate(lines):
        d.text((x1 + 30, y2 - h + 22 + i * 54), ln, font=f, fill=COCOA)


def countdown(d, k):
    cx, cy, r = 1720, 230, 90
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=PINK if k <= 2 else LAV, outline=WHITE, width=8)
    f = F(MARU_K, 120)
    t = str(k)
    d.text((cx - d.textlength(t, font=f) / 2, cy - 78), t, font=f, fill=WHITE)


# 漢字
def k_frame(s, qq, n, total, stage, k=None, say=None):
    im = bg()
    d = ImageDraw.Draw(im)
    header(d, s, n, total)
    card(d, [90, 140, 1060, 880])
    kj = qq["kanji"]
    if stage == "answer":
        f = fit(d, kj, SERIF, 250 if len(kj) <= 2 else 200, 880)
        d.text((575 - d.textlength(kj, font=f) / 2, 165), kj, font=f, fill=COCOA)
    else:
        f = fit(d, kj, SERIF, 330 if len(kj) <= 2 else 260, 880)
        d.text((575 - d.textlength(kj, font=f) / 2, 200), kj, font=f, fill=COCOA)
    if stage == "ask":
        hf = F(MARU_B, 46)
        t = "ヒント：" + qq["hint"]
        d.text((575 - d.textlength(t, font=hf) / 2, 640), t, font=hf, fill=PINK)
        tf = F(MARU_K, 60)
        d.text((575 - d.textlength("なんて読む？", font=tf) / 2, 740), "なんて読む？", font=tf, fill=COCOA)
    else:
        af = fit(d, qq["answer"], MARU_K, 130, 880)
        d.text((575 - d.textlength(qq["answer"], font=af) / 2, 470), qq["answer"], font=af, fill=PINK)
        tf = F(MARU_B, 40)
        for i, ln in enumerate(wrap(d, qq.get("trivia", ""), tf, 860)[:3]):
            d.text((130, 670 + i * 56), ln, font=tf, fill=COCOA)
    if k:
        countdown(d, k)
    bubble(d, say)
    return im


# 雑学
def z_frame(s, qq, n, total, stage, k=None, say=None):
    im = bg()
    d = ImageDraw.Draw(im)
    header(d, s, n, total)
    card(d, [90, 140, 1060, 420])
    qf = F(MARU_K, 62)
    lines = wrap(d, qq["q"], qf, 880)[:3]
    y0 = 280 - len(lines) * 40
    for i, ln in enumerate(lines):
        d.text((575 - d.textlength(ln, font=qf) / 2, y0 + i * 80), ln, font=qf, fill=COCOA)
    cf = F(MARU_K, 54)
    for i, c in enumerate(qq["choices"]):
        y = 460 + i * 130
        right = stage == "answer" and i == qq["answer"]
        dim = stage == "answer" and not right
        d.rounded_rectangle([90, y, 1060, y + 110], radius=55,
                            fill=GREEN if right else ((246, 240, 244) if dim else WHITE),
                            outline=COCOA, width=4)
        d.ellipse([110, y + 15, 190, y + 95], fill=LAV if not right else WHITE)
        d.text((150 - d.textlength("ABC"[i], font=cf) / 2, y + 18), "ABC"[i], font=cf,
               fill=WHITE if not right else GREEN)
        d.text((220, y + 22), c, font=fit(d, c, MARU_K, 54, 800),
               fill=WHITE if right else ((190, 175, 185) if dim else COCOA))
    if stage == "answer":
        ef = F(MARU_B, 36)
        lines = wrap(d, qq["explain"], ef, 960)[:3]
        d.rounded_rectangle([90, 860, 1060, 870 + 52 * len(lines) + 20], radius=24, fill=(255, 250, 230))
        for i, ln in enumerate(lines):
            d.text((116, 878 + i * 52), ln, font=ef, fill=COCOA)
    if k:
        countdown(d, k)
    bubble(d, say)
    return im


def title_frame(s, no, say=None):
    im = bg()
    d = ImageDraw.Draw(im)
    card(d, [140, 150, 1480, 860])
    f1 = F(MARU_K, 70)
    t1 = s["name"] + " 総集編 #" + str(no)
    d.text((810 - d.textlength(t1, font=f1) / 2, 230), t1, font=f1, fill=PINK)
    f2 = F(MARU_K, 150)
    t2 = "全30問"
    d.text((810 - d.textlength(t2, font=f2) / 2, 360), t2, font=f2, fill=COCOA)
    f3 = F(MARU_K, 64)
    t3 = "全部わかったら天才！" if s["name"] == "漢字クイズ" else "何問わかるかな？"
    d.text((810 - d.textlength(t3, font=f3) / 2, 600), t3, font=f3, fill=COCOA)
    f4 = F(MARU_B, 40)
    t4 = f"考える時間は{COUNT}秒。紙とペンを用意してね"
    d.text((810 - d.textlength(t4, font=f4) / 2, 730), t4, font=f4, fill=(150, 120, 135))
    bubble(d, say)
    return im


def outro_frame(s, say):
    im = bg()
    d = ImageDraw.Draw(im)
    card(d, [140, 150, 1480, 860])
    f = F(MARU_K, 96)
    for i, t in enumerate(["何問わかった？", "コメントで教えてね！"]):
        d.text((810 - d.textlength(t, font=f) / 2, 260 + i * 150), t, font=f, fill=COCOA)
    f2 = F(MARU_K, 56)
    t = "毎日ショートでクイズ配信中　チャンネル登録してね"
    d.text((810 - d.textlength(t, font=fit(d, t, MARU_K, 56, 1240)) / 2, 640), t,
           font=fit(d, t, MARU_K, 56, 1240), fill=PINK)
    bubble(d, say)
    return im


# ---------------- 音 ----------------
def tick():
    return tone([1400], 0.08, 0.25)


def cat(*xs):
    return np.concatenate([x for x in xs if x is not None and len(x)])


def sil(t):
    return np.zeros(int(SR * t), np.float32)


# ---------------- 組み立て ----------------
def plan(kind):
    s = SERIES[kind]
    bank = {q["id"]: q for q in load(os.path.join(ROOT, s["bank"]), [])}
    used = {i for e in load(LONGLOG, []) for i in e["quiz_ids"]}
    posted = [i for i in load(os.path.join(ROOT, "posted.json"), []) if i in bank and i not in used]
    if len(posted) < PER_VIDEO:
        return None
    ids = posted[:PER_VIDEO]
    no = 1 + sum(1 for e in load(LONGLOG, []) if e["kind"] == kind)
    return s, no, ids, [qq for i in ids for qq in bank[i]["questions"]]


def build(kind):
    """scenes: [(画像, 音声, 長さ秒, 区切り名 or None)]"""
    p = plan(kind)
    if not p:
        return None
    s, no, ids, qs = p
    total = len(qs)
    scenes = []
    a = V.tts(f"{s['name']}、総集編！{s['lead']}考える時間は{COUNT}秒。それじゃあ、いくよ！")
    scenes.append((title_frame(s, no), a, len(a) / SR + 0.6, "オープニング"))
    fr = k_frame if kind == "kanji" else z_frame
    for n, qq in enumerate(qs, 1):
        chap = f"第{n}〜{min(n + 4, total)}問" if (n - 1) % 5 == 0 else None
        if kind == "kanji":
            ask = V.tts(f"第{n}問。これ、なんて読む？")
            hint = V.tts("ヒント。" + qq["hint"])
            ans = cat(V.tts("正解は、" + qq["answer"] + "！"), sil(0.2), V.tts(qq.get("trivia_voice") or qq.get("trivia", ""), "calm"))
        else:
            cv = qq.get("choices_voice") or qq["choices"]
            ask = V.tts(f"第{n}問。{qq.get('q_voice') or qq['q']}"
                        + "".join(f"{['エー', 'ビー', 'シー'][i]}、{c}。" for i, c in enumerate(cv)))
            hint = None
            ans = cat(V.tts(f"正解は、{['エー', 'ビー', 'シー'][qq['answer']]}、{cv[qq['answer']]}！"), sil(0.2),
                      V.tts(qq.get("explain_voice") or qq["explain"], "calm"))
        scenes.append((fr(s, qq, n, total, "ask", say=None), ask, len(ask) / SR + 0.3, chap))
        for k in range(COUNT, 0, -1):
            au = tick()
            if hint is not None and k == COUNT:
                au = cat(hint)
                au[:len(tick())] += tick()[:len(au)]
            scenes.append((fr(s, qq, n, total, "ask", k=k), au, 1.0 if len(au) / SR <= 1.0 else len(au) / SR, None))
        ans = cat(chime(), sil(0.1), ans)
        scenes.append((fr(s, qq, n, total, "answer"), ans, len(ans) / SR + 0.7, None))
    a = V.tts("何問わかったかな？コメントで教えてね！毎日ショートでもクイズを出してるから、チャンネル登録してね。またね！")
    scenes.append((outro_frame(s, None), a, len(a) / SR + 1.0, "エンディング"))
    return s, no, ids, scenes


def encode(scenes, out):
    tmp = tempfile.mkdtemp()
    wav = os.path.join(tmp, "a.wav")
    audios = []
    for im, a, dur, _ in scenes:
        n = max(1, round(dur * FPS))
        b = np.zeros(n * SR // FPS, np.float32)
        b[:min(len(a), len(b))] += a[:len(b)]
        audios.append(b)
    pcm = (np.clip(np.concatenate(audios), -1, 1) * 32767).astype("<i2")
    with wave.open(wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav, "-map", "0:v", "-map", "1:a",
                             "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-tune", "animation",
                             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-shortest",
                             "-movflags", "+faststart", out[:-4] + ".tmp.mp4"], stdin=subprocess.PIPE)
    qfont = F(MARU_K, 140)
    t = 0.0
    for (im, a, dur, _), au in zip(scenes, audios):
        n = len(au) * FPS // SR
        env = V._envelope(au, n)
        base = im.convert("RGB")
        talking = np.any(env > 0)
        for f in range(n):
            frame = base.copy()
            sp = puyomi.draw(t, "talk" if talking else "think", float(env[f]) if talking else 0.0, CHAR, qfont=qfont)
            frame.paste(sp, (int(CHAR_X - sp.width / 2), int(CHAR_G - sp.height + CHAR * 0.25)), sp)
            proc.stdin.write(frame.tobytes())
            t += 1 / FPS
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    os.replace(out[:-4] + ".tmp.mp4", out)
    return [(sum(len(x) for x in audios[:i]) / SR, scenes[i][3]) for i in range(len(scenes)) if scenes[i][3]]


def mmss(t):
    t = int(t)
    return f"{t // 60}:{t % 60:02d}"


def main():
    kind = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else f"docs/videos/long_{kind}.mp4"
    r = build(kind)
    if not r:
        print(f"{kind}: 総集編に使える投稿済みクイズが足りません")
        sys.exit(2)
    s, no, ids, scenes = r
    chaps = encode(scenes, out)
    title = s["title"].format(no=no)
    desc = (f"{s['lead']}\nショートで出したクイズ30問をまとめました。考える時間は{COUNT}秒です。\n\n"
            + "\n".join(f"{mmss(t)} {name}" for t, name in chaps)
            + f"\n\n毎日ショートでクイズを出しています。チャンネル登録してね！\n\n"
            + "#クイズ #" + s["name"] + " #雑学 #脳トレ\n\n" + V.credit())
    meta = {"kind": kind, "no": no, "quiz_ids": ids, "title": title, "description": desc,
            "duration": sum(round(x[2] * FPS) for x in scenes) / FPS}
    json.dump(meta, open(out[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(meta, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
