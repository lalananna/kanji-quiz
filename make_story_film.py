#!/usr/bin/env python3
"""世界の泣ける実話：映画風の横長本編（1920x1080・上下黒帯 2.39:1）を作る。
- 映像：Pixabay の実写（px）と、当時の写真（wm：全体を見せ、背景はぼかし、左下に注記）
- 声：AivisSpeech「阿井田 茂 / Heavy」を映画ナレーション品質に整音（響きなし）
- 音楽：story/sNNN_music.json の割り当て（Scott Buckley, CC BY 4.0）。声の下では自動で下げる
- 文字：明朝体（Shippori Mincho）。字幕は下の黒帯、章は日付と場所の表示
使い方: python3 make_story_film.py story/s001_film.json out/s001_film.mp4
"""
import io, json, os, re, subprocess, sys, tempfile, urllib.parse, urllib.request, wave

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import make_story_real as R

ROOT = os.path.dirname(os.path.abspath(__file__))
W, H, FPS, SR = 1920, 1080, 30, 48000
BAR = 138                       # 2.39:1 の黒帯
XF = 0.8                        # カットの重ね（ゆっくり）
GAP = 0.9                       # 文と文のあいだ
AIVIS = os.environ.get("AIVIS_URL", "http://127.0.0.1:10101")
VOICE = ("阿井田 茂", "Heavy")
FONT = lambda w, s: ImageFont.truetype(os.path.join(ROOT, "fonts", f"ShipporiMincho-{w}.ttf"), s)
# 音声合成の出力には高い音域に「サー」というノイズがある（2026-12-28 調査）。
# ノイズを先に取ってから整える：ノイズ除去 → 11kHz より上を切る → EQ → 圧縮（ノイズを持ち上げない設定）
# 2026-12-30：英語版（FILM_LANG=en）。画面の文字・字幕・声・説明文をすべて英語にする
EN = os.environ.get("FILM_LANG") == "en"
EN_VOICE = os.environ.get("EN_VOICE", "bm_george")
EN_CHAIN = ("highpass=f=60,equalizer=f=120:t=q:w=1:g=2,equalizer=f=4500:t=q:w=1.5:g=-2,"
            "deesser=i=0.5,acompressor=threshold=-20dB:ratio=2.5:attack=10:release=200:makeup=2,alimiter=limit=0.95")
SLOW = 0.82           # 演出：山場の行（"slow": true）はゆっくり語る
HOOK_T = 2.6          # 縦の冒頭に題名を出す秒数（1.0秒のコマをインスタの表紙にする）
# 2026-12-29 追記：話している最中にも「ザー」が残った（命のビザ・檻の中の青年）。声の倍音の間を埋める息のような音。
# 7kHz より上を切り、4.5kHz 付近を少し下げ、歯擦音を強めに抑えると、倍音の間の雑音が約10dB 減る（tools/voice_noise_test2.py）
FILM_VOICE = ("afftdn=nr=18:nf=-50:tn=1,lowpass=f=7000:p=2,lowpass=f=7000:p=2,highpass=f=65,"
              "equalizer=f=120:t=q:w=0.8:g=3,equalizer=f=320:t=q:w=1.2:g=-3,equalizer=f=4500:t=q:w=1.0:g=-3,"
              "deesser=i=0.7:m=0.5:f=0.5,agate=threshold=0.008:ratio=3:attack=5:release=120,"
              "acompressor=threshold=-22dB:ratio=2.5:attack=10:release=200:makeup=2,alimiter=limit=0.95")


# ───────── 声 ─────────
def _req(path, data=None, method="GET"):
    r = urllib.request.Request(AIVIS + path, data=data, method=method, headers={"Content-Type": "application/json"} if data else {})
    return urllib.request.urlopen(r, timeout=900).read()


def speaker_id():
    for s in json.loads(_req("/speakers")):
        if s["name"] == VOICE[0]:
            return next(x["id"] for x in s["styles"] if x["name"] == VOICE[1])
    raise RuntimeError("声のモデルが入っていません: " + VOICE[0])


def tts(text, sid, pitch=0.0, inton=0.7, speed=0.92, denoise=False):
    if os.environ.get("FAKE_TTS"):
        return np.zeros(int(SR * len(text) / 6), np.float32)
    q = json.loads(_req(f"/audio_query?text={urllib.parse.quote(text)}&speaker={sid}", data=b"", method="POST"))
    tts.moras = "".join(m["text"] for ap in q["accent_phrases"] for m in ap["moras"])
    q.update(speedScale=speed, intonationScale=inton, tempoDynamicsScale=0.85, pitchScale=pitch,
             prePhonemeLength=0.05, postPhonemeLength=0.05, outputSamplingRate=44100)   # 抑揚を抑えて落ち着いた語りに
    w = _req(f"/synthesis?speaker={sid}", data=json.dumps(q).encode(), method="POST")
    with wave.open(io.BytesIO(w)) as wf:
        sr = wf.getframerate()
        x = np.frombuffer(wf.readframes(wf.getnframes()), "<i2").astype(np.float32) / 32768
        if wf.getnchannels() == 2:
            x = x.reshape(-1, 2).mean(1)
    if sr != SR:
        x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-",
                                          "-af", f"aresample={SR}:resampler=soxr:precision=28", "-f", "f32le", "-"],
                                         input=x.astype(np.float32).tobytes(), capture_output=True, check=True).stdout, np.float32).copy()
    if denoise:                                  # 前後の静かな所で雑音の形を測って、話している間の「サー」も消す
        x = denoise_ss(x)
    nz = np.where(np.abs(x) > 0.01)[0]          # 前後の無音を詰める（間は台本で決める）
    if len(nz):
        x = x[max(0, nz[0] - int(SR * 0.03)): nz[-1] + int(SR * 0.12)]
    return x / (np.abs(x).max() or 1) * 0.8


def f0_median(x, sr=None):
    """声の高さ（中央値 Hz）。無声・小さい所は除く"""
    sr = sr or SR
    y = x[::2]; r = sr // 2                      # 24kHz で十分
    fr, out = 1024, []
    for i in range(0, len(y) - fr, 384):
        s_ = y[i:i + fr]
        if np.sqrt(np.mean(s_ ** 2)) < 0.03: continue
        ac = np.correlate(s_, s_, "full")[fr - 1:]
        lo, hi = r // 300, r // 60
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] > 0.3 * ac[0]: out.append(r / k)
    return float(np.median(out)) if out else 0.0


def synth_all(lines, sid, qa_dir=None):
    """全行を読ませ、声の高さを測る。本文の中央値より 12% 以上高い行は、高さと抑揚を下げて読み直す"""
    res = []
    for ln in lines:
        a = tts(ln.get("voice") or ln["say"], sid, speed=SLOW if ln.get("slow") else 0.92)
        res.append({"a": a, "f0": 0.0 if sid is None else f0_median(a), "moras": getattr(tts, "moras", ""), "fix": ""})
    if sid is not None:
        base = float(np.median([r["f0"] for r in res if r["f0"]]))
        for i, (ln, r) in enumerate(zip(lines, res)):
            for pitch, inton in ((-0.03, 0.6), (-0.06, 0.5), (-0.09, 0.45), (-0.12, 0.4), (-0.15, 0.35), (-0.18, 0.3)):
                if r["f0"] <= base * 1.12: break
                a = tts(ln.get("voice") or ln["say"], sid, pitch, inton, speed=SLOW if ln.get("slow") else 0.92)
                f = f0_median(a)
                ratio = len(a) / max(1, len(r["a"]))
                rms = float(np.sqrt(np.mean(a ** 2))) if len(a) else 0.0
                print(f"  声が高い行 {i}: {r['f0']:.0f}Hz → 読み直し {f:.0f}Hz（基準 {base:.0f}Hz）長さ比 {ratio:.2f}", flush=True)
                if f > 60 and 0.8 <= ratio <= 1.25 and rms > 0.02 and f < r["f0"]:   # 壊れた音（無音・短すぎ）は使わない
                    r.update(a=a, f0=f, fix=f"pitch{pitch} inton{inton}")
            # それでも高い行は、長さを変えずに音の高さだけ少し下げる（最後の手段）
        for i, r in enumerate(res):
            if r["f0"] > base * 1.10:
                k = min(1.3, r["f0"] / (base * 1.05))   # 短い問いかけ（お元気でしたか）は上がりやすい
                y = ff_filter(r["a"], f"asetrate={int(SR / k)},aresample={SR},atempo={k:.4f}")
                f = f0_median(y)
                print(f"  声の高さを下げる 行{i}: {r['f0']:.0f}Hz → {f:.0f}Hz", flush=True)
                if f > 60 and f < r["f0"]:
                    r.update(a=y.astype(np.float32), f0=f, fix=(r["fix"] + " shift").strip())
        if qa_dir:
            os.makedirs(qa_dir, exist_ok=True)
            for i, r in enumerate(res):
                write_wav(os.path.join(qa_dir, f"line_{i:03d}.wav"), r["a"])
            json.dump({"base_f0": base, "lines": [{"i": i, "voice": ln.get("voice") or ln["say"], "sub": ln.get("sub", ln["say"]),
                       "f0": r["f0"], "moras": r["moras"], "fix": r["fix"]} for i, (ln, r) in enumerate(zip(lines, res))]},
                      open(os.path.join(qa_dir, "lines.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return [r["a"] for r in res]



def synth_en(lines):
    """英語版の声（Kokoro, Apache-2.0）。24kHz で作り、本編の 48kHz に直す"""
    from kokoro import KPipeline
    pipe = KPipeline(lang_code="b" if EN_VOICE.startswith("b") else "a")
    res = []
    for ln in lines:
        a = np.concatenate([np.asarray(r.audio, np.float32) for r in pipe(ln["en_voice"], voice=EN_VOICE, speed=0.8 if ln.get("slow") else 0.9)])
        p = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", "24000", "-ac", "1", "-i", "-", "-ar", str(SR),
                            "-f", "f32le", "-ac", "1", "-"], input=a.tobytes(), capture_output=True, check=True)
        res.append(np.frombuffer(p.stdout, np.float32).copy())
    return res


def to_english(ep, lines):
    """台本を英語版に置き換える。英訳がない文字があれば止める"""
    miss = []
    def T(jp):
        if not jp: return jp
        e = TR(ep, jp)
        if not e: miss.append(jp)
        return e or jp
    for ln in lines:
        if not ln.get("en"):
            miss.append(ln["say"])
        ln["en_voice"] = ln.get("en", "")
        for _k, _v in ((ep.get("_enfile") or {}).get("voice") or {}).items():   # 英語の声だけ読み方を直す（字幕はそのまま）2027-01-01
            ln["en_voice"] = ln["en_voice"].replace(_k, _v)
        ln["sub"] = ln.get("en", "")
        ln["en"] = ""
        if ln.get("chapter"):
            num, name, place = (ln["chapter"].split("|") + ["", "", ""])[:3]
            ln["_chap_jp"] = ln["chapter"]
            ln["chapter"] = f"{chap_en(num) if num else ''}|{T(name)}|{T(place)}"
        for sh in ln.get("shots", []):
            if sh.get("label") and not sh.get("_en"):
                sh["label"] = T(sh["label"]); sh["_en"] = 1
    ef = ep.get("_enfile") or {}
    if ep.get("format") != "short":             # 本編の題名は英訳ファイルの YouTube 用の題名から
        ep["title"] = ef.get("title", "").split(" | ")[0] or T(ep["title"])
        ep["tagline_en"] = ef.get("head", "") + ("\n\n" + ef["question"] if ef.get("question") else "")
    for k in ("film_title", "film_subtitle") + (("title",) if ep.get("format") == "short" else ()):
        if ep.get(k): ep[k] = T(ep[k])
    ep["series"] = "Heartbreaking True Stories"
    ep["credits"] = ["Heartbreaking True Stories", "Music　Scott Buckley (CC BY 4.0)", "Narration　Kokoro TTS"]
    if miss:
        sys.exit("英語版：英訳がない文字 " + " / ".join(miss[:10]))
    ep["_screen"] = {}


def denoise_ss(x, over=2.0, floor_db=-28.0):
    """音声合成の出力に、話している間もずっと乗っている「サー」（一定の雑音）を引き算で消す（2026-12-29）。
    文の前後と息つぎの静かな所から雑音の形を測り、全体から引く。"""
    import numpy as _np
    N, H = 1024, 256
    if len(x) < N * 4:
        return x
    n0 = len(x)
    x = _np.concatenate([_np.zeros(N), x, _np.zeros(N)])   # 端で音が大きくならないように
    win = _np.hanning(N)
    fr = [_np.fft.rfft(x[i:i + N] * win) for i in range(0, len(x) - N, H)]
    P = _np.array([_np.abs(f) ** 2 for f in fr])
    e = 10 * _np.log10(P.sum(1) + 1e-12)
    inner = e[8:-8] if len(e) > 24 else e
    q = P[8:-8][inner < _np.percentile(inner, 12)] if len(e) > 24 else P[e < _np.percentile(e, 12)]                 # いちばん静かな所＝雑音だけの所
    if len(q) < 3:
        return x
    noise = q.mean(0)
    fl = 10 ** (floor_db / 10)
    y = _np.zeros(len(x) + N)
    wsum = _np.zeros(len(x) + N)
    for k, f in enumerate(fr):
        p = _np.abs(f) ** 2
        g = _np.maximum(1 - over * noise / (p + 1e-12), fl)
        g = _np.sqrt(g)
        y[k * H:k * H + N] += _np.fft.irfft(f * g, N) * win
        wsum[k * H:k * H + N] += win ** 2
    y = y[:len(x)] / _np.maximum(wsum[:len(x)], 1e-3)
    return y[N:N + n0].astype(_np.float32)

def ff_filter(x, af):
    t = tempfile.mkdtemp()
    a, b = os.path.join(t, "a.wav"), os.path.join(t, "b.wav")
    write_wav(a, x)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", a, "-af", af, "-ar", str(SR), "-ac", "1", b], check=True)
    return read_wav(b)


def write_wav(fn, x):
    with wave.open(fn, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def read_wav(fn):
    with wave.open(fn) as w:
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768


def load_track(name, start, dur):
    fn = os.path.join(ROOT, "music", "full", name + ".mp3")
    x = np.frombuffer(subprocess.check_output(["ffmpeg", "-loglevel", "error", "-ss", str(start), "-i", fn, "-t", f"{dur + 1:.2f}",
                                               "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"]), np.int16).astype(np.float32) / 32768
    if len(x) < int(dur * SR):                  # 足りなければ曲の頭から続ける
        more = load_track(name, 0, dur - len(x) / SR) if len(x) > SR else np.zeros(int(dur * SR), np.float32)
        x = np.concatenate([x, more])
    return x[: int(dur * SR)]


# ───────── 文字 ─────────
def soft_text(lay, xy, txt, font, fill=(255, 255, 255, 255), anchor="mm", shadow=150):
    sh = Image.new("RGBA", lay.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((xy[0] + 2, xy[1] + 3), txt, font=font, fill=(0, 0, 0, shadow), anchor=anchor)
    lay.alpha_composite(sh.filter(ImageFilter.GaussianBlur(4)))
    ImageDraw.Draw(lay).text(xy, txt, font=font, fill=fill, anchor=anchor)


# 縦（ショート）の文字の安全な範囲：右側はアプリのボタン（高く評価・コメント・保存・共有）、
# 縦長のスマホでは左右も約100pxずつ切れる。文字は x=130〜830 に収める（2026-12-30 持ち主の指摘：英語ショートで字幕とボタンが重なった）
V_CX, V_MAXW = 480, 700


def v_sub(d, sub):
    """縦の字幕の行と文字の大きさ。日本語ははみ出すときまず文字を小さく（58→44）"""
    size = 50 if EN else 58
    base = sub.split("\n") if "\n" in sub else wrap(d, sub, FONT("SemiBold", size), V_MAXW if EN else 960)
    if EN:
        return base, FONT("SemiBold", size)
    while size > 44 and any(d.textlength(r, font=FONT("SemiBold", size)) > V_MAXW for r in base):
        size -= 2
    return base, FONT("SemiBold", size)


def wrap(d, txt, font, maxw):
    if EN:
        return wrap_en(d, txt, font, maxw)
    if "\n" in txt:                              # 台本で改行位置を決めた行
        return txt.split("\n")[:2]
    if d.textlength(txt, font=font) <= maxw:
        return [txt]
    best, bi = None, None
    for i in range(1, len(txt)):            # 読点や句点の後ろで、半分に近いところで折る
        if txt[i - 1] in "、。」　" or i == len(txt) // 2:
            score = abs(i - len(txt) / 2) - (8 if txt[i - 1] in "、。」　" else 0)
            if best is None or score < best:
                best, bi = score, i
    return [txt[:bi].rstrip("　"), txt[bi:].lstrip("　")]


def spaced(t):
    if EN or t.isascii():
        return t
    return " ".join(t)


def fit(txt, weight, size, maxw):
    """題名が画面からはみ出さない大きさにする（2026-12-30 s008：縦の題名「ニコラス・ウィントン」が切れた）"""
    f = FONT(weight, size)
    while size > 40 and f.getlength(txt) > maxw:
        size -= 4; f = FONT(weight, size)
    return f


KANSUJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def chap_en(num):
    """第三章 → Chapter 3"""
    m = re.match(r"第(.+)章", num or "")
    if not m: return ""
    k = m.group(1)
    n = (KANSUJI.get(k[0], 1) * 10 + KANSUJI.get(k[2], 0)) if len(k) > 1 and k[1] == "十" else (10 + KANSUJI.get(k[1], 0) if k[0] == "十" else KANSUJI.get(k, 0))
    return f"Chapter {n}" if n else ""


def TR(ep, jp):
    """画面の日本語の英訳（story/en/sNNN.json の screen）。"_on" は英語を入れる回かどうか"""
    m = ep.get("_screen") or {}
    if jp == "_on":
        return bool(m)
    return m.get(jp, "")


def fit_en(txt, size, maxw):
    """英語字幕：1行に収まる大きさにする"""
    f = FONT("Regular", size)
    while size > 20 and f.getlength(txt) > maxw:
        size -= 2; f = FONT("Regular", size)
    return f


def wrap_en(d, txt, font, maxw):
    """英語は単語の切れ目で折る"""
    rows, cur = [], ""
    for w_ in txt.split():
        t = (cur + " " + w_).strip()
        if d.textlength(t, font=font) > maxw and cur:
            rows.append(cur); cur = w_
        else:
            cur = t
    return rows + ([cur] if cur else [])


def layer(ep, ln, sub, card_k, kind, W=None, H=None, note="", en=""):
    W, H = W or globals()["W"], H or globals()["H"]
    if H > W:
        return layer_v(ep, ln, sub, card_k, kind, W, H, en)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    if note:
        soft_text(lay, (60, BAR / 2), ("Footage is illustrative" if EN else note + ("　Footage is illustrative" if TR(ep, "_on") else "")), FONT("Regular", 24), fill=(170, 170, 170, 255), anchor="lm", shadow=0)
    if sub and ln is not None and ln.get("big"):
        f = FONT("SemiBold", 66)
        rows = sub.split("\n") if "\n" in sub else wrap(d, sub, f, 1500)
        band = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(band).rectangle([0, H / 2 - 60 - 45 * len(rows), W, H / 2 + 60 + 45 * len(rows)], fill=(0, 0, 0, 150))
        lay.alpha_composite(band.filter(ImageFilter.GaussianBlur(50)))
        for i, t in enumerate(rows):
            soft_text(lay, (W / 2, H / 2 + (i - (len(rows) - 1) / 2) * 92), t, f, shadow=240)
        if en:                                  # 英語字幕（日本語の下、2026-12-30）
            soft_text(lay, (W / 2, H / 2 + (len(rows) - 1) / 2 * 92 + 78), en, fit_en(en, 36, 1700), fill=(225, 225, 225, 255), shadow=240)
    elif sub:
        f = FONT("Medium", 42)
        rows = wrap(d, sub, f, 1700)
        if en:                                  # 英語字幕を日本語の下に入れる。日本語は少し上へ
            ys = [H - BAR / 2 - 20] if len(rows) == 1 else [H - BAR / 2 - 58, H - BAR / 2 - 12]
            soft_text(lay, (W / 2, H - BAR / 2 + 32), en, fit_en(en, 30, 1760), fill=(205, 205, 205, 255), shadow=0)
        else:
            ys = [H - BAR / 2] if len(rows) == 1 else [H - BAR / 2 - 26, H - BAR / 2 + 28]
        for y, t in zip(ys, rows):
            soft_text(lay, (W / 2, y), t, f, shadow=0)
    if kind == "card" and card_k > 0:
        num, name, place = (ln["chapter"].split("|") + ["", "", ""])[:3]
        a = int(255 * card_k)
        if name:
            en_name, en_place = TR(ep, name), TR(ep, place)
            soft_text(lay, (W / 2, H / 2 - 95), spaced(num) + ("　" + chap_en(num) if en_name else ""), FONT("Regular", 34), fill=(222, 200, 160, a), shadow=230)
            soft_text(lay, (W / 2, H / 2), spaced(name), FONT("SemiBold", 96), fill=(255, 255, 255, a))
            if en_name:                         # 英語（2026-12-30）
                soft_text(lay, (W / 2, H / 2 + 82), en_name, fit_en(en_name, 40, W * 0.8), fill=(235, 225, 205, a), shadow=230)
            yl = H / 2 + (128 if en_name else 78)
            d.line([(W / 2 - 170, yl), (W / 2 + 170, yl)], fill=(222, 200, 160, a), width=1)
            soft_text(lay, (W / 2, yl + 44), place, FONT("Regular", 32), fill=(236, 236, 236, a), shadow=230)
            if en_place:
                soft_text(lay, (W / 2, yl + 86), en_place, FONT("Regular", 28), fill=(215, 215, 215, a), shadow=230)
        else:                                   # 冒頭：左下に日付と場所だけ
            band = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            en_place = TR(ep, place)
            ImageDraw.Draw(band).rectangle([0, H - BAR - (170 if en_place else 130), 900, H - BAR - 10], fill=(0, 0, 0, int(150 * card_k)))
            lay.alpha_composite(band.filter(ImageFilter.GaussianBlur(30)))
            soft_text(lay, (110, H - BAR - (100 if en_place else 70)), place, FONT("Regular", 40), fill=(240, 240, 240, a), anchor="lm", shadow=230)
            if en_place:
                soft_text(lay, (110, H - BAR - 50), en_place, FONT("Regular", 30), fill=(215, 215, 215, a), anchor="lm", shadow=230)
    if kind == "title" and card_k > 0:
        a = int(255 * card_k)
        soft_text(lay, (W / 2, H / 2 - 40), spaced(ep["film_title"]), fit(spaced(ep["film_title"]), "SemiBold", 118, W * 0.9), fill=(255, 255, 255, a))
        soft_text(lay, (W / 2, H / 2 + 72), ep["film_subtitle"], FONT("Regular", 36), fill=(235, 225, 200, a))
        if TR(ep, ep["film_title"]):            # 英語の題名（2026-12-30）
            soft_text(lay, (W / 2, H / 2 + 135), TR(ep, ep["film_title"]) + ("  —  " + TR(ep, ep["film_subtitle"]) if TR(ep, ep["film_subtitle"]) else ""),
                      fit_en(TR(ep, ep["film_title"]) + "  —  " + (TR(ep, ep["film_subtitle"]) or ""), 34, W * 0.85), fill=(215, 210, 195, a))
        soft_text(lay, (W / 2, H - BAR / 2), spaced(ep["series"]) + ("　Heartbreaking True Stories" if TR(ep, "_on") else ""), FONT("Regular", 26), fill=(190, 190, 190, a), shadow=0)
    if kind == "credits":
        y = H / 2 - 40 * len(ep["credits"]) / 2
        for i, t in enumerate(ep["credits"]):
            soft_text(lay, (W / 2, y + i * 54), t, FONT("Regular", 30 if i else 34), fill=(225, 225, 225, int(255 * card_k)), shadow=0)
    return lay


def label_layer(text, W=None, H=None, en=""):
    W, H = W or globals()["W"], H or globals()["H"]
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if H > W:
        soft_text(lay, (V_CX, 300), text, fit(text, "Regular", 34, V_MAXW), fill=(225, 215, 195, 255), shadow=180)
        if en:
            soft_text(lay, (V_CX, 344), en, fit_en(en, 28, V_MAXW), fill=(210, 205, 190, 255), shadow=180)
        return lay
    if en:                                       # 写真の説明：日本語の下に英語
        soft_text(lay, (W - 60, BAR / 2 - 16), text, FONT("Regular", 26), fill=(205, 195, 175, 255), anchor="rm", shadow=0)
        soft_text(lay, (W - 60, BAR / 2 + 20), en, fit_en(en, 22, W * 0.6), fill=(185, 180, 165, 255), anchor="rm", shadow=0)
    else:
        soft_text(lay, (W - 60, BAR / 2), text, FONT("Regular", 26), fill=(205, 195, 175, 255), anchor="rm", shadow=0)
    return lay


def hook_layer(ep, a, W, H):
    """縦の冒頭：題名を大きく。インスタの表紙にもなる"""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    band = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(band).rectangle([0, 430, W, 900], fill=(0, 0, 0, int(150 * a)))
    lay.alpha_composite(band.filter(ImageFilter.GaussianBlur(50)))
    rows = [r for r in ep["title"].replace("！", "！、").split("、") if r] if "、" in ep["title"] else [ep["title"]]
    if EN:
        rows = wrap_en(d, ep["title"], FONT("SemiBold", 72), V_MAXW)
    size = 72 if EN else 84
    while any(d.textlength(r, font=FONT("SemiBold", size)) > V_MAXW for r in rows) and size > 50:
        size -= 2
    y0 = 665 - (len(rows) - 1) * (size + 26) / 2
    for i, r in enumerate(rows):
        soft_text(lay, (V_CX, y0 + i * (size + 26)), r, FONT("SemiBold", size),
                  fill=(255, 236, 190, int(255 * a)) if i == len(rows) - 1 else (255, 255, 255, int(255 * a)), shadow=240)
    et = TR(ep, ep["title"])
    if et:                                       # 英語の題名（日本語の下）
        fe = FONT("Regular", 40); er = wrap_en(d, et, fe, V_MAXW)
        for i, r in enumerate(er):
            soft_text(lay, (V_CX, y0 + len(rows) * (size + 26) + 10 + i * 52), r, fe, fill=(235, 230, 215, int(255 * a)), shadow=240)
    return lay


def layer_v(ep, ln, sub, card_k, kind, W, H, en=""):
    """縦（ショート・リール）：字幕は画面の中ほど下、上に小さく題。下の3割はアプリのボタンで隠れるので使わない"""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    soft_text(lay, (W / 2, 190), "A TRUE STORY" if EN else spaced("本当にあった物語") + ("　A TRUE STORY" if TR(ep, "_on") else ""), FONT("Medium", 34), fill=(235, 225, 205, 255), shadow=200)
    if not any(sh.get("wm") for sh in (ln or {}).get("shots", [])):   # 当時・本人の写真の行では「映像はイメージです」を出さない（2027-01-01）
        soft_text(lay, (W / 2, 245), "Footage is illustrative" if EN else "映像はイメージです" + ("　Footage is illustrative" if TR(ep, "_on") else ""), FONT("Regular", 26), fill=(200, 200, 200, 255), shadow=200)
    if sub:
        base, f = v_sub(d, sub)
        rows = []
        for r in base:                          # 小さくしても長い行は、さらに半分に
            while d.textlength(r, font=f) > V_MAXW:
                cut = next((i for i in range(len(r) // 2, len(r)) if r[i - 1] in "　」、"), len(r) // 2)
                rows.append(r[:cut].rstrip("　")); r = r[cut:].lstrip("　")
            rows.append(r)
        lh = round(f.size * 1.45)
        fe = FONT("Regular", 36)
        erows = wrap_en(d, en, fe, V_MAXW) if en else []
        top, bot = 1240 - 70, 1240 + (len(rows) - 1) * lh + 70 + len(erows) * 48
        band = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(band).rectangle([0, top, W, bot], fill=(0, 0, 0, 120))
        lay.alpha_composite(band.filter(ImageFilter.GaussianBlur(40)))
        for i, t in enumerate(rows):
            soft_text(lay, (V_CX, 1240 + i * lh), t, f, shadow=230)
        for i, t in enumerate(erows):           # 英語字幕（日本語の下）
            soft_text(lay, (V_CX, 1240 + (len(rows) - 1) * lh + 70 + i * 48), t, fe, fill=(225, 225, 225, 255), shadow=230)
    if kind == "card" and card_k > 0:
        place = (ln["chapter"].split("|") + ["", "", ""])[2]
        soft_text(lay, (V_CX, 1060), place, fit(place, "Regular", 44, V_MAXW), fill=(240, 240, 240, int(255 * card_k)), shadow=220)
        if TR(ep, place):
            soft_text(lay, (V_CX, 1112), TR(ep, place), fit_en(TR(ep, place), 34, V_MAXW), fill=(220, 220, 220, int(255 * card_k)), shadow=220)
    if kind in ("title", "end") and card_k > 0:
        a = int(255 * card_k)
        soft_text(lay, (V_CX, 820), spaced(ep["film_title"]), fit(spaced(ep["film_title"]), "SemiBold", 104, V_MAXW), fill=(255, 255, 255, a), shadow=230)
        soft_text(lay, (V_CX, 935), ep["film_subtitle"], fit(ep["film_subtitle"], "Regular", 40, V_MAXW), fill=(244, 215, 150, a), shadow=230)
        if TR(ep, ep["film_title"]):
            soft_text(lay, (V_CX, 995), TR(ep, ep["film_title"]), fit_en(TR(ep, ep["film_title"]), 36, V_MAXW), fill=(225, 220, 205, a), shadow=230)
        if kind == "end":
            soft_text(lay, (V_CX, 1120), "Watch the full story" if EN else "続きは本編で", FONT("SemiBold", 66), fill=(255, 255, 255, a), shadow=230)
            soft_text(lay, (V_CX, 1210), "on our channel" if EN else "チャンネルの動画一覧からどうぞ", FONT("Regular", 38), fill=(225, 225, 225, a), shadow=230)
            if TR(ep, "_on"):
                soft_text(lay, (V_CX, 1275), "Watch the full story on our channel", fit_en("Watch the full story on our channel", 36, V_MAXW), fill=(225, 225, 225, a), shadow=230)
    return lay


# ───────── 写真（当時の写真は全体を見せる） ─────────
class Photo:
    def __init__(self, shot, dur, k):
        im = cv2.cvtColor(cv2.imread(os.path.join(ROOT, shot["wm"])), cv2.COLOR_BGR2RGB)
        if shot.get("crop"):
            x0, y0, x1, y1 = shot["crop"]
            h, w = im.shape[:2]
            im = im[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
        g = cv2.cvtColor(im, cv2.COLOR_RGB2GRAY)
        if shot.get("sepia", True):
            im = np.clip(cv2.merge([g, g, g]).astype(np.float32) * [1.07, 1.0, 0.86], 0, 255).astype(np.uint8)
        if shot.get("dim"):                       # 大きな字幕を明るい写真の上に出すときに暗くする（2027-01-01）
            im = np.clip(im.astype(np.float32) * float(shot["dim"]), 0, 255).astype(np.uint8)
        W, H = globals()["W"], globals()["H"]
        ph = H - 2 * BAR
        bg = cv2.resize(im, (W // 8, int(W // 8 * im.shape[0] / im.shape[1])))
        s = max(W / bg.shape[1], H / bg.shape[0])
        bg = cv2.resize(bg, (int(bg.shape[1] * s) + 2, int(bg.shape[0] * s) + 2))[:H, :W]
        bg = (cv2.GaussianBlur(bg, (0, 0), 25) * 0.35).astype(np.uint8)
        s = min(W * 0.86 / im.shape[1], ph * 0.92 / im.shape[0])
        self.fg = cv2.resize(im, (int(im.shape[1] * s), int(im.shape[0] * s)), interpolation=cv2.INTER_LANCZOS4)
        self.bg, self.dur, self.n, self.k = bg, dur, 0, k

    def read(self):
        W, H = globals()["W"], globals()["H"]
        self.n += 1
        r = min(1.0, self.n / (self.dur * FPS))
        z = 1 + 0.05 * r                          # ほんの少しずつ寄る
        fh, fw = self.fg.shape[:2]
        fg = cv2.resize(self.fg, (int(fw * z), int(fh * z)), interpolation=cv2.INTER_LINEAR)
        out = self.bg.copy()
        y0, x0 = (H - fg.shape[0]) // 2, (W - fg.shape[1]) // 2
        ys, xs = max(0, -y0), max(0, -x0)
        sub = fg[ys: ys + H - max(0, y0), xs: xs + W - max(0, x0)]
        out[max(0, y0): max(0, y0) + sub.shape[0], max(0, x0): max(0, x0) + sub.shape[1]] = sub
        return out

    def close(self):
        pass


def make_clip(shot, dur, k):
    if "wm" in shot:
        return Photo(shot, dur, k)
    if os.environ.get("FAKE_TTS") and "px" in shot:   # 手元確認用（Pixabay に届かないとき）
        return Photo({"wm": "story/footage/wm/wm_Ottoman_frigate_Ertugrul_jpg.jpg", "sepia": False}, dur, k)
    return R.Clip({**shot, "sat": shot.get("sat", 0.82)}, dur, W, H, k)


def grade(fr):
    """映画風の色：わずかに彩度を落とし、影を青緑・明るい所を暖色に"""
    f = fr.astype(np.float32)
    lum = f.mean(axis=2, keepdims=True)
    f = lum + (f - lum) * 0.9
    t = np.clip(lum / 255.0, 0, 1)
    f += (1 - t) * np.array([-4, 2, 6], np.float32) + t * np.array([6, 2, -5], np.float32)
    return np.clip(f, 0, 255).astype(np.uint8)


# ───────── 組み立て ─────────
def build(ep_path, out):
    global W, H, BAR
    ep = json.load(open(ep_path, encoding="utf-8"))
    short = ep.get("format") == "short"
    if short:
        W, H, BAR = 1080, 1920, 0
    cues = json.load(open(ep_path.replace("_film.json", "_music.json"), encoding="utf-8"))["cues"]
    lines = ep["lines"]
    _enp = os.path.join(os.path.dirname(ep_path), "en", os.path.basename(ep_path).split("_")[0] + ".json")
    _fp = os.path.join(os.path.dirname(ep_path), os.path.basename(ep_path).split("_")[0] + "_film.json")
    if not EN:                                  # 2026-12-30 夕方：日本語版には英語を入れない（英語版を別に出す）
        for _l in lines:
            _l.pop("en", None)
    if EN and os.path.exists(_enp) and os.path.exists(_fp):   # 英訳（story/en/sNNN.json）を各行に付ける。ショートは本編の同じ語りの行から
        _en = json.load(open(_enp, encoding="utf-8")).get("lines", [])
        _fl = json.load(open(_fp, encoding="utf-8"))["lines"]
        ep["_screen"] = json.load(open(_enp, encoding="utf-8")).get("screen", {})
        ep["_enfile"] = json.load(open(_enp, encoding="utf-8"))   # 題名・章・場所・写真の説明などの英訳
        if len(_en) == len(_fl):
            _map = {l["say"]: t for l, t in zip(_fl, _en)}
            for _l in lines:
                if _l["say"] in _map:
                    _l.setdefault("en", _map[_l["say"]])
    if EN:
        to_english(ep, lines)
        audios = synth_en(lines)
    sid = None if (EN or os.environ.get("FAKE_TTS")) else speaker_id()
    if not EN: audios = synth_all(lines, sid, os.path.join(os.path.dirname(out) or ".", "qa_" + os.path.basename(out)[:-4]))
    # 2026-12-31：ショートの締めの一言（「続きは本編『題名』で」）は、最後のカードの上で声だけ流す（字幕と内容を重ねない）
    end_audio = None
    if short and lines and lines[-1].get("end_voice"):
        end_audio = audios[-1]
        lines = lines[:-1]; audios = audios[:-1]
    # 1) 時間割り
    t = 1.5
    segs, voice = [], []
    for li, ln in enumerate(lines):
        if ln.get("chapter"):
            num, name, place = (ln["chapter"].split("|") + ["", "", ""])[:3]
            cd = 5.5 if name else 0.0
            if cd:
                t += 1.0
                segs.append({"kind": "card", "line": li, "t0": t, "t1": t + cd})
                t += cd
            ln["_place_t"] = t
        if ln.get("hush_before"):
            hb = float(ln["hush_before"])
            segs.append({"kind": "black", "line": li, "t0": t, "t1": t + hb})
            t += hb
        a = audios[li]
        st = t + 0.35
        voice.append((st, a))
        end = st + len(a) / SR + GAP + ln.get("beat", 0)
        ln["_v"] = (st, st + len(a) / SR)
        ln["_t"] = (t, end)
        t = end
        if li == ep.get("title_after", -1):
            segs.append({"kind": "title", "line": li, "t0": t, "t1": t + 3.5})   # 2026-12-30：7秒→3.5秒（ロゴ的な間は短く）
            t += 3.5
    if ep.get("outro_hold") and not ep.get("format") == "short":
        segs.append({"kind": "black", "line": len(lines) - 1, "t0": t, "t1": t + float(ep["outro_hold"]), "outro": True})
        t += float(ep["outro_hold"])
    credits_t0 = t + 1.0
    total = credits_t0 + 14.0
    if short:                                   # ショートは最後に「続きは本編で」
        el = ep.get("end_len", 6.0)
        if end_audio is not None:
            voice.append((t + 0.8, end_audio))
            el = max(el, 0.8 + len(end_audio) / SR + 2.0)
        segs.append({"kind": "end", "line": len(lines) - 1, "t0": t, "t1": t + el})
        credits_t0 = total = t + el
    # 2) 声（映画品質に整音）
    n = int(total * SR)
    vtrack = np.zeros(n + SR, np.float32)
    for st, a in voice:
        i = int(st * SR)
        vtrack[i:i + len(a)] += a
    vtrack = ff_filter(vtrack[:n], EN_CHAIN if EN else FILM_VOICE)[:n] if not os.environ.get("FAKE_TTS") else vtrack[:n]
    qa_dir = os.path.join(os.path.dirname(out) or ".", "qa_" + os.path.basename(out)[:-4])
    if os.path.isdir(qa_dir):                    # 声だけの音（ノイズ検査用）
        write_wav(os.path.join(qa_dir, "voice.wav"), vtrack)
    # 3) 音楽（割り当て → 曲の切り替えは3秒で重ねる → 声の下では下げる）
    starts = []
    for c in cues:
        if "from_chapter" in c:
            li = next((i for i, l in enumerate(lines) if (c["from_chapter"] == "" and i == 0) or
                       (c["from_chapter"] and l.get("_chap_jp", l.get("chapter", "")).startswith(c["from_chapter"] + "|"))), None)
            if li is None:
                continue
            tt = 0.0 if li == 0 else lines[li]["_t"][0] - (6.5 if c["from_chapter"] else 0)
            for s in segs:      # 章カードの少し前から曲を始める
                if s["kind"] == "card" and s["line"] == li:
                    tt = s["t0"] - 1.0
        else:
            li = next((i for i, l in enumerate(lines) if l["say"].startswith(c["from_say"])), None)
            if li is None:
                continue
            tt = lines[li]["_t"][0] - 1.0
        starts.append((max(0.0, tt), c))
    starts.sort(key=lambda x: x[0])
    music = np.zeros(n, np.float32)
    for i, (tt, c) in enumerate(starts):
        t_end = starts[i + 1][0] + 3.0 if i + 1 < len(starts) else total
        x = load_track(c["track"], c.get("start", 0), t_end - tt)
        fi, fo = int(SR * 3.0), int(SR * (3.0 if i + 1 < len(starts) else 6.0))
        x[:fi] *= np.linspace(0, 1, fi)
        x[-fo:] *= np.linspace(1, 0, fo)
        a = int(tt * SR)
        music[a:a + len(x)] += x[: n - a] * float(c.get("gain", 1.0))
    for sgm in segs:                             # 静寂：音楽を1.5秒かけて消し、黒の間は無音、明けたら1.5秒で戻す
        if sgm["kind"] == "black":
            a0, a1 = int(sgm["t0"] * SR), int(sgm["t1"] * SR)
            f = int(1.5 * SR)
            m = np.ones(n, np.float32)
            m[max(0, a0 - f):a0] = np.linspace(1, 0, a0 - max(0, a0 - f))
            m[a0:a1] = 0
            m[a1:min(n, a1 + f)] = np.linspace(0, 1, min(n, a1 + f) - a1)
            music *= m
    env = np.abs(vtrack)
    k = int(SR * 0.05)
    env = np.convolve(env, np.ones(k) / k, "same")
    talk = (env > 0.01).astype(np.float32)
    k2 = int(SR * 0.6)                         # 話し出す少し前から下げ、話し終えてからゆっくり戻す
    talk = np.clip(np.convolve(talk, np.ones(k2) / k2, "same") * 3, 0, 1)
    duck = 1.0 - 0.62 * talk
    mix = vtrack * 1.0 + music * 0.55 * duck
    tmp = tempfile.mkdtemp()
    wav = os.path.join(tmp, "mix.wav")
    write_wav(wav, mix / max(1.0, np.abs(mix).max() / 0.98))
    wav2 = os.path.join(tmp, "mix2.wav")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wav, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", str(SR), wav2], check=True)
    # 1回の loudnorm は静かな所が多いと -14 に届かない（2026-12-29 ショートが -15.6）。測り直して足りない分だけ上げる
    for _ in range(2):
        ld = subprocess.run(["ffmpeg", "-hide_banner", "-i", wav2, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
        m = re.findall(r"I:\s+(-?\d+\.\d) LUFS", ld)
        if not m or abs(float(m[-1]) + 14) <= 0.6:
            break
        g = -14 - float(m[-1])
        wav3 = os.path.join(tmp, "mix3.wav")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wav2, "-af", f"volume={g:.2f}dB,alimiter=limit=0.84:attack=5:release=80:level=false", "-ar", str(SR), wav3], check=True)
        os.replace(wav3, wav2)
    # 4) 映像の割り当て（行の時間を、その行のカットで割る）
    plan = []
    for li, ln in enumerate(lines):
        t0, t1 = ln["_t"]
        if li + 1 < len(lines):
            nxt = min([s["t0"] for s in segs if s["line"] == li + 1 and s["kind"] in ("card", "black") and not s.get("outro")] or [None], key=lambda v: 1e9 if v is None else v)
            t1 = nxt if nxt is not None else lines[li + 1]["_t"][0]
        k = len(ln["shots"])
        for si, sh in enumerate(ln["shots"]):
            plan.append({"shot": sh, "t0": t0 + (t1 - t0) * si / k, "t1": t0 + (t1 - t0) * (si + 1) / k, "line": li})
    for s in segs:                              # 章カードとタイトルの背景
        if s["kind"] == "black":
            plan.append({"shot": None, "t0": s["t0"], "t1": s["t1"], "line": s["line"], "seg": s})
        if s["kind"] == "end":
            plan.append({"shot": ep["end_shot"], "t0": s["t0"], "t1": s["t1"], "line": s["line"], "seg": s})
        if s["kind"] in ("card", "title"):
            ln = lines[s["line"] + (1 if s["kind"] == "title" else 0)] if s["kind"] == "title" else lines[s["line"]]
            bg = ep.get("title_shot") if s["kind"] == "title" else (ln.get("card_shot") or ln["shots"][0])
            plan.append({"shot": bg, "t0": s["t0"], "t1": s["t1"], "line": s["line"], "seg": s})
    plan.sort(key=lambda p: p["t0"])
    for i in range(len(plan) - 1):
        plan[i]["t1"] = max(plan[i]["t1"], plan[i + 1]["t0"])
    plan[0]["t0"] = 0.0
    qa_dir = os.path.join(os.path.dirname(out) or ".", "qa_" + os.path.basename(out)[:-4])
    if os.path.isdir(qa_dir):
        json.dump({"lines": [{"i": i, "v": ln["_v"], "sub": ln.get("sub", ln["say"])} for i, ln in enumerate(lines)],
                   "cards": [{"kind": s_["kind"], "line": s_["line"], "t0": s_["t0"], "t1": s_["t1"]} for s_ in segs]},
                  open(os.path.join(qa_dir, "timing.json"), "w"), ensure_ascii=False, indent=1)
    if os.environ.get("PLAN_ONLY"):            # 調べる用：割り当てだけ出して終わる
        json.dump({"plan": [{k: v for k, v in q.items() if k in ("t0", "t1", "line")} | {"seg": (q.get("seg") or {}).get("kind")} for q in plan],
                   "v": [ln["_v"] for ln in lines], "t": [ln["_t"] for ln in lines]}, open(os.environ["PLAN_ONLY"], "w"))
        return
    # 5) 1コマずつ描く
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                             "-i", "-", "-i", wav2, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", out[:-4] + ".tmp.mp4"],
                            stdin=subprocess.PIPE)
    vig = R.vignette(W, H)
    clips, cache = {}, {}
    nf = int(total * FPS)
    black = np.zeros((H, W, 3), np.uint8)
    for fi in range(nf):
        tt = fi / FPS
        if not short and tt >= credits_t0 - 0.0:
            frame = black
            ck = min(1.0, (tt - credits_t0) / 1.0, max(0.0, (total - tt) / 1.5))
            key = ("credits", round(ck, 1))
            if key not in cache:
                cache[key] = layer(ep, None, "", ck, "credits")
            im = Image.fromarray(frame).convert("RGBA")
            im.alpha_composite(cache[key])
            proc.stdin.write(im.convert("RGB").tobytes())
            continue
        k = next((i for i, q in enumerate(plan) if q["t0"] <= tt < q["t1"]), len(plan) - 1)
        for j in list(clips):
            if j < k:
                clips.pop(j).close()
        p = plan[k]
        if p["shot"] is None:                    # 静寂の黒
            proc.stdin.write(black.tobytes())
            continue
        if k not in clips:
            clips[k] = make_clip(p["shot"], p["t1"] - p["t0"] + XF + 0.2, k)
        frame = clips[k].read()
        if k + 1 < len(plan) and tt > p["t1"] - XF:
            q = plan[k + 1]
            if q["shot"] is None:
                nxt_f = black
            else:
                if k + 1 not in clips:
                    clips[k + 1] = make_clip(q["shot"], q["t1"] - q["t0"] + XF + 0.2, k + 1)
                nxt_f = clips[k + 1].read()
            a = (tt - (p["t1"] - XF)) / XF
            frame = cv2.addWeighted(frame, 1 - a, nxt_f, a, 0)
        frame = grade(frame)
        seg = p.get("seg")
        if seg:                                  # 章カード・タイトルは暗くして文字を立てる
            u = (tt - seg["t0"]) / (seg["t1"] - seg["t0"])
            frame = (frame * 0.3).astype(np.uint8)   # 小さい文字も読めるようにしっかり暗く
        frame = (frame.astype(np.float32) * vig).astype(np.uint8)
        if tt < 1.5 and not short:
            frame = (frame * (tt / 1.5)).astype(np.uint8)
        if not short and tt > credits_t0 - 2.0:
            frame = (frame * max(0.0, (credits_t0 - tt) / 2.0)).astype(np.uint8)
        if short and tt > total - 0.8:
            frame = (frame * max(0.0, (total - tt) / 0.8)).astype(np.uint8)
        if BAR:
            frame[:BAR] = 0
            frame[H - BAR:] = 0
        li = p["line"]
        ln = lines[li]
        sub = ln.get("sub", ln["say"]) if (not seg and ln["_v"][0] - 0.15 <= tt <= ln["_v"][1] + 0.35) else ""
        kind, ck = "", 0.0
        if seg:
            kind = seg["kind"]
            u = tt - seg["t0"]
            ck = max(0.0, min(1.0, u / 1.0, (seg["t1"] - seg["t0"] - u) / 1.0))
        elif ln.get("chapter") and not ln["chapter"].split("|")[1]:
            kind = "card"                       # 冒頭の左下表示
            u = tt - ln.get("_place_t", 0)
            ck = max(0.0, min(1.0, u / 1.0, (6.0 - u) / 1.0))
        note = ("Footage is illustrative" if EN else "映像はイメージです") if (li <= ep.get("title_after", -1) and not seg and not p["shot"].get("wm")) else ""   # 当時・本人の写真の上には出さない（2027-01-01 確認役の指摘）
        hook_a = 0.0
        if short and tt < HOOK_T:
            hook_a = 1.0 if tt < HOOK_T - 0.5 else (HOOK_T - tt) / 0.5
        key = (li, sub, kind, round(ck, 1), p["shot"].get("label") if not seg else None, note, round(hook_a, 1))
        if key not in cache:
            lay = layer(ep, ln, sub, ck, kind, note=note, en=(ln.get("en", "") if sub else ""))
            if p["shot"].get("label") and not seg:
                lay.alpha_composite(label_layer(p["shot"]["label"], en=TR(ep, p["shot"]["label"])))
            if hook_a > 0:
                lay.alpha_composite(hook_layer(ep, hook_a, W, H))
            cache[key] = lay
        im = Image.fromarray(frame).convert("RGBA")
        im.alpha_composite(cache[key])
        proc.stdin.write(im.convert("RGB").tobytes())
        if len(cache) > 400:
            cache.clear()
    for c in clips.values():
        c.close()
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    os.replace(out[:-4] + ".tmp.mp4", out)
    # 6) 説明欄
    def ts(s):
        s = int(s)
        return f"{s // 60}:{s % 60:02d}"
    chap = ["0:00 はじめに"]
    for s in segs:
        if s["kind"] == "card":
            num, name, place = lines[s["line"]]["chapter"].split("|")
            chap.append(f"{ts(s['t0'])} {num} {name}")
    used = []
    for ln in lines:
        for s in ln.get("sources", []):
            if s not in used:
                used.append(s)
    src = "\n".join(f"・{ep['sources'][s]['name']}\n　{ep['sources'][s]['url']}" for s in used if s in ep["sources"])
    mc = json.load(open(os.path.join(ROOT, "music", "credits.json")))
    music_cred = "\n".join(sorted({mc[c["track"]]["credit"] for c in cues}))
    note = f"\n\n{ep['desc_note']}" if ep.get("desc_note") else ""   # 相談窓口など、説明欄に足す一言
    desc = (f"{ep['title']}\n{ep.get('tagline', '')}{note}\n\n【チャプター】\n" + "\n".join(chap) +
            f"\n\n【参考にした資料】\n{src}\n\n【映像】\n実写映像：Pixabay（Pixabay Content License）\n当時の写真：Wikimedia Commons（パブリックドメイン）\n"
            "※実写映像はイメージです（当時の実際の映像ではありません）。当時の写真には画面右上に説明を入れています。\n\n"
            f"【音楽】\n{music_cred}\n\n【ナレーション】\nAivisSpeech：阿井田 茂\n\n{ep.get('hashtags', '')}")
    meta = {"title": f"{ep['title']}【{ep['series']}】", "description": desc, "duration": total, "chapters": chap}
    if EN:
        chap = ["0:00 Intro"] + [f"{ts(s['t0'])} {lines[s['line']]['chapter'].split('|')[0]}: {lines[s['line']]['chapter'].split('|')[1]}" for s in segs if s["kind"] == "card"]
        src = "\n".join(f"- {ep['sources'][s]['name']}\n  {ep['sources'][s]['url']}" for s in used if s in ep["sources"])
        desc = (f"{ep['title']}\n{ep.get('tagline_en', '')}\n\nCHAPTERS\n" + "\n".join(chap) +
                f"\n\nSOURCES\n{src}\n\nFOOTAGE\nLive-action footage: Pixabay (Pixabay Content License)\nHistorical photos: Wikimedia Commons (public domain)\n"
                "Live-action footage is illustrative, not actual footage from the time. Historical photos are captioned at the top right.\n\n"
                f"MUSIC\n{music_cred}\n\nNARRATION\nKokoro TTS (Apache-2.0)\n\n#truestory #history #heartbreaking")
        meta = {"title": f"{ep['title']} | Heartbreaking True Stories", "description": desc, "duration": total, "chapters": chap,
                "lang": "en", "tags": ["true story", "history", "heartbreaking", "emotional", "documentary", "WWII", "Heartbreaking True Stories"]}
        if short:
            meta["cover_ms"] = 1000
    if short:
        meta["cover_ms"] = 1000                   # インスタの表紙：題名が出ている1.0秒のコマ
    json.dump(meta, open(out[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return meta


if __name__ == "__main__":
    m = build(sys.argv[1], sys.argv[2])
    print(json.dumps({k: m[k] for k in ("title", "duration", "chapters")}, ensure_ascii=False, indent=1))
