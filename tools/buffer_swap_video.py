"""予約済みの投稿の動画だけ差し替える（枠はそのまま）:
  python3 tools/buffer_swap_video.py docs/videos/edo_ep009v2.mp4 <post_id> [<post_id> ...]"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import run_daily as R
mp4, ids = sys.argv[1], " ".join(sys.argv[2:]).split()
url = f"{os.environ['PAGES_URL'].rstrip('/')}/videos/{os.path.basename(mp4)}"
R.wait_url(url)
log = R.load(R.POSTLOG, [])
for pid in ids:
    ent = next((e for e in log if e.get("post_id") == pid), {})
    video = {"url": url}
    if ent.get("service") == "instagram":
        video["metadata"] = {"thumbnailOffset": int(os.environ.get("COVER_MS", "0"))}   # 表紙のコマ（ミリ秒）
    r = R.gql("""mutation E($input: EditPostInput!) { editPost(input: $input) {
        __typename ... on PostActionSuccess { post { id dueAt } } ... on MutationError { message } } }""",
              {"input": {"id": pid, "assets": [{"video": video}]}})
    print(pid, ent.get("service"), r)
    if r["editPost"]["__typename"] == "PostActionSuccess":
        ent["id"] = os.path.basename(mp4)[:-4]
json.dump(log, open(R.POSTLOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
