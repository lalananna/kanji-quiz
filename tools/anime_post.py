"""アニメ「宇宙人ポラ」を、クイズと同じ Buffer のチャンネル（YouTube / Instagram）に順番どおり投稿する。

  python3 tools/anime_post.py 1-10 [開始までの分] [間隔の分] [youtube|instagram|all]
  python3 tools/anime_post.py yt-next      … YouTube にまだ出していない次の話を、今日の 20:00 に1本だけ予約
（YouTube は Buffer 経由だと1日3本まで。クイズが2本使うので、アニメは1日1本）
動画は docs/videos/anime_s1_epNN.mp4（GitHub Pages で公開）を使う。
"""
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import run_daily as R  # noqa: E402

JST = dt.timezone(dt.timedelta(hours=9))
TAGS = "#宇宙人ポラ #ショートアニメ #日常アニメ #アニメ #宇宙人"
CREDIT = "音声：AivisSpeech: コハク・まお"


def main():
    log0 = R.load(R.POSTLOG, [])
    only = sys.argv[4] if len(sys.argv) > 4 else "all"
    fixed = None
    if sys.argv[1] == "yt-next":
        bad = R.failed_post_ids()   # 予約したが YouTube 側で失敗した話は、もう一度出す
        done = {e["id"] for e in log0 if e.get("series") == "宇宙人ポラ" and e["service"] == "youtube"
                and e["post_id"] not in bad}
        nxt = [n for n in range(1, 11) if f"anime_s1_ep{n:02d}" not in done]
        if not nxt:
            print("YouTube には全話登録済み")
            return
        a = b = nxt[0]
        only = "youtube"
        fixed = dt.datetime.now(JST).replace(hour=20, minute=0, second=0, microsecond=0)
        start, gap = 0, 0
    else:
        a, b = (int(x) for x in sys.argv[1].split("-"))
        start = int(sys.argv[2]) if len(sys.argv) > 2 else 10
        gap = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    orgs = R.gql("query { account { organizations { id name } } }")["account"]["organizations"]
    chans = []
    for o in orgs:
        chans += R.gql("""query Ch($org: OrganizationId!) {
            channels(input: {organizationId: $org}) { id name service } }""", {"org": o["id"]})["channels"]
    targets = [c for c in chans if c["service"] in ("youtube", "instagram") and only in ("all", c["service"])]
    log = R.load(R.POSTLOG, [])
    now = dt.datetime.now(JST).replace(second=0, microsecond=0)
    base = os.environ["PAGES_URL"].rstrip("/")
    yt_full = False
    for i, n in enumerate(range(a, b + 1)):
        ep = json.load(open(f"anime/s1/ep{n:02d}.json", encoding="utf-8"))
        when = fixed or now + dt.timedelta(minutes=start + i * gap)
        url = f"{base}/videos/anime_s1_ep{n:02d}.mp4"
        R.wait_url(url)
        title = f"宇宙人ポラ #{n}「{ep['title']}」"
        text = f"{title}\n地球の「当たり前」を、まじめに勘違いする宇宙人の日常。（全10話）\n\n{TAGS}\n\n{CREDIT}"
        for c in targets:
            if c["service"] == "youtube" and yt_full:
                print(f"--  #{n} youtube は上限のため見送り")
                continue
            inp = {"channelId": c["id"], "text": text, "schedulingType": "automatic", "mode": "customScheduled",
                   "dueAt": R.utc(when), "assets": [{"video": {"url": url}}]}
            if c["service"] == "youtube":
                inp["metadata"] = {"youtube": {"title": f"{title} #shorts"[:100], "categoryId": "1",
                                               "privacy": "public", "madeForKids": False, "type": "short"}}
            else:
                inp["assets"][0]["video"]["metadata"] = {"thumbnailOffset": 500}
                inp["metadata"] = {"instagram": {"type": "reel", "shouldShareToFeed": True}}
            try:
                r = R.gql(R.CREATE, {"input": inp})["createPost"]
            except Exception as e:
                print(f"::warning::#{n} {c['service']} 失敗: {e}")
                continue
            if "post" in r:
                log.append({"post_id": r["post"]["id"], "id": f"anime_s1_ep{n:02d}", "series": "宇宙人ポラ",
                            "service": c["service"], "due": when.isoformat(), "title": title, "gags": []})
                print(f"OK  #{n} {c['service']} ({c['name']}) → {when:%m/%d %H:%M}")
            else:
                msg = r.get("message") or ""
                print(f"::warning::#{n} {c['service']} 失敗: {msg}")
                if c["service"] == "youtube" and "maximum number" in msg:
                    yt_full = True
    json.dump(log, open(R.POSTLOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
