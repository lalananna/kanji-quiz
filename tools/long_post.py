"""総集編（横長の長い動画）を YouTube に予約する。
  python3 tools/long_post.py docs/videos/long_xxx.mp4 [HH:MM]   （既定 18:00・今日）
成功したら longlog.json と postlog.json に記録する。
"""
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import run_daily as R  # noqa: E402

JST = dt.timezone(dt.timedelta(hours=9))
LONGLOG = os.path.join(R.ROOT, "longlog.json")


def main():
    mp4 = sys.argv[1]
    hh, mm = (int(x) for x in (sys.argv[2] if len(sys.argv) > 2 else "18:00").split(":"))
    meta = json.load(open(mp4[:-4] + ".json", encoding="utf-8"))
    when = dt.datetime.now(JST).replace(hour=hh, minute=mm, second=0, microsecond=0)
    if when < dt.datetime.now(JST) + dt.timedelta(minutes=10):
        when = dt.datetime.now(JST).replace(second=0, microsecond=0) + dt.timedelta(minutes=15)
    url = f"{os.environ['PAGES_URL'].rstrip('/')}/videos/{os.path.basename(mp4)}"
    R.wait_url(url)
    orgs = R.gql("query { account { organizations { id name } } }")["account"]["organizations"]
    chans = []
    for o in orgs:
        chans += R.gql("""query Ch($org: OrganizationId!) {
            channels(input: {organizationId: $org}) { id name service } }""", {"org": o["id"]})["channels"]
    yt = [c for c in chans if c["service"] == "youtube"]
    try:   # YouTube の投稿の種類（short 以外＝通常の動画）を Buffer に問い合わせる
        ev = R.gql('query { __type(name: "PostType") { enumValues { name } } }')["__type"]["enumValues"]
        names = [e["name"] for e in ev]
    except Exception as e:
        print(f"::warning::PostType を取得できず: {e}")
        names = []
    print("PostType:", names)
    types = [n for n in names if "video" in n.lower() and "short" not in n.lower()] + [None]
    ok = False
    for c in yt:
        base = {"channelId": c["id"], "text": meta["description"], "schedulingType": "automatic",
                "mode": "customScheduled", "dueAt": R.utc(when), "assets": [{"video": {"url": url}}]}
        r = None
        for typ in types:
            inp = dict(base)
            y = {"title": meta["title"][:100], "categoryId": "27", "privacy": "public", "madeForKids": False}
            if typ:
                y["type"] = typ
            inp["metadata"] = {"youtube": y}
            try:
                r = R.gql(R.CREATE, {"input": inp})["createPost"]
            except Exception as e:  # type の値が違う場合は type なしでもう一度
                print(f"::warning::type={typ} で失敗: {e}")
                continue
            break
        if r and "post" in r:
            ok = True
            print(f"OK  総集編 {meta['title']} → {c['name']} {when:%m/%d %H:%M}")
            log = R.load(R.POSTLOG, [])
            log.append({"post_id": r["post"]["id"], "id": os.path.basename(mp4)[:-4], "series": "総集編",
                        "service": "youtube", "due": when.isoformat(), "title": meta["title"], "gags": []})
            json.dump(log, open(R.POSTLOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        else:
            print(f"::warning::総集編の登録に失敗: {r}")
    if ok:
        ll = R.load(LONGLOG, [])
        ll.append({"kind": meta["kind"], "no": meta["no"], "quiz_ids": meta["quiz_ids"], "file": os.path.basename(mp4),
                   "due": when.isoformat(), "title": meta["title"]})
        json.dump(ll, open(LONGLOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
