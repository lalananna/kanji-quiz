"""Wikimedia Commons でパブリックドメインの絵を探して落とす（GitHub Actions で実行）。
  python3 tools/commons_find.py queries.txt outdir
queries.txt：1行1検索語。各語の上位8件のうち、ライセンスが PD（パブリックドメイン）のものだけを
outdir/<番号>.jpg（長辺1600px）に保存し、outdir/manifest.json に出典・作者・ライセンスを書く。
"""
import json, os, sys, time, urllib.parse, urllib.request

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "kanji-quiz-edo/1.0 (https://github.com/lalananna/kanji-quiz)"}


def get(params):
    url = API + "?" + urllib.parse.urlencode(dict(params, format="json"))
    for i in range(4):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60))
        except Exception as e:
            print("retry", e); time.sleep(3 + i * 3)
    raise RuntimeError(url)


def main():
    qs = [l.strip() for l in open(sys.argv[1], encoding="utf-8") if l.strip() and not l.startswith("#")]
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    man, seen, n = [], set(), 0
    for q in qs:
        r = get({"action": "query", "generator": "search", "gsrsearch": q, "gsrnamespace": 6, "gsrlimit": 8,
                 "prop": "imageinfo", "iiprop": "url|extmetadata|size", "iiurlwidth": 1600})
        pages = sorted((r.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
        print(f"[{q}] {len(pages)} 件", "" if pages else json.dumps(r)[:300])
        for p in pages:
            if p["title"] in seen or not p.get("imageinfo"):
                continue
            ii = p["imageinfo"][0]
            md = ii.get("extmetadata", {})
            lic = (md.get("LicenseShortName", {}).get("value") or "")
            ll = lic.lower()
            if not ("public domain" in ll or ll.startswith("pd") or "cc0" in ll):
                print("  ライセンス対象外:", lic, p["title"][:60]); continue
            if not ii.get("thumburl"):
                print("  縮小画像なし:", p["title"][:60]); continue
            seen.add(p["title"])
            n += 1
            fn = f"{n:03d}.jpg"
            try:
                data = urllib.request.urlopen(urllib.request.Request(ii["thumburl"], headers=UA), timeout=120).read()
            except Exception as e:
                print("skip", p["title"], e); continue
            open(os.path.join(out, fn), "wb").write(data)
            strip = lambda s: __import__("re").sub("<[^>]+>", "", s or "").strip()
            man.append({"file": fn, "query": q, "title": p["title"], "page": ii.get("descriptionurl"),
                        "license": lic, "artist": strip(md.get("Artist", {}).get("value"))[:120],
                        "date": strip(md.get("DateTimeOriginal", {}).get("value"))[:60],
                        "desc": strip(md.get("ImageDescription", {}).get("value"))[:200],
                        "w": ii.get("width"), "h": ii.get("height")})
            print(fn, lic, p["title"])
            time.sleep(0.5)
    json.dump(man, open(os.path.join(out, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
