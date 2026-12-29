"""毎日の自動処理（複数シリーズ対応）。
  python3 run_daily.py render          その日の分の動画を全シリーズぶん作る（docs/videos/<id>.mp4）
  python3 run_daily.py post <id>       Buffer に予約投稿（YouTube / Instagram / TikTok）
  python3 run_daily.py done <id>       投稿済みとして記録
  python3 run_daily.py stats           投稿の成績（再生数など）を Buffer から集めて stats.json に保存
設定:
  config.json     … シリーズごとの問題ファイル・公開時刻（日本時間）・タイトル・ハッシュタグ
                    公開時刻の数＝そのシリーズの1日の本数
  BUFFER_API_KEY  … Buffer の API キー（GitHub の Secrets）
  POST_MODE       … "scheduled"（予約）/ "draft"（下書き）
  PAGES_URL       … GitHub Pages の URL（ワークフローが自動で渡す）
"""
import datetime as dt, json, os, sys, time, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
POSTED = os.path.join(ROOT, "posted.json")
CONFIG = os.path.join(ROOT, "config.json")
PENDING = os.path.join(ROOT, "pending.json")   # その回に作った動画（コミットしない）
POSTLOG = os.path.join(ROOT, "postlog.json")   # Buffer の投稿ID ↔ 動画・タイトル・ギャグの対応
STATS = os.path.join(ROOT, "stats.json")       # 投稿ごとの再生数など（毎日更新）
JST = dt.timezone(dt.timedelta(hours=9))

DEFAULT_SERIES = [{
    "name": "漢字クイズ", "bank": "quizzes.json", "post_times": ["19:00"],
    "title": "【漢字クイズ】{title}、全部読める？",
    "hashtags": "#漢字クイズ #難読漢字 #雑学 #漢字 #クイズ",
    "caption": "答えは動画の中で！何問わかったかコメントで教えてね。",
}]


def load(path, default):
    try:
        return json.load(open(path, encoding="utf-8"))
    except FileNotFoundError:
        return default


def video_module():
    """config.json の video_style が "puyomi" なら、ぷよみが動く動画"""
    if load(CONFIG, {}).get("video_style") == "puyomi":
        import make_video_puyomi as m
    else:
        import make_video as m
    return m


def voice_credit():
    v = load(CONFIG, {}).get("voice") or {}
    if load(CONFIG, {}).get("video_style") == "puyomi" and v.get("name"):
        return f"音声：VOICEVOX:{v['name']}"
    return "音声：Open JTalk"


def series_list():
    cfg = load(CONFIG, {})
    if "series" in cfg:
        return cfg["series"]
    s = [dict(DEFAULT_SERIES[0])]
    if cfg.get("post_times"):          # 旧形式 {"post_times": [...]} にも対応
        s[0]["post_times"] = cfg["post_times"]
    return s


def bank(s):
    return load(os.path.join(ROOT, s["bank"]), [])


def output(key, val):
    print(f"{key}={val}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"{key}={val}\n")


YT_PER_DAY = 2                                   # Buffer が YouTube に受け付ける1日の本数
YT_PRIORITY = ["19:00", "21:00", "12:00", "7:30"]  # 枠が足りないときに残す順


def failed_post_ids():
    return {p.get("post_id") or p.get("id") for p in load(STATS, {}).get("posts", []) if p.get("status") == "error"}


def anime_left(log=None):
    """YouTube にまだ出していない（予約もしていない／失敗した）アニメの話があるか"""
    log = log if log is not None else load(POSTLOG, [])
    bad = failed_post_ids()
    done = {e["id"] for e in log if e.get("series") == "宇宙人ポラ" and e["service"] == "youtube"
            and e["post_id"] not in bad}
    return any(f"anime_s1_ep{n:02d}" not in done for n in range(1, 11))


def yt_allowed(pending, series, log):
    """YouTube に出すクイズの id。日ごとに「2本 − 予約済み − アニメ枠 − 総集編枠」まで、YT_PRIORITY の順に選ぶ"""
    bad = failed_post_ids()
    by_day = {}
    for p in pending:
        by_day.setdefault(p["due"][:10], []).append(p)
    ok = set()
    for day, ps in by_day.items():
        booked = sum(1 for e in log if e["service"] == "youtube" and e["due"][:10] == day and e["post_id"] not in bad)
        d = dt.date.fromisoformat(day)
        long_day = d.weekday() in (2, 5) and not any(
            e.get("series") == "総集編" and e["due"][:10] == day for e in log)
        budget = YT_PER_DAY - booked - (1 if anime_left(log) else 0) - (1 if long_day else 0)

        def rank(p):
            w = dt.datetime.fromisoformat(p["due"])
            k = f"{w.hour}:{w.minute:02d}"
            yt_times = [t.lstrip("0") for t in series[p["series"]].get("youtube_times", series[p["series"]]["post_times"])]
            if k not in yt_times:
                return 99
            return YT_PRIORITY.index(k) if k in YT_PRIORITY else 50
        for p in sorted(ps, key=rank):
            if budget <= 0 or rank(p) == 99:
                break
            ok.add(p["id"])
            budget -= 1
    return ok


def slots(times, n, taken=()):
    """今から30分以降で、指定時刻に当たる枠を早い順に n 個（すでに予約済みの枠はとばす）"""
    now = dt.datetime.now(JST)
    taken = {dt.datetime.fromisoformat(x).astimezone(JST).replace(second=0, microsecond=0) for x in taken}
    cands = []
    for day in range(3):
        for hm in times:
            hh, mm = map(int, hm.split(":"))
            t = (now + dt.timedelta(days=day)).replace(hour=hh, minute=mm, second=0, microsecond=0)
            if t >= now + dt.timedelta(minutes=30) and t not in taken:
                cands.append(t)
    return sorted(cands)[:n]


# ---------- 動画作成 ----------
def render():
    import subprocess
    make_video = video_module()
    posted = load(POSTED, [])
    done = set(posted)
    vdir = os.path.join(ROOT, "docs", "videos")
    os.makedirs(vdir, exist_ok=True)
    # 公開済みの古い動画は置き場から消す（容量対策。直近8本は残す）
    for qid in posted[:-8]:
        old = os.path.join(vdir, f"{qid}.mp4")
        if os.path.exists(old):
            subprocess.run(["git", "rm", "-q", old], cwd=ROOT)
            print(f"古い動画 {qid} を置き場から削除")
    pending = []
    for si, s in enumerate(series_list()):
        times = sorted(s["post_times"])
        stock = [q for q in bank(s) if q["id"] not in done]
        qs = stock[:len(times)]
        if not qs:
            print(f"::warning::「{s['name']}」の問題ストックがなくなりました。{s['bank']} に追加してください。")
            continue
        taken = [x["due"] for x in load(POSTLOG, []) if x.get("series") == s["name"]]
        for qz, when in zip(qs, slots(times, len(qs), taken)):
            out = os.path.join(ROOT, "docs", "videos", f"{qz['id']}.mp4")
            make_video.encode(make_video.build(qz), out)
            subprocess.run(["git", "add", out], cwd=ROOT)
            pending.append({"id": qz["id"], "series": si, "due": when.isoformat()})
            print(f"動画 {qz['id']}（{s['name']}：{qz['title']}）→ {when:%m/%d %H:%M} 公開予定")
        left = len(stock) - len(qs)
        days = left // len(times)
        if days <= 3:
            print(f"::warning::「{s['name']}」の問題ストックが残り {left} 本（約{days}日分）です。そろそろ追加してください。")
    if not pending:
        print("::error::どのシリーズにも問題が残っていません。")
        sys.exit(1)
    json.dump(pending, open(PENDING, "w"), ensure_ascii=False)
    output("id", pending[0]["id"])


# ---------- Buffer ----------
def gql(query, variables=None):
    req = urllib.request.Request(
        "https://api.buffer.com",
        data=json.dumps({"query": query, "variables": variables or {}}).encode(),
        headers={"Authorization": f"Bearer {os.environ['BUFFER_API_KEY']}",
                 "Content-Type": "application/json"},
        method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        res = json.load(r)
    if res.get("errors"):
        raise RuntimeError(json.dumps(res["errors"], ensure_ascii=False))
    return res["data"]


def utc(t):
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def wait_url(url):
    for _ in range(40):
        try:
            urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30)
            return
        except Exception:
            time.sleep(15)
    raise RuntimeError(f"動画が公開されていません: {url}")


CREATE = """
mutation Create($input: CreatePostInput!) {
  createPost(input: $input) {
    ... on PostActionSuccess { post { id dueAt } }
    ... on MutationError { message }
  }
}"""


def post(first_id):
    series = series_list()
    pending = load(PENDING, None)
    if not pending:   # 念のため：記録がなければ1本だけ
        pending = [{"id": first_id, "series": 0,
                    "due": slots(series[0]["post_times"], 1)[0].isoformat()}]
    draft = os.environ.get("POST_MODE", "scheduled") == "draft"

    orgs = gql("query { account { organizations { id name } } }")["account"]["organizations"]
    channels = []
    for o in orgs:
        channels += gql("""query Ch($org: OrganizationId!) {
            channels(input: {organizationId: $org}) { id name service isQueuePaused } }""",
                        {"org": o["id"]})["channels"]
    targets = [c for c in channels if c["service"] in ("youtube", "instagram", "tiktok")]
    if not targets:
        print("::error::Buffer に YouTube / Instagram / TikTok のチャンネルがつながっていません。")
        sys.exit(1)

    ok = 0
    log = load(POSTLOG, [])
    yt_ok = yt_allowed(pending, series, log)
    for p in pending:
        s = series[p["series"]]
        qz = next(q for q in bank(s) if q["id"] == p["id"])
        when = dt.datetime.fromisoformat(p["due"])
        video_url = f"{os.environ['PAGES_URL'].rstrip('/')}/videos/{p['id']}.mp4"
        wait_url(video_url)
        title = s["title"].format(title=qz["title"])
        text = f"{title}\n{s.get('caption', '')}\n\n{s.get('hashtags', '')}\n\n{voice_credit()}".strip()
        for c in targets:
            # YouTube は Buffer 経由だと1日2本まで。各シリーズの youtube_times の回だけ YouTube にも出す
            if c["service"] == "youtube" and p["id"] not in yt_ok:
                print(f"--  {p['id']} youtube は出さない回（YouTube は Buffer 経由で1日2本まで。アニメ・総集編の枠を優先）")
                continue
            inp = {
                "channelId": c["id"],
                "text": text,
                "schedulingType": "automatic",
                "mode": "customScheduled",
                "dueAt": utc(when),
                "assets": [{"video": {"url": video_url}}],
            }
            if c["service"] in ("instagram", "tiktok"):
                # 表紙（カバー）は動画の最初の画面（サムネ用デザイン）を使う
                inp["assets"][0]["video"]["metadata"] = {"thumbnailOffset": 500}
            if draft:
                inp["saveToDraft"] = True
            if c["service"] == "youtube":
                inp["metadata"] = {"youtube": {
                    "title": f"{title} #shorts"[:100], "categoryId": "27",
                    "privacy": "public", "madeForKids": False, "type": "short"}}
            elif c["service"] == "instagram":
                inp["metadata"] = {"instagram": {"type": "reel", "shouldShareToFeed": True}}
            try:
                r = gql(CREATE, {"input": inp})["createPost"]
                if "post" in r:
                    ok += 1
                    log.append({"post_id": r["post"]["id"], "id": p["id"], "series": s["name"], "service": c["service"],
                                "due": p["due"], "title": title, "gags": gags_of(p["id"]),
                                "title_template": s["title"], "video_style": load(CONFIG, {}).get("video_style", "classic")})
                    print(f"OK  {p['id']} {c['service']} ({c['name']}) → {when:%m/%d %H:%M} 公開予定"
                          + ("（下書き）" if draft else ""))
                elif "maximum number of posts YouTube allows" in (r.get("message") or ""):
                    print(f"--  {p['id']} youtube はこの日の上限（2本）に達したので出さない")
                else:
                    print(f"::warning::{p['id']} {c['service']} への登録に失敗: {r.get('message')}")
            except Exception as e:
                print(f"::warning::{p['id']} {c['service']} への登録に失敗: {e}")
    if not draft:
        json.dump(log, open(POSTLOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if ok == 0:
        sys.exit(1)


def gags_of(qid):
    try:
        import gags
        n = 3
        return list(gags.plan(qid, n)[0].values())
    except Exception:
        return []


POSTS = """query P($org: OrganizationId!, $ch: [ChannelId!], $after: String) {
  posts(first: 50, after: $after, input: {organizationId: $org, filter: {status: [sent, error], channelIds: $ch}}) {
    edges { node { id text dueAt sentAt status error { message } channelId channelService metrics { type name value unit } metricsUpdatedAt } }
    pageInfo { endCursor hasNextPage }
  }
}"""


def stats():
    """送信済みの投稿の成績を集める。Claude の毎週の改善はこれを見て行う。"""
    log = {x["post_id"]: x for x in load(POSTLOG, []) if x.get("post_id")}  # YouTube 直接投稿の記録には post_id が無い
    orgs = gql("query { account { organizations { id name } } }")["account"]["organizations"]
    out, chans = [], []
    for o in orgs:
        chs = gql("""query Ch($org: OrganizationId!) {
            channels(input: {organizationId: $org}) { id name service } }""", {"org": o["id"]})["channels"]
        chs = [c for c in chs if c["service"] in ("youtube", "instagram", "tiktok")]
        chans += chs
        if not chs:
            continue
        after = None
        for _ in range(20):
            try:
                d = gql(POSTS, {"org": o["id"], "ch": [c["id"] for c in chs], "after": after})["posts"]
            except RuntimeError as e:   # sentAt / channelService が無い場合の予備
                if "sentAt" not in str(e) and "channelService" not in str(e):
                    raise
                d = gql(POSTS.replace(" sentAt", "").replace(" channelService", ""),
                        {"org": o["id"], "ch": [c["id"] for c in chs], "after": after})["posts"]
            for e in d["edges"]:
                n = e["node"]
                svc = n.get("channelService") or next((c["service"] for c in chs if c["id"] == n["channelId"]), "")
                m = {(x.get("type") or x.get("name")): x.get("value") for x in (n.get("metrics") or [])}
                row = {"post_id": n["id"], "service": svc, "due": n.get("dueAt"), "sent": n.get("sentAt"),
                       "status": n.get("status"), "error": (n.get("error") or {}).get("message"),
                       "metrics": m, "metrics_at": n.get("metricsUpdatedAt"),
                       "title": (n.get("text") or "").split("\n")[0]}
                row.update({k: v for k, v in log.get(n["id"], {}).items() if k not in row or k in ("title",)})
                out.append(row)
            if not d["pageInfo"]["hasNextPage"]:
                break
            after = d["pageInfo"]["endCursor"]
    out.sort(key=lambda r: r.get("due") or "")
    res = {"updated": dt.datetime.now(JST).isoformat(timespec="minutes"),
           "channels": [{"name": c["name"], "service": c["service"]} for c in chans], "posts": out}
    json.dump(res, open(STATS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(out)} 件の投稿の成績を保存しました")
    for r in out:
        if r.get("status") == "error":
            print(f"::warning::投稿に失敗：{r.get('id') or ''} {r['service']} {r.get('due')} … {r.get('error')}")


def done(first_id):
    posted = load(POSTED, [])
    ids = [p["id"] for p in load(PENDING, None) or []] or [first_id]
    for qid in ids:
        if qid not in posted:
            posted.append(qid)
    json.dump(posted, open(POSTED, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "render":
        render()
    elif cmd == "post":
        post(sys.argv[2])
    elif cmd == "done":
        done(sys.argv[2])
    elif cmd == "stats":
        stats()
