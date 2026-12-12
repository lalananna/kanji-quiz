"""「江戸の常識」の台本チェック（品質のきまり）。エラーが1つでもあれば終了コード1。
  python3 tools/edo_check.py edo/ep001.json [作った動画.json]
- 事実を言う場面（end 以外）は、出典が2つ以上。出典は sources に名前と URL がある。
- 絵は edo/img/credits.json に出典・ライセンスがあり、ライセンスはパブリックドメインか CC0。
- 大字幕は14文字以内、ナレーション1文は45文字以内、見出しは2行。
- 動画の長さは 60 秒以内（動画の .json があれば）。
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errs = []
ep = json.load(open(sys.argv[1], encoding="utf-8"))
cred = json.load(open(os.path.join(ROOT, "edo", "img", "credits.json"), encoding="utf-8"))
for k, v in ep["sources"].items():
    if not v.get("url", "").startswith("http") or not v.get("name"):
        errs.append(f"出典 {k} に名前か URL がない")
if len(ep.get("hook", [])) != 2:
    errs.append("見出しは2行")
for i, sc in enumerate(ep["scenes"], 1):
    if not sc.get("end"):
        srcs = sc.get("sources", [])
        if len(set(srcs)) < 2:
            errs.append(f"場面{i}: 出典が2つ未満（{srcs}）")
        for s in srcs:
            if s not in ep["sources"]:
                errs.append(f"場面{i}: 出典 {s} が sources にない")
    if sc.get("ai"):
        for f in (sc["ai"], sc["ai"][:-4] + "_depth.png"):
            if not os.path.exists(os.path.join(ROOT, f)):
                errs.append(f"場面{i}: AI画像 {f} がない")
        c = None
    else:
        c = cred.get(sc["img"])
    if sc.get("ai"):
        pass
    elif not c:
        errs.append(f"場面{i}: 絵 {sc['img']} の出典がない")
    else:
        lic = c["license"].lower()
        if not ("public domain" in lic or "cc0" in lic or lic.startswith("pd")):
            errs.append(f"場面{i}: 絵のライセンスが PD/CC0 でない（{c['license']}）")
        if not os.path.exists(os.path.join(ROOT, "edo", "img", sc["img"] + ".jpg")):
            errs.append(f"場面{i}: 絵のファイルがない")
    if len(sc["caption"]) > 14:
        errs.append(f"場面{i}: 大字幕が長い（{sc['caption']}）")
    for s in sc["say"]:
        if len(s) > 45:
            errs.append(f"場面{i}: ナレーションの1文が長い（{len(s)}字）")
    if sc.get("voice") and len(sc["voice"]) != len(sc["say"]):
        errs.append(f"場面{i}: voice と say の数が違う")
if len(sys.argv) > 2 and os.path.exists(sys.argv[2]):
    d = json.load(open(sys.argv[2], encoding="utf-8"))["duration"]
    if d > 60:
        errs.append(f"動画が {d:.1f} 秒（60秒以内に）")
for e in errs:
    print("NG", e)
print("OK" if not errs else f"{len(errs)} 件の問題")
sys.exit(1 if errs else 0)
