#!/usr/bin/env python3
"""画面に出る日本語（字幕以外）を一覧にする。英訳ファイル story/en/sNNN.json の "screen" に、この全部の英訳を入れる（2026-12-30）
  python3 tools/screen_strings.py s008        → 一覧を表示
  python3 tools/screen_strings.py s008 --check → 英訳が無いものがあれば終了コード1"""
import glob, json, os, sys
name = sys.argv[1]
strs = []
def add(x):
    if x and x not in strs: strs.append(x)
for p in sorted(glob.glob(f"story/{name}_*film.json")):
    ep = json.load(open(p, encoding="utf-8"))
    if ep.get("format") == "short":
        add(ep.get("title"))
    add(ep.get("film_title")); add(ep.get("film_subtitle"))
    for l in ep["lines"]:
        if l.get("chapter"):
            _, nm, pl = (l["chapter"].split("|") + ["", "", ""])[:3]
            add(nm); add(pl)
        for sh in l.get("shots", []):
            add(sh.get("label"))
enp = f"story/en/{name}.json"
scr = json.load(open(enp, encoding="utf-8")).get("screen", {}) if os.path.exists(enp) else {}
miss = [x for x in strs if not scr.get(x)]
if "--check" in sys.argv:
    for x in miss: print("英訳が無い（画面の文字）:", x)
    sys.exit(1 if miss else 0)
print(json.dumps({x: scr.get(x, "") for x in strs}, ensure_ascii=False, indent=1))
