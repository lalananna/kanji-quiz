#!/usr/bin/env python3
"""台本で使う Pixabay の映像が、今も取れるか確かめる（消えた映像は 404 になり、動画作りが途中で止まるため 2027-01-01）
  python3 tools/px_check.py story/s010_film.json [ほかの台本...]"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
KEY = os.environ.get("PIXABAY_API_KEY", "")
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) kanji-quiz/1.0", "Referer": "https://pixabay.com/"}
ids = []
for p in sys.argv[1:]:
    ep = json.load(open(p, encoding="utf-8"))
    shots = [ep.get("title_shot"), ep.get("end_shot")]
    for l in ep["lines"]:
        shots += l.get("shots", []) + [l.get("card_shot")]
    for s in shots:
        if s and s.get("px") and s["px"] not in ids:
            ids.append(s["px"])
bad = []
for i in ids:
    for k in range(3):
        try:
            r = json.loads(urllib.request.urlopen(urllib.request.Request("https://pixabay.com/api/videos/?" + urllib.parse.urlencode({"key": KEY, "id": i}), headers=UA), timeout=60).read())
            if not r.get("hits"): bad.append(i)
            break
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(15); continue
            bad.append(i); break
    time.sleep(0.8)
print("調べた数", len(ids))
print("取れない映像:", " ".join(map(str, bad)) if bad else "なし")
sys.exit(1 if bad else 0)
