"""YouTube のサムネ画像を落とす（研究用・社内で見るだけ。どこにも公開・再利用しない）
  python3 tools/fetch_thumbs.py research/thumbs.txt outdir
各IDについて 横長 (maxresdefault→hqdefault) と縦 (oardefault, ショートのカバー) を保存。"""
import os, sys, urllib.request
out = sys.argv[2]; os.makedirs(out, exist_ok=True)
for line in open(sys.argv[1]):
    if not line.strip():
        continue
    name, vid = line.split()
    for kind, names in (("h", ["maxresdefault", "hqdefault"]), ("v", ["oardefault", "oar2"])):
        for n in names:
            try:
                data = urllib.request.urlopen(f"https://i.ytimg.com/vi/{vid}/{n}.jpg", timeout=30).read()
                if len(data) > 2000:
                    open(f"{out}/{name}_{kind}.jpg", "wb").write(data); print(name, kind, n, len(data)); break
            except Exception as e:
                print(name, kind, n, e)
