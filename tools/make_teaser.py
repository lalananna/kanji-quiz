#!/usr/bin/env python3
"""本編の台本から縦ティザー（ショート・インスタ用）の台本を作る。冒頭（題名カードまで）＋引きの1文。
  python3 tools/make_teaser.py story/s002_film.json "引きの1文" 終わりの映像px [曲 開始秒 引きの曲 開始秒]"""
import json, re, sys
from PIL import Image, ImageDraw, ImageFont
src, hook, end_px = sys.argv[1], sys.argv[2], int(sys.argv[3])
ep = json.load(open(src, encoding="utf-8"))
font = ImageFont.truetype("fonts/ShipporiMincho-SemiBold.ttf", 58)
d = ImageDraw.Draw(Image.new("RGB", (10, 10)))
W = lambda s: d.textlength(s, font=font)
PART = "をにはがでとのへもや"

def vbreak(sub):
    # 800px（58pxの字で）：縦の安全な幅 700px に、字を約51pxまで小さくすれば収まる（右のボタンに重ならない 2026-12-30）
    out = []
    for seg in sub.replace("\n", "　").split("　"):
        seg = seg.strip()
        while seg and W(seg) > 800:
            # 真ん中に近い助詞の後で切る（1文字だけの行・助詞で始まる行を作らない）
            cands = [i + 1 for i, ch in enumerate(seg[:-2]) if ch in PART and i >= 2]
            cands = [i for i in cands if W(seg[:i]) <= 800] or [len(seg) // 2]
            i = min(cands, key=lambda i: abs(W(seg[:i]) - W(seg) / 2))
            out.append(seg[:i]); seg = seg[i:]
        if seg: out.append(seg)
    # 短すぎる行は前とつなぐ
    res = []
    for r in out:
        if res and (len(r) <= 3 or len(res[-1]) <= 3) and W(res[-1] + r) <= 800:
            res[-1] += r
        else:
            res.append(r)
    return "\n".join(res)

# 2026-12-30：1本の本編から、別々の場面のショートを3本作る。
#   RANGE=開始行-終わり行（本編の行番号） NAME=s008_teaser2 TITLE=ショートの題名 で、冒頭以外の場面からも作れる
import os
_enp = os.path.join(os.path.dirname(src), "en", os.path.basename(src).split("_")[0] + ".json")
if os.path.exists(_enp):                       # 英語字幕（日本語の下に焼き込む）を本編の英訳から付ける
    _en = json.load(open(_enp, encoding="utf-8")).get("lines", [])
    if len(_en) == len(ep["lines"]):
        for _l, _t in zip(ep["lines"], _en):
            _l["en"] = _t
n = ep["title_after"] + 1
if os.environ.get("RANGE"):
    a, b = map(int, os.environ["RANGE"].split("-"))
    lines = [dict(l) for l in ep["lines"][a:b + 1]]
    for l in lines:
        for k in ("chapter", "chapter_title", "place", "hush_before"):
            l.pop(k, None)
else:
    lines = [dict(l) for l in ep["lines"][:n]]
hk = {"say": hook, "voice": hook, "en": os.environ.get("HOOK_EN", ""), "sub": hook.rstrip("。").replace("、", "　", 1).replace("、", ""), "shots": [{"px": end_px, "t": 2}], "beat": 1.0, "sources": []}
lines.append(hk)
# 2026-12-31：締めの一言は最後のカード（題名と「続きは本編で」）の上で声だけ流す。引きの1文は題名を言わず、続きが気になる中身にする
_scr = json.load(open(_enp, encoding="utf-8")).get("screen", {}) if os.path.exists(_enp) else {}
_ten = _scr.get(ep["film_title"], "")
lines.append({"say": f"続きは本編「{ep['film_title']}」で。", "voice": f"続きは本編、{ep.get('film_title_yomi', ep['film_title'])}で。",
              "en": f'Watch the full story: "{_ten}."' if _ten else "Watch the full story on our channel.",
              "sub": "", "shots": [], "end_voice": True, "sources": []})
for l in lines:
    l["sub"] = vbreak(l["sub"]) if l["sub"] else ""
    l.pop("card_shot", None)
t = {k: ep[k] for k in ("series", "sources", "film_title", "film_subtitle", "hashtags")}
t.update(format="short", title=os.environ.get("TITLE") or ep["teaser_title"], title_after=-1, end_shot={"px": end_px, "t": 4},
         tagline=f"続きは本編「{ep['film_title']}」で。チャンネルの動画一覧からどうぞ。", lines=lines)
dst = src.replace("_film.json", "_teaser_film.json") if not os.environ.get("NAME") else os.path.join(os.path.dirname(src), os.environ["NAME"] + "_film.json")
json.dump(t, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
mus = json.load(open(src.replace("_film.json", "_music.json"), encoding="utf-8"))["cues"][0]
cues = [{"from_chapter": "", "track": mus["track"], "start": mus["start"]}]
if len(sys.argv) > 4:
    cues = [{"from_chapter": "", "track": sys.argv[4], "start": float(sys.argv[5])},
            {"from_say": hook[:8], "track": sys.argv[6], "start": float(sys.argv[7])}]
json.dump({"cues": cues}, open(dst.replace("_film.json", "_music.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for l in lines: print(l["sub"].replace("\n", " / "))
