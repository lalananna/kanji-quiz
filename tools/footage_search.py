#!/usr/bin/env python3
"""実写素材の候補を集める（読むだけ・素材の確認用）
- Pixabay 動画：検索語ごとに上位の候補を調べ、サムネイル画像と情報を保存（動画本体は作る時に取りに行く）
- Wikimedia Commons：検索語ごとにファイルを探し、パブリックドメイン（PD）・CC0 のものだけ画像を保存
使い方: python3 tools/footage_search.py story/footage/s001_queries.json out/
"""
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

KEY = os.environ.get("PIXABAY_API_KEY", "")
UA = {"User-Agent": "kanji-quiz-footage/1.0 (github.com/lalananna/kanji-quiz)"}


def get(url, binary=False):
    for i in range(6):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
            return b if binary else json.loads(b)
        except urllib.error.HTTPError as e:
            if e.code != 429 or i == 5:
                raise
            time.sleep(int(e.headers.get("Retry-After") or 0) or 15 * (i + 1))


def pixabay(q, n, out):
    url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode({"key": KEY, "q": q, "per_page": max(3, n), "safesearch": "true", "order": "popular"})
    res = []
    for h in get(url).get("hits", [])[:n]:
        v = h["videos"]
        m = v.get("medium") or v.get("large") or v.get("small")
        thumb = m.get("thumbnail")
        fn = f"px_{h['id']}.jpg"
        if thumb and not os.path.exists(os.path.join(out, fn)):
            try:
                open(os.path.join(out, fn), "wb").write(get(thumb, True))
            except Exception as e:
                print("thumb fail", h["id"], e)
        res.append({"id": h["id"], "tags": h["tags"], "duration": h["duration"], "w": m.get("width"), "h": m.get("height"),
                    "page": h["pageURL"], "user": h.get("user"), "thumb": fn})
        time.sleep(0.7)
    return res


def commons(q, n, out):
    api = "https://commons.wikimedia.org/w/api.php?"
    p = {"action": "query", "format": "json", "generator": "search", "gsrsearch": q, "gsrnamespace": 6, "gsrlimit": 25,
         "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 1920}
    if q.startswith("Category:"):           # 検索が混んでいる時でも使える：カテゴリの中を見る
        p = {"action": "query", "format": "json", "generator": "categorymembers", "gcmtitle": q, "gcmtype": "file",
             "gcmlimit": 40, "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 1920}
    elif q.startswith("prefix:"):           # ファイル名の頭で探す
        p = {"action": "query", "format": "json", "generator": "allimages", "gaifrom": q[7:], "gaito": q[7:] + "zzz",
             "gailimit": 40, "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 1920}
    pages, cont = {}, {}
    for _ in range(4):                       # extmetadata は一度に全部返らないので続きを取る
        r = get(api + urllib.parse.urlencode({**p, **cont}))
        for _w in range(3):                  # 混雑（ratelimited など）のときは待ってやり直す
            if "error" not in r:
                break
            print("  commons error", q, r["error"].get("code"), flush=True); time.sleep(60)
            r = get(api + urllib.parse.urlencode({**p, **cont}))
        if not r.get("query"):
            print("  commons no result", q, list(r.keys()), flush=True)
        for k, v in r.get("query", {}).get("pages", {}).items():
            if v.get("imageinfo") or k not in pages:
                pages[k] = v
        if "continue" not in r:
            break
        cont = r["continue"]; time.sleep(2)
    res = []
    for pg in sorted(pages.values(), key=lambda x: x.get("index", 99)):
        ii = (pg.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata", {})
        lic = md.get("LicenseShortName", {}).get("value", "")
        if not re.search(r"public domain|^PD|CC0|no restrictions", lic, re.I):
            print("  skip", q, pg["title"][:60], "|", lic or "(no license info)", flush=True)
            continue
        if not re.search(r"\.(jpe?g|png|tiff?)$", pg["title"], re.I):
            continue
        fn = "wm_" + re.sub(r"[^A-Za-z0-9]+", "_", pg["title"][5:])[:60] + ".jpg"
        try:
            open(os.path.join(out, fn), "wb").write(get(ii.get("thumburl") or ii["url"], True))
        except Exception as e:
            print("wm fail", pg["title"], e)
            continue
        desc = re.sub("<[^>]+>", "", md.get("ImageDescription", {}).get("value", ""))[:300]
        date = re.sub("<[^>]+>", "", md.get("DateTimeOriginal", {}).get("value", ""))[:60]
        res.append({"title": pg["title"], "file": fn, "license": lic, "desc": desc, "date": date,
                    "page": ii.get("descriptionurl"), "w": ii.get("width"), "h": ii.get("height")})
        if len(res) >= n:
            break
        time.sleep(3)
    return res


if __name__ == "__main__":
    spec = json.load(open(sys.argv[1], encoding="utf-8"))
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    found = {"pixabay": {}, "commons": {}}
    for q in spec.get("pixabay", []):
        try:
            found["pixabay"][q] = pixabay(q, spec.get("n", 8), out)
        except Exception as e:
            print("pixabay fail", q, e)
    for q in spec.get("commons", []):
        try:
            found["commons"][q] = commons(q, spec.get("n_commons", 8), out)
            time.sleep(5)
        except Exception as e:
            print("commons fail", q, e)
    json.dump(found, open(os.path.join(out, "candidates.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print({k: sum(len(x) for x in v.values()) for k, v in found.items()})
