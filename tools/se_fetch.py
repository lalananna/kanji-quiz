#!/usr/bin/env python3
"""効果音ラボ（商用可・クレジット不要）から、ホラー系などの効果音を取ってきて一覧にする（2027-01-02）
  規約：動画での利用は可。効果音そのものの再配布・AI学習用は禁止。リポジトリの公開ブランチには置かない。"""
import json, os, re, subprocess, sys, urllib.parse, urllib.request
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
PAGES = ["https://soundeffect-lab.info/sound/horror/", "https://soundeffect-lab.info/sound/horror/horror2.html",
         "https://soundeffect-lab.info/sound/voice/people.html", "https://soundeffect-lab.info/sound/voice/people2.html",
         "https://soundeffect-lab.info/sound/various/", "https://soundeffect-lab.info/sound/various/various2.html",
         "https://soundeffect-lab.info/sound/environment/", "https://soundeffect-lab.info/sound/battle/"]
UA = {"User-Agent": "Mozilla/5.0"}
idx = []
for pg in PAGES:
    try:
        html = urllib.request.urlopen(urllib.request.Request(pg, headers=UA), timeout=60).read().decode("utf-8", "ignore")
    except Exception as e:
        print("読めない", pg, e); continue
    # 効果音の名前と mp3 の組を拾う
    for m in re.finditer(r'<div class="sound_list_name">\s*(?:<[^>]+>)*\s*([^<]+?)\s*<.*?href="([^"]+\.mp3)"', html, re.S):
        name, href = m.group(1).strip(), urllib.parse.urljoin(pg, m.group(2))
        idx.append({"page": pg, "name": name, "url": href})
    if not any(i["page"] == pg for i in idx):                     # 書き方が違うページ：mp3 を全部拾う
        for href in sorted(set(re.findall(r'href="([^"]+\.mp3)"', html))):
            idx.append({"page": pg, "name": os.path.basename(href), "url": urllib.parse.urljoin(pg, href)})
    print(pg, sum(1 for i in idx if i["page"] == pg), flush=True)
for i, it in enumerate(idx):
    fn = os.path.join(OUT, f"{i:03d}_" + re.sub(r"[^\w\-]", "_", os.path.basename(it["url"])))
    try:
        open(fn, "wb").write(urllib.request.urlopen(urllib.request.Request(it["url"], headers=UA), timeout=60).read())
        d = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", fn], capture_output=True, text=True).stdout.strip()
        it.update(file=os.path.basename(fn), dur=float(d or 0))
    except Exception as e:
        it["err"] = str(e)
json.dump(idx, open(os.path.join(OUT, "index.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("取った", sum(1 for i in idx if "file" in i))
