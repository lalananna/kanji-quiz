"""「江戸の常識」の台本チェック（品質のきまり）。エラーが1つでもあれば終了コード1。
  python3 tools/edo_check.py edo/ep001.json [作った動画.json]
- 事実を言う行（"fact": false 以外）は出典が2つ以上。出典は sources に名前と URL がある。
- 絵は edo/ai/epNNN/ にあり、奥行き（_depth.png）もある。
- 大テロップは14文字以内、ナレーション1文は32文字以内（テンポのため）。
- 動画の長さは 25〜60 秒（動画の .json があれば）。#19 以降は 25〜37 秒・11文まで（2026-12-19 の改善）。
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errs = []
ep = json.load(open(sys.argv[1], encoding="utf-8"))
no = f"ep{ep['no']:03d}"
for k, v in ep["sources"].items():
    if not v.get("url", "").startswith("http") or not v.get("name"):
        errs.append(f"出典 {k} に名前か URL がない")
for key in ("punch", "topline", "title", "next", "lines"):
    if not ep.get(key):
        errs.append(f"{key} がない")
SHORT = ep["no"] >= 19   # 2026-12-19 の改善：短くする。戻すときはここを False に
if SHORT and len(ep.get("lines", [])) > 11:
    errs.append(f"文が多い（{len(ep['lines'])}文）。10〜11文に絞る")
for i, ln in enumerate(ep.get("lines", []), 1):
    if ln.get("fact", True):
        srcs = set(ln.get("sources", []))
        if len(srcs) < 2:
            errs.append(f"{i}行目: 出典が2つ未満（{sorted(srcs)}）")
        for s in srcs:
            if s not in ep["sources"]:
                errs.append(f"{i}行目: 出典 {s} が sources にない")
    if len(ln["caption"]) > 14:
        errs.append(f"{i}行目: 大テロップが長い（{ln['caption']}）")
    if len(ln["say"]) > 32:
        errs.append(f"{i}行目: ナレーションが長い（{len(ln['say'])}字）")
    v = ln.get("voice") or ln["say"]
    segs = [x for x in v.replace("？", "。").replace("！", "。").replace("。", "、").split("、") if x.strip()]
    if v.count("、") > 3 or (v.count("、") >= 2 and sum(map(len, segs)) / len(segs) < 7):
        errs.append(f"{i}行目: 読み上げの「、」が多すぎて切れ切れになる（{v}）。「、」は息継ぎする所だけに")
    for sh in ln["shots"]:
        f = ep.get("pick", {}).get(sh, sh + "_0")
        for p in (f"{ep.get('ai_dir', 'edo/ai/' + no)}/{f}.jpg", f"{ep.get('ai_dir', 'edo/ai/' + no)}/{f}_depth.png"):
            if not os.path.exists(os.path.join(ROOT, p)):
                errs.append(f"{i}行目: 絵 {p} がない")
if len(sys.argv) > 2 and os.path.exists(sys.argv[2]):
    d = json.load(open(sys.argv[2], encoding="utf-8"))["duration"]
    hi = 37 if SHORT else 60
    if not 25 <= d <= hi:
        errs.append(f"動画が {d:.1f} 秒（25〜{hi}秒に）")
for e in errs:
    print("NG", e)
print("OK" if not errs else f"{len(errs)} 件の問題")
sys.exit(1 if errs else 0)
