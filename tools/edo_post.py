"""「江戸の常識」を YouTube ショートと Instagram リールに予約する。
  python3 tools/edo_post.py docs/videos/edo_ep001.mp4 2026-12-13T07:30
（時刻は日本時間。同じ名前の .json にタイトルと概要欄）成功したら postlog.json に series「江戸の常識」で記録。
"""
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import run_daily as R  # noqa: E402

JST = dt.timezone(dt.timedelta(hours=9))


def main():
    mp4, when_s = sys.argv[1], sys.argv[2]
    only = [x for x in (sys.argv[3] if len(sys.argv) > 3 else "").split(",") if x]   # 例 youtube だけ出し直す
    now = when_s == "now"   # すぐ公開
    when = dt.datetime.now(JST) if now else dt.datetime.fromisoformat(when_s).replace(tzinfo=JST)
    meta = json.load(open(mp4[:-4] + ".json", encoding="utf-8"))
    url = f"{os.environ['PAGES_URL'].rstrip('/')}/videos/{os.path.basename(mp4)}"
    R.wait_url(url)
    orgs = R.gql("query { account { organizations { id name } } }")["account"]["organizations"]
    chans = []
    for o in orgs:
        chans += R.gql("""query Ch($org: OrganizationId!) {
            channels(input: {organizationId: $org}) { id name service } }""", {"org": o["id"]})["channels"]
    log = R.load(R.POSTLOG, [])
    ok = 0
    for c in [c for c in chans if c["service"] in (only or ("youtube", "instagram"))]:
        inp = {"channelId": c["id"], "text": meta["description"], "schedulingType": "automatic",
               "mode": "customScheduled", "dueAt": R.utc(when), "assets": [{"video": {"url": url}}]}
        if now:
            inp["mode"] = "shareNow"
            inp.pop("dueAt")
        if c["service"] == "youtube":
            inp["metadata"] = {"youtube": {"title": meta["title"][:100], "categoryId": "27", "privacy": "public",
                                           "madeForKids": False, "type": "short"}}
        else:
            inp["assets"][0]["video"]["metadata"] = {"thumbnailOffset": int(meta.get("cover_ms", 0))}   # 表紙のコマ（ミリ秒）
            inp["metadata"] = {"instagram": {"type": "reel", "shouldShareToFeed": True}}
        try:
            r = R.gql(R.CREATE, {"input": inp})["createPost"]
        except Exception as e:
            print(f"::warning::{c['service']} 失敗: {e}")
            continue
        if "post" in r:
            ok += 1
            log.append({"post_id": r["post"]["id"], "id": os.path.basename(mp4)[:-4], "series": meta.get("series", "江戸の常識"),
                        "service": c["service"], "due": when.isoformat(), "title": meta["title"], "gags": []})
            print(f"OK  {c['service']} {meta['title']} → {when:%m/%d %H:%M}")
        else:
            print(f"::warning::{c['service']} 失敗: {r.get('message')}")
    json.dump(log, open(R.POSTLOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
