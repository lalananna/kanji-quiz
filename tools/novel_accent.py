#!/usr/bin/env python3
"""サウンドノベル：アクセントの書き出し（2027-01-02）
  各行を読み上げエンジンに解析させ、今の読み方を「アクセント記号つきのカナ」で書き出す。
  記号：' = 音が下がる直前の拍、/ = 区切り（ひと息でつなぐ）、、= 間、？ = 問いかけ
  python3 tools/novel_accent.py novel/n001.json 出力.json"""
import json, sys, urllib.parse, urllib.request
A = "http://127.0.0.1:10101"
def req(p, data=None):
    r = urllib.request.Request(A + p, data=data, method="POST" if data is not None else "GET", headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(r, timeout=300).read())
spk = req("/speakers")
sid = next(x["styles"][0]["id"] for x in spk if x["name"] == "阿井田 茂")
ep = json.load(open(sys.argv[1], encoding="utf-8"))
out = []
for ln in ep["lines"]:
    aps = req(f"/accent_phrases?text={urllib.parse.quote(ln['text'])}&speaker={sid}", data=b"")
    s = ""
    for i, ap in enumerate(aps):
        kana = ""
        for j, m in enumerate(ap["moras"]):
            kana += m["text"]
            if j + 1 == ap["accent"] and ap["accent"] < len(ap["moras"]):
                kana += "'"
        if ap["accent"] == len(ap["moras"]):
            kana += "'"
        if ap.get("is_interrogative"):
            kana += "？"
        s += kana + ("、" if ap.get("pause_mora") else ("/" if i + 1 < len(aps) else ""))
    out.append({"text": ln["text"], "kana": s})
    print(ln["text"], "→", s, flush=True)
json.dump(out, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
