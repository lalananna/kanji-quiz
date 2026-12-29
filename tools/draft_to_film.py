#!/usr/bin/env python3
"""下書き（行末の |beat=秒 |hush=秒 |slow |big で演出を指定）（story/draft/sNNN_lines.txt）→ 台本 JSON。字幕は決まりに沿って自動で作る（。を消し、、は長い行で1つだけ空白に）
  python3 tools/draft_to_film.py story/draft/s002_lines.txt story/s002_film.json [声の置き換え.json]
すでに台本 JSON があれば、同じ文の shots / sub の手直しは引き継ぐ。"""
import json, os, re, sys

src, dst = sys.argv[1], sys.argv[2]
voice_map = json.load(open(sys.argv[3], encoding="utf-8")) if len(sys.argv) > 3 else {}
old = {}
if os.path.exists(dst):
    for l in json.load(open(dst, encoding="utf-8"))["lines"]:
        old[l["say"]] = l
ep = json.load(open(dst, encoding="utf-8")) if os.path.exists(dst) else {}
lines, ch, title_after = [], None, -1


def make_sub(say):
    s = say.replace("。", "　").strip("　")
    s = re.sub(r"　+", "　", s)
    parts = s.split("、")
    if len(parts) == 1:
        return s
    # 一番真ん中に近い「、」だけ空白にする（長い行のとき）
    if len(s) <= 24:
        return "".join(parts)
    pos, acc, best = len(s) / 2, 0, None
    for i, p in enumerate(parts[:-1]):
        acc += len(p) + 1
        if best is None or abs(acc - pos) < abs(best[1] - pos):
            best = (i, acc)
    i = best[0]
    return "".join(parts[:i + 1]) + "　" + "".join(parts[i + 1:])


for raw in open(src, encoding="utf-8"):
    raw = raw.rstrip("\n")
    if not raw.strip():
        continue
    if raw.startswith("#ch "):
        ch = raw[4:].strip(); continue
    if raw.startswith("#title"):
        title_after = len(lines) - 1; continue
    say, *opts = raw.split("|")
    beat, extra = 0.0, {}
    for o in opts:
        if o.startswith("beat="): beat = float(o[5:])
        elif o.startswith("hush="): extra["hush_before"] = float(o[5:])   # 演出：山場の前の静寂
        elif o in ("slow", "big"): extra[o] = True                        # 演出：決めの行
        elif o in ("promise", "tease", "next", "ask"): extra[o] = True     # 構成：冒頭の約束／章末の予告／次の1本／問いかけ（2026-12-30）
    o = old.get(say, {})
    voice = say
    for k, v in voice_map.items():
        voice = voice.replace(k, v)
    ln = {"say": say, "voice": voice, "sub": o.get("sub") or make_sub(say), "shots": o.get("shots", []), "beat": beat,
          "sources": o.get("sources", []), **extra}
    if ch:
        ln["chapter"] = ch
        if o.get("card_shot"): ln["card_shot"] = o["card_shot"]
        ch = None
    lines.append(ln)
ep["lines"] = lines
ep["title_after"] = title_after
json.dump(ep, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(lines), "行", "題名カード後:", title_after)
miss = [i for i, l in enumerate(lines) if not l.get("shots")]
if old and miss:   # 文を変えた行は映像の割り当てが引き継がれない（RULES 9）
    print("注意：映像のない行", miss)
