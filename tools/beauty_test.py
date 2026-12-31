#!/usr/bin/env python3
"""ショートを「美しく見せる」試作（2027-01-01、投稿はしない）
  入力の完成ショートに、次の3つをあとから足す：
   1. 最初の1.5秒：題名の後ろの暗さを抑えて、絵そのものを明るく美しく見せる
   2. 色の整え：影は青緑、明るい所は暖かい金色に寄せ、彩度とコントラストを少し上げる。四隅を少し落とす
   3. 光の粒：実写の光の粒・ほこりの映像（Pixabay）を「スクリーン合成」で薄く重ねる
  使い方: python3 tools/beauty_test.py 入力.mp4 出力フォルダ
"""
import json, os, subprocess, sys, urllib.parse, urllib.request

src, outd = sys.argv[1], sys.argv[2]
os.makedirs(outd, exist_ok=True)
KEY = os.environ["PIXABAY_API_KEY"]
UA = {"User-Agent": "kanji-quiz-footage/1.0"}


def get(url, binary=False):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
        b = r.read()
    return b if binary else json.loads(b)


# 光の粒の候補（実写）
cands = []
for q in ("golden dust particles light", "bokeh particles floating", "sunlight dust particles"):
    url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode({"key": KEY, "q": q, "per_page": 8, "safesearch": "true", "order": "popular"})
    for h in get(url).get("hits", []):
        if h["id"] in [c["id"] for c in cands] or h["duration"] < 8:
            continue
        v = h["videos"].get("large") or h["videos"].get("medium")
        if v and v.get("url"):
            cands.append({"id": h["id"], "tags": h["tags"], "url": v["url"], "user": h.get("user"), "page": h["pageURL"]})
        if len([c for c in cands if q in c.get("q", q)]) >= 2:
            break
cands = cands[:3]
print("光の粒の候補:", json.dumps([{k: c[k] for k in ("id", "tags", "user")} for c in cands], ensure_ascii=False), flush=True)

dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src]).decode())
GRADE = ("eq=contrast=1.1:saturation=1.3,"
         "colorbalance=rs=-0.06:gs=-0.02:bs=0.10:rm=-0.04:gm=-0.02:bm=0.06:rh=0.12:gh=0.02:bh=-0.08,"
         "curves=all='0/0 0.25/0.2 0.75/0.82 1/1',vignette=angle=PI/6")
# 最初の1.5秒は明るさを上げる（題名の後ろの暗い帯を和らげ、絵を見せる）。0.6秒かけて元に戻す
OPEN = "eq=brightness=0.04:gamma=1.12:enable='lt(t,1.5)',eq=brightness=0.02:gamma=1.05:enable='between(t,1.5,2.1)'"

for i, c in enumerate(cands):
    pf = os.path.join(outd, f"particles_{c['id']}.mp4")
    open(pf, "wb").write(get(c["url"], True))
    out = os.path.join(outd, f"after_{i + 1}_{c['id']}.mp4")
    fc = (f"[0:v]{OPEN},{GRADE},format=gbrp[base];"
          f"[1:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
          f"hue=s=0,eq=contrast=2.2:brightness=-0.22,format=rgb24,colorchannelmixer=rr=1.0:gg=0.82:bb=0.5,format=gbrp,setpts=PTS*1.35,trim=duration={dur:.2f}[p];"
          f"[base][p]blend=all_mode=screen:all_opacity=0.30,format=yuv420p[v]")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", src, "-stream_loop", "-1", "-i", pf, "-filter_complex", fc,
                    "-map", "[v]", "-map", "0:a", "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-c:a", "copy",
                    "-t", f"{dur:.2f}", out], check=True)
    print("作成", out, flush=True)

# 色の整えと冒頭だけ（光の粒なし）
out = os.path.join(outd, "after_0_grade_only.mp4")
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", src, "-vf", f"{OPEN},{GRADE},format=yuv420p", "-c:v", "libx264",
                "-crf", "20", "-preset", "veryfast", "-c:a", "copy", out], check=True)
json.dump(cands, open(os.path.join(outd, "particles.json"), "w"), ensure_ascii=False, indent=1)
print("作成", out)
