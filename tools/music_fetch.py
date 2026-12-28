#!/usr/bin/env python3
"""Scott Buckley（CC BY 4.0・映画音楽）の曲を取ってきて、試聴用の45秒版を作る。
本体は music/full/ に保存（動画作成で使う）。クレジットは music/credits.json。"""
import json, os, re, subprocess, sys, urllib.request
SLUGS = sys.argv[2:] or ["undertow", "moonlight", "in-dreams", "sanctum", "icarus", "born-of-the-sky", "time-and-space",
                         "solace", "childhood", "pathfinder", "phoenix", "starfire"]
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
os.makedirs("music/full", exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 kanji-quiz/1.0"}
cred = json.load(open("music/credits.json")) if os.path.exists("music/credits.json") else {}
for s in SLUGS:
    try:
        html = urllib.request.urlopen(urllib.request.Request(f"https://www.scottbuckley.com.au/library/{s}/", headers=UA), timeout=60).read().decode("utf-8", "ignore")
        mp3 = re.findall(r'https?://[^"\'\s]+\.mp3', html)
        title = re.search(r"'([^']+)' by Scott Buckley", html)
        desc = re.search(r'<meta name="description" content="([^"]*)"', html) or re.search(r'property="og:description" content="([^"]*)"', html)
        if not mp3:
            print("mp3 なし", s); continue
        fn = f"music/full/sb_{s}.mp3"
        if not os.path.exists(fn):
            open(fn, "wb").write(urllib.request.urlopen(urllib.request.Request(mp3[0], headers=UA), timeout=180).read())
        t = title.group(1) if title else s
        cred[f"sb_{s}"] = {"title": t, "credit": f"'{t}' by Scott Buckley - released under CC-BY 4.0. www.scottbuckley.com.au",
                           "desc": (desc.group(1) if desc else "")[:200]}
        dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", fn]))
        st = min(40, max(0, dur * 0.25))
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", str(st), "-t", "45", "-i", fn, "-af", "afade=t=in:d=1.5,afade=t=out:st=42:d=3",
                        "-b:a", "160k", os.path.join(out, f"{len(os.listdir(out))+1:02d}_{t}.mp3")], check=True)
        print("ok", s, t, round(dur), cred[f"sb_{s}"]["desc"][:80])
    except Exception as e:
        print("失敗", s, e)
json.dump(cred, open("music/credits.json", "w"), ensure_ascii=False, indent=1)
