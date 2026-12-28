#!/usr/bin/env python3
"""台本の声の文を、エンジンがどう読むか（カナ）で一覧にする"""
import json, sys, urllib.parse, urllib.request
URL = "http://127.0.0.1:10101"
def req(path, data=None, method="GET"):
    r = urllib.request.Request(URL + path, data=data, method=method, headers={"Content-Type": "application/json"} if data else {})
    return urllib.request.urlopen(r, timeout=600).read()
sid = next(x["id"] for s in json.loads(req("/speakers")) if s["name"] == "阿井田 茂" for x in s["styles"] if x["name"] == "Heavy")
for i, l in enumerate(json.load(open(sys.argv[1], encoding="utf-8"))["lines"]):
    q = json.loads(req(f"/audio_query?text={urllib.parse.quote(l['voice'])}&speaker={sid}", data=b"", method="POST"))
    yomi = "　".join("".join(m["text"] for m in ap["moras"]) for ap in q["accent_phrases"])
    print(f"KANA {i:02d} {yomi}", flush=True)
