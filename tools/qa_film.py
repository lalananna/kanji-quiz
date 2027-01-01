#!/usr/bin/env python3
"""公開前の自動チェック（story/RULES.md の [auto] 項目）。
  python3 tools/qa_film.py 台本.json 完成.mp4 [qa_フォルダ]
結果を qa_フォルダ/report.json と report.md に書く。不合格（fail）が1つでもあれば終了コード 1。
注意（warn）は確認役が見る。カット一覧（sheet_*.jpg）も作る。
"""
import difflib, glob, json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# 決まった読み（声のテキストに左があれば、モーラに右が必要）。誤読が見つかったら足す
READINGS = {"3月": "サンガツ", "村中": "ムラジュウ", "何人": "ナンニン", "4月": "シガツ", "7月": "シチガツ", "9月": "クガツ",
            "一人": "ヒトリ", "1人": "ヒトリ", "二人": "フタリ", "2人": "フタリ", "4人": "ヨニン", "日本人": "ニホンジン"}
# 字幕の表記（左が出たら誤り → 右）
SUB_FIX = {"村じゅう": "村中", "けわしい": "険しい", "九十五年": "95年"}
BANNED_END = re.compile(r"(ね|だよ|よね|だね|よ)(？|！)?$")
KANSUJI_YEAR = re.compile(r"[〇一二三四五六七八九十百千]{2,}年")
HIRA_YEAR = re.compile(r"(せん|きゅうひゃく|はっぴゃく|ひゃく)[ぁ-ん]*ねん")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def rows_of(sub):
    return [r for r in sub.split("\n")]


def main():
    ep_path, mp4 = sys.argv[1], sys.argv[2]
    qa = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(mp4), "qa_" + os.path.basename(mp4)[:-4])
    os.makedirs(qa, exist_ok=True)
    ep = json.load(open(ep_path, encoding="utf-8"))
    short = ep.get("format") == "short"
    fails, warns = [], []
    F = lambda i, m: fails.append(f"行{i}: {m}" if i is not None else m)
    Wn = lambda i, m: warns.append(f"行{i}: {m}" if i is not None else m)

    # ---- 1. 台本と字幕（文字）
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype(os.path.join(ROOT, "fonts", "ShipporiMincho-SemiBold.ttf" if short else "ShipporiMincho-Medium.ttf"), 58 if short else 42)
    d = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    import make_story_film as M
    maxw = 960 if short else 1700
    for i, ln in enumerate(ep["lines"]):
        sub, say, voice = ln.get("sub", ln["say"]), ln["say"], ln.get("voice") or ln["say"]
        for k, txt in (("字幕", sub), ("語り", say)):
            for part in re.split(r"[。\n　]", txt):
                p = part.strip("」』 ")
                if p and BANNED_END.search(p):
                    F(i, f"{k}の語尾「{p[-3:]}」は使わない（〜た／〜たんだ）")
            if re.search(r"[」』]って", txt):
                F(i, f"{k}「〜」って → 「〜」と にする")
        if "。" in sub:
            F(i, "字幕に「。」を使わない")
        for r in rows_of(sub):
            if r.count("、") > 1:
                F(i, f"字幕の1行に「、」が2つ以上: {r}")
        for bad, good in SUB_FIX.items():
            if bad in sub:
                F(i, f"字幕の表記 {bad} → {good}")
        if KANSUJI_YEAR.search(sub):
            F(i, "字幕の年は算用数字にする")
        if HIRA_YEAR.search(voice):
            F(i, "声の年号はひらがなにしない（数字のまま。声が高く跳ねる）")
        # 幅（実際の改行と同じ処理で測る）
        if short:
            rws, vf = M.v_sub(d, sub)          # 右のボタンに重ならない幅（make_story_film.V_MAXW）
            for r in rws:
                w = d.textlength(r, font=vf)
                if w > M.V_MAXW:
                    F(i, f"縦の字幕がボタンに重なる（{vf.size}pxの字でも {w:.0f}px > {M.V_MAXW}px）。改行か言い換え: {r}")
                if len(r) == 1:
                    F(i, f"縦の字幕に1文字だけの行: {r}")
                if r[:1] in "がにをはのとへでも" and len(r) > 1 and r[:2] not in ("日本", "二人"):
                    Wn(i, f"縦の字幕が助詞で始まる: {r}")
        else:
            rws = M.wrap(d, sub, font, maxw)
            if len(rws) > 2:
                F(i, f"横の字幕が3行以上になる: {sub}")
            for r in rws:
                if d.textlength(r, font=font) > 1760:
                    F(i, f"横の字幕がはみ出す: {r}")

    # ---- 素材の使い回し（使ってよいが使いすぎない：1本の2割超、または同じ映像が3本以上の話で → 不合格）
    led_p = os.path.join(ROOT, "story", "footage", "used.json")
    led = json.load(open(led_p, encoding="utf-8")) if os.path.exists(led_p) else {}
    me = os.path.basename(ep_path).split("_")[0]
    uses = {}
    for k, ids in led.items():
        if k.split("_")[0] < me:                 # 自分より前の話だけ（後の話が使い回した分は数えない）
            for x in ids: uses.setdefault(str(x), set()).add(k)
    mine = {str(sh.get("px") or sh.get("wm")) for ln in ep["lines"] for sh in ln.get("shots", []) if sh.get("px") or sh.get("wm")}
    reused = [x for x in mine if x in uses]
    if mine and len(reused) / len(mine) > 0.2:
        F(None, f"使い回しが多い：{len(reused)}/{len(mine)} カットがほかの話と同じ（2割まで）")
    elif reused:
        Wn(None, f"ほかの話と同じ映像 {len(reused)} カット: {', '.join(sorted(reused)[:10])}")
    for x in reused:
        if len(uses[x]) >= 2:
            F(None, f"映像 {x} は {len(uses[x]) + 1} 本目の使用（{', '.join(sorted(uses[x]))}）")

    # ---- 演出（本編）：静寂・決めの行・余韻・山場の音楽
    if not short:
        L_ = ep["lines"]
        if not any(l.get("hush_before") for l in L_): F(None, "演出：山場の前の静寂（hush_before）が無い")
        if not any(l.get("slow") and l.get("big") for l in L_): F(None, "演出：決めの行（slow と big）が無い")
        # 構成（2026-12-30 決定）：冒頭5秒で約束を回収／章末の予告／最後に次の1本と問いかけ／黒い余韻は使わない
        if ep.get("outro_hold"): F(None, "構成：最後の黒い余韻（outro_hold）は使わない")
        if not any(l.get("promise") for l in L_[:3]): F(None, "構成：最初の3行以内に、サムネと題名の約束を回収する行（|promise）が無い")
        nch = sum(1 for l in L_ if l.get("chapter"))
        nt = sum(1 for l in L_ if l.get("tease"))
        if nt < max(2, nch - 2): F(None, f"構成：章末の予告（|tease）が {nt} か所しかない（章 {nch}）")
        enp = os.path.join(os.path.dirname(ep_path), "en", os.path.basename(ep_path).split("_")[0] + ".json")
        if not os.path.exists(enp) or len(json.load(open(enp, encoding="utf-8")).get("lines", [])) != len(L_):
            Wn(None, "英語字幕：story/en の英訳が無いか、行数が台本と合わない（日本語の下に英語を入れる 2026-12-30）")
        if not any(l.get("next") for l in L_[-4:]): F(None, "構成：最後に次の1本を勧める行（|next）が無い")
        if not any(l.get("ask") for l in L_[-4:]): F(None, "構成：最後に答えやすい問いかけ（|ask）が無い")
        y = ep.get("yt") or {}
        for k in ("title", "head", "question", "next", "tags", "cat"):
            if not y.get(k): F(None, f"構成：YouTube 用の設定 yt.{k} が無い")
        if y.get("title") and ep.get("keyword") and not y["title"].startswith(ep["keyword"]): F(None, "題名：検索される名前（keyword）が題名の先頭に無い")
        if y.get("title") and not y["title"].endswith("【世界の泣ける実話】"): F(None, "題名：シリーズ名は末尾に【世界の泣ける実話】")
        mj = ep_path.replace("_film.json", "_music.json")
        if os.path.exists(mj) and not any(c.get("gain", 1) > 1 for c in json.load(open(mj, encoding="utf-8"))["cues"]):
            F(None, "演出：山場で音楽を盛り上げる cue（gain）が無い")
    else:
        import subprocess as _sp
        y = _sp.run(["ffmpeg", "-v", "error", "-ss", "0", "-i", mp4, "-frames:v", "1", "-vf", "scale=54:96", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
        if y and sum(y) / len(y) < 25: F(None, "1コマ目が真っ黒（インスタの表紙が黒くなる）")

    # ---- 2. 声（高さ・読み）
    lj = os.path.join(qa, "lines.json")
    if os.path.exists(lj):
        L = json.load(open(lj, encoding="utf-8"))
        base = L["base_f0"]
        for x in L["lines"]:
            if x["f0"] > base * 1.12:
                F(x["i"], f"声が高い {x['f0']:.0f}Hz（本文 {base:.0f}Hz の {x['f0']/base:.2f} 倍）")
            for k, kana in {**READINGS, **ep.get("readings", {})}.items():
                if re.search(r"(?<![0-9０-９])" + re.escape(k), x["voice"]) and kana not in x["moras"]:   # 「22人」の中の「2人」は数えない
                    F(x["i"], f"読み「{k}」が {kana} になっていない（モーラ: {x['moras'][:60]}）")
        # 文字起こしで照合（実際の音から読み違いを探す）
        try:
            from faster_whisper import WhisperModel
            model = WhisperModel(os.environ.get("QA_WHISPER", "small"), device="cpu", compute_type="int8")
            norm = lambda s: re.sub(r"[\s、。「」『』？！!?,.・　\n]", "", s)
            asr = []
            for x in L["lines"]:
                wav = os.path.join(qa, f"line_{x['i']:03d}.wav")
                # 頭に0.6秒の無音をつける（声がいきなり始まると頭の語を聞き落とすため）
                import wave as _w, numpy as _np
                with _w.open(wav) as w0:
                    sr0 = w0.getframerate(); y0 = _np.frombuffer(w0.readframes(w0.getnframes()), "<i2")
                pad = os.path.join(qa, "_pad.wav")
                with _w.open(pad, "wb") as w1:
                    w1.setnchannels(1); w1.setsampwidth(2); w1.setframerate(sr0)
                    z = _np.zeros(int(sr0 * 0.6), "<i2"); w1.writeframes(_np.concatenate([z, y0, z]).tobytes())
                # 2027-01-01：faster-whisper の音声の読み込み（av）が環境によって壊れるので、16kHz の配列にして直接渡す
                _y = _np.concatenate([z, y0, z]).astype(_np.float32) / 32768.0
                _n = int(len(_y) * 16000 / sr0)
                _a16 = _np.interp(_np.linspace(0, len(_y) - 1, _n), _np.arange(len(_y)), _y).astype(_np.float32)
                segs, _ = model.transcribe(_a16, language="ja", beam_size=5, vad_filter=False, condition_on_previous_text=False)
                text = "".join(s.text for s in segs)
                # 字幕の無い行（最後のカードで声だけ言う「続きは本編で」2026-12-31）は台本の文と比べる
                ref = x["sub"] or (ep["lines"][x["i"]]["say"] if x["i"] < len(ep["lines"]) else "")
                r = difflib.SequenceMatcher(None, norm(ref), norm(text)).ratio()
                asr.append({"i": x["i"], "sub": ref, "heard": text, "match": round(r, 2)})
                if r < 0.5:
                    F(x["i"], f"聞き取りと台本が大きく違う（一致 {r:.0%}）声が壊れている恐れ。台本「{norm(ref)}」／聞こえた「{text}」")
                elif r < 0.8:
                    Wn(x["i"], f"聞き取りと台本が違う（一致 {r:.0%}）台本「{norm(ref)}」／聞こえた「{text}」 モーラ「{x['moras']}」")
            json.dump(asr, open(os.path.join(qa, "asr.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except ImportError:
            Wn(None, "faster-whisper が無いので文字起こし照合をしていない")
    else:
        Wn(None, "声のデータ（lines.json）が無い")

    # ---- 声の裏のノイズ（2026-12-28 指摘「ザーザー」）。声だけの音で測る
    vw = os.path.join(qa, "voice.wav")
    if os.path.exists(vw):
        import numpy as np, wave
        with wave.open(vw) as w_:
            sr = w_.getframerate(); x = np.frombuffer(w_.readframes(w_.getnframes()), "<i2").astype(np.float32) / 32768
        fr = np.fft.rfftfreq(4096, 1 / sr)
        S = np.array([np.abs(np.fft.rfft(x[i:i + 4096] * np.hanning(4096))) ** 2 for i in range(0, len(x) - 4096, 4096)])
        e = 10 * np.log10(S.sum(1) + 1e-15)
        sp = e > e.max() - 30
        band = lambda m, a, b: 10 * np.log10(S[m][:, (fr >= a) & (fr < b)].mean() + 1e-15)
        hf = band(sp, 12000, 20000) - band(sp, 100, 1000)
        # 語の間（話していて小さくなった所）。完全な無音は除く
        gap = (e < e.max() - 40) & (e > e.max() - 100)
        nz = (band(gap, 100, 20000) - band(sp, 100, 1000)) if gap.sum() > 20 else -99
        # 話している最中の「ザー」（声の倍音の間を埋める雑音）。2026-12-29 指摘：今まで -31〜-35dB で耳につく。-40dB 以下に
        N2 = 2048; fr2 = np.fft.rfftfreq(N2, 1 / sr)
        S2 = np.array([np.abs(np.fft.rfft(x[i:i + N2] * np.hanning(N2))) ** 2 for i in range(0, len(x) - N2, 512)])
        e2 = 10 * np.log10(S2.sum(1) + 1e-15); v2 = e2 > e2.max() - 25
        b2 = S2[v2][:, (fr2 >= 3000) & (fr2 < 10000)]
        valley = 10 * np.log10(np.percentile(b2, 20, axis=1).mean() + 1e-15) - 10 * np.log10(S2[v2][:, (fr2 >= 200) & (fr2 < 1000)].mean() + 1e-15)
        if valley > -40: F(None, f"話している最中のザーという雑音が多い（倍音の間 3-10kHz が {valley:.1f}dB、-40dB 以下に）")
        else: Wn(None, f"話し中の雑音（倍音の間）{valley:.1f}dB")
        if hf > -50: F(None, f"声の裏の高い音のノイズが多い（話し中 12-20kHz が {hf:.1f}dB、-50dB 以下に）")
        if nz > -55: F(None, f"声の間のノイズが多い（{nz:.1f}dB、-55dB 以下に）")
        Wn(None, f"声のノイズ：話し中 12-20kHz {hf:.1f}dB／間 {nz:.1f}dB") if hf <= -50 and nz <= -55 else None
    else:
        F(None, "声だけの音（voice.wav）が無いのでノイズを測れない")

    # ---- 3. 完成した動画
    pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=width,height",
                                    "-of", "json", mp4], capture_output=True, text=True).stdout)
    dur = float(pr["format"]["duration"])
    st = next(s for s in pr["streams"] if "width" in s)
    if short:
        if (st["width"], st["height"]) != (1080, 1920): F(None, f"ショートの大きさ {st['width']}x{st['height']}")
        if dur > 60: F(None, f"ショートが60秒を超える（{dur:.1f}秒）")
    else:
        if (st["width"], st["height"]) != (1920, 1080): F(None, f"本編の大きさ {st['width']}x{st['height']}")
        if dur < 480: F(None, f"本編が8分未満（{dur/60:.1f}分）")
    ld = subprocess.run(["ffmpeg", "-hide_banner", "-i", mp4, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.findall(r"I:\s+(-?\d+\.\d) LUFS", ld)
    lufs = float(m[-1]) if m else None
    if lufs is None or not (-15.5 <= lufs <= -12.5): F(None, f"音量 {lufs} LUFS（-14 前後に）")
    meta_p = mp4[:-4] + ".json"
    if os.path.exists(meta_p):
        meta = json.load(open(meta_p, encoding="utf-8"))
        desc = meta.get("description", "")
        if EMAIL.search(desc): F(None, "説明欄にメールアドレスがある")
        if not short and "Scott Buckley" not in desc: F(None, "説明欄に音楽のクレジットが無い")
        if not short and "0:00" not in desc: F(None, "説明欄に章立て（0:00〜）が無い")

    # ---- 4. カット一覧（確認役が見る）：各行の語りの真ん中の1コマ＋章カード。行番号つき
    tw = 300 if short else 480
    tj = os.path.join(qa, "timing.json")
    pts = []
    if os.path.exists(tj):
        T = json.load(open(tj, encoding="utf-8"))
        for c in T["cards"]:
            pts.append(((c["t0"] + c["t1"]) / 2, f"{c['kind']}（行{c['line']}）"))
        for x in T["lines"]:
            pts.append(((x["v"][0] + x["v"][1]) / 2, f"行{x['i']}"))
    else:
        pts = [(k * 5 + 2.5, "") for k in range(int(dur // 5))]
    pts.sort()
    fr = os.path.join(qa, "frames"); os.makedirs(fr, exist_ok=True)
    fs = []
    for k, (t, lab) in enumerate(pts):
        fn = os.path.join(fr, f"f_{k:04d}.jpg")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{t:.2f}", "-i", mp4, "-frames:v", "1", "-vf", f"scale={tw}:-2", "-q:v", "4", fn])
        if os.path.exists(fn): fs.append((fn, t, lab))
    cols, rows = (6, 2) if short else (4, 4)
    per = cols * rows
    fnt = ImageFont.truetype(os.path.join(ROOT, "fonts", "ShipporiMincho-Medium.ttf"), 20)
    for n in range(0, len(fs), per):
        ims = [(Image.open(f), t, lab) for f, t, lab in fs[n:n + per]]
        w, h = ims[0][0].size
        sh = Image.new("RGB", (cols * (w + 6), rows * (h + 30)), (255, 255, 255))
        dd = ImageDraw.Draw(sh)
        for k, (im, t, lab) in enumerate(ims):
            x, y = (k % cols) * (w + 6), (k // cols) * (h + 30)
            sh.paste(im, (x, y + 26))
            dd.text((x + 4, y + 2), f"{int(t // 60)}:{t % 60:04.1f}  {lab}", fill=(0, 0, 0), font=fnt)
        sh.save(os.path.join(qa, f"sheet_{n // per + 1:02d}.jpg"), quality=85)
    subprocess.run(["rm", "-rf", fr])

    rep = {"ep": ep_path, "mp4": os.path.basename(mp4), "duration": round(dur, 1), "lufs": lufs,
           "fail": fails, "warn": warns, "ok": not fails}
    json.dump(rep, open(os.path.join(qa, "report.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    with open(os.path.join(qa, "report.md"), "w", encoding="utf-8") as f:
        f.write(f"# 自動チェック {os.path.basename(mp4)}\n\n長さ {dur/60:.1f}分 / 音量 {lufs} LUFS\n\n")
        f.write(f"## 不合格 {len(fails)}\n" + "".join(f"- {x}\n" for x in fails) + f"\n## 注意 {len(warns)}\n" + "".join(f"- {x}\n" for x in warns))
    print(open(os.path.join(qa, "report.md"), encoding="utf-8").read())
    sys.exit(0 if not fails else 1)


if __name__ == "__main__":
    main()
