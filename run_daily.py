"""毎日の自動処理。
  python3 run_daily.py render          次の問題で動画を作る（docs/videos/<id>.mp4）
  python3 run_daily.py post <id>       Buffer に予約投稿（YouTube / Instagram / TikTok）
  python3 run_daily.py done <id>       投稿済みとして記録
設定（GitHub の Secrets / Variables）:
  BUFFER_API_KEY  … Buffer の API キー（必須）
  POST_TIME       … 公開時刻 例 "19:00"（日本時間, 省略時 19:00）
  POST_MODE       … "scheduled"（予約）/ "draft"（下書き。自分で承認して公開）
  PAGES_URL       … GitHub Pages の URL（ワークフローが自動で渡す）
"""
import datetime as dt, json, os, sys, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
BANK = os.path.join(ROOT, "quizzes.json")
POSTED = os.path.join(ROOT, "posted.json")
JST = dt.timezone(dt.timedelta(hours=9))
HASHTAGS = "#漢字クイズ #難読漢字 #雑学 #漢字 #クイズ"


def load(path, default):
    try:
        return json.load(open(path, encoding="utf-8"))
    except FileNotFoundError:
        return default


def next_quiz():
    done = set(load(POSTED, []))
    for qz in load(BANK, []):
        if qz["id"] not in done:
            return qz
    return None


def get_quiz(qid):
    return next(q for q in load(BANK, []) if q["id"] == qid)


def output(key, val):
    print(f"{key}={val}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"{key}={val}\n")


# ---------- 動画作成 ----------
def render():
    qz = next_quiz()
    if qz is None:
        print("::error::問題ストックがなくなりました。quizzes.json に問題を追加してください。")
        sys.exit(1)
    import make_video
    os.makedirs(os.path.join(ROOT, "docs", "videos"), exist_ok=True)
    out = os.path.join(ROOT, "docs", "videos", f"{qz['id']}.mp4")
    make_video.encode(make_video.build(qz), out)
    remaining = len(load(BANK, [])) - len(load(POSTED, [])) - 1
    output("id", qz["id"])
    output("remaining", remaining)
    if remaining <= 3:
        print(f"::warning::問題ストックが残り {remaining} 本です。そろそろ追加してください。")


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


def due_at():
    hh, mm = map(int, os.environ.get("POST_TIME", "19:00").split(":"))
    now = dt.datetime.now(JST)
    t = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if t < now + dt.timedelta(minutes=30):
        t += dt.timedelta(days=1)
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"), t


CREATE = """
mutation Create($input: CreatePostInput!) {
  createPost(input: $input) {
    ... on PostActionSuccess { post { id dueAt } }
    ... on MutationError { message }
  }
}"""


def post(qid):
    qz = get_quiz(qid)
    video_url = f"{os.environ['PAGES_URL'].rstrip('/')}/videos/{qid}.mp4"
    title = f"【漢字クイズ】{qz['title']}、全部読める？"
    answers_hidden = "答えは動画の中で！何問わかったかコメントで教えてね。"
    text = f"{title}\n{answers_hidden}\n\n{HASHTAGS}"
    due, local = due_at()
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
    for c in targets:
        inp = {
            "channelId": c["id"],
            "text": text,
            "schedulingType": "automatic",
            "mode": "customScheduled",
            "dueAt": due,
            "assets": [{"video": {"url": video_url}}],
        }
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
                print(f"OK  {c['service']} ({c['name']}) → {local:%m/%d %H:%M} 公開予定"
                      + ("（下書き）" if draft else ""))
            else:
                print(f"::warning::{c['service']} への登録に失敗: {r.get('message')}")
        except Exception as e:
            print(f"::warning::{c['service']} への登録に失敗: {e}")
    if ok == 0:
        sys.exit(1)


def done(qid):
    posted = load(POSTED, [])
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
